"""금액의 한글 표기와 숫자 표기가 서로 맞는지 — 모든 계약에 적용하는 결정적 점검(2026-12-10 지시).

계약서는 금액을 "일금삼억이천만원정(\\320,000,000)" 처럼 한글과 숫자로 함께 적는다. 둘이 다르면(예: "이억팔천팔백원정
(\\288,000,000)" — 한글은 2억 8백 원, 숫자는 2억 8,800만 원) 어느 금액이 합의인지 다툼이 되고, 한글 표기를 우선한다고
주장될 수 있다. 사람 검토자는 이런 오기를 잘 찾지만 모델은 자주 놓친다. 그래서 코드로 찾아 쟁점을 만든다.

수정 방향: 숫자(합계·다른 금액과 맞는 쪽)를 기준으로 한글을 고친다. 숫자가 합계와 맞지 않으면 어느 쪽이 맞는지
사업부에 확인하라고 적는다. 엔진이 이미 같은 금액을 고치는 쟁점을 만들었으면 더하지 않는다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_PREFIX = "AMT"

_DIGIT = {"영": 0, "공": 0, "일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "륙": 6, "칠": 7, "팔": 8, "구": 9}
_SMALL = {"십": 10, "백": 100, "천": 1000}
_BIG = {"만": 10_000, "억": 100_000_000, "조": 1_000_000_000_000}

#: 한글 금액(아라비아 숫자 섞임 허용: "3억2천만") — 공백은 허용
_KO_NUM = r"[영공일이삼사오육륙칠팔구십백천만억조0-9,\s]+"
#: "일금 …원정(₩…)" / "금 …원(…원)" — 한글이 앞, 숫자가 괄호 안
_RX_KO_FIRST = re.compile(
    rf"(?P<ko>(?:일\s*금|금)\s*(?P<num>{_KO_NUM}?)\s*원\s*정?)\s*[(（]\s*(?:금\s*)?[\\₩￦]?\s*(?P<dig>\d{{1,3}}(?:,\d{{3}})+|\d{{4,}})\s*(?:원)?\s*(?:정)?\s*[)）]")
#: "320,000,000원(일금삼억이천만원정)" — 숫자가 앞, 한글이 괄호 안
_RX_DIG_FIRST = re.compile(
    rf"[\\₩￦]?\s*(?P<dig>\d{{1,3}}(?:,\d{{3}})+|\d{{4,}})\s*원\s*[(（]\s*(?P<ko>(?:일\s*금|금)?\s*(?P<num>{_KO_NUM}?)\s*원\s*정?)\s*[)）]")


def ko_to_int(text: str) -> int | None:
    """한글 금액을 정수로. 읽을 수 없으면 None. 예: "삼억이천만" → 320000000, "3억2천만" → 320000000."""
    t = re.sub(r"[\s,]", "", text or "")
    if not t or not re.search(r"[일이삼사오육륙칠팔구십백천만억조]", t):
        return None
    total, section, num = 0, 0, None
    i = 0
    while i < len(t):
        ch = t[i]
        if ch.isdigit():
            j = i
            while j < len(t) and t[j].isdigit():
                j += 1
            num = int(t[i:j])
            i = j
            continue
        if ch in _DIGIT:
            num = _DIGIT[ch]
        elif ch in _SMALL:
            section += (num if num is not None else 1) * _SMALL[ch]
            num = None
        elif ch in _BIG:
            section += num or 0
            total += (section or 1) * _BIG[ch]
            section, num = 0, None
        else:
            return None
        i += 1
    return total + section + (num or 0)


def int_to_ko(n: int) -> str:
    """정수를 한글 금액으로(계약서 관용: "삼억이천만"). 0 이하는 빈 문자열."""
    if n <= 0:
        return ""
    digits = "영일이삼사오육칠팔구"

    def four(x: int) -> str:
        out = ""
        for unit, name in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
            d, x = divmod(x, unit)
            if d:
                out += ("" if d == 1 and name else digits[d]) + name
        return out

    parts = []
    for unit, name in ((1_000_000_000_000, "조"), (100_000_000, "억"), (10_000, "만"), (1, "")):
        d, n = divmod(n, unit)
        if d:
            parts.append(four(d) + name)
    return "".join(parts)


def find_mismatches(contract_text: str) -> list[dict[str, Any]]:
    """한글·숫자 금액이 다른 곳. [{ko_text, digits, ko_value, dig_value, start}] — 같은 원문은 한 번만."""
    text = contract_text or ""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rx in (_RX_KO_FIRST, _RX_DIG_FIRST):
        for m in rx.finditer(text):
            ko_val = ko_to_int(m.group("num"))
            dig_val = int(re.sub(r"\D", "", m.group("dig")))
            if ko_val is None or ko_val == dig_val:
                continue
            ko_text = m.group("ko").strip()
            if ko_text in seen:
                continue
            seen.add(ko_text)
            out.append({"ko_text": ko_text, "digits": m.group("dig"), "ko_value": ko_val, "dig_value": dig_val,
                        "start": m.start()})
    return out


def _ro(word: str) -> str:
    """조사 '로/으로' — 받침이 있으면(ㄹ 제외) '으로'."""
    ch = (word or " ")[-1]
    if "가" <= ch <= "힣":
        jong = (ord(ch) - 0xAC00) % 28
        return "으로" if jong and jong != 8 else "로"
    return "로"


def _won(n: int) -> str:
    return f"{n:,}원"


def _digits_confirmed(contract_text: str, value: int) -> bool:
    """숫자 금액이 다른 금액들과 합이 맞는가 — 예: 계약금 + 잔금 = 합계. 맞으면 숫자 쪽이 합의로 본다."""
    nums = {int(x.replace(",", "")) for x in re.findall(r"\d{1,3}(?:,\d{3})+", contract_text or "")}
    nums.discard(value)
    for a in nums:
        if a + value in nums or abs(a - value) in nums:
            return True
    return False


def _clause_of(contract_text: str, pos: int) -> str:
    heads = list(re.finditer(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", contract_text[:pos]))
    for h in reversed(heads):
        line_start = contract_text.rfind("\n", 0, h.start()) + 1
        if contract_text[line_start:h.start()].strip() == "":
            return f"제{h.group(1)}조" + (f"의{h.group(2)}" if h.group(2) else "")
    return ""


def amount_issues(out: dict[str, Any], contract_text: str) -> list[dict[str, Any]]:
    """엔진 쟁점 형식의 금액 표기 불일치 쟁점들. 엔진이 이미 다룬 금액은 뺀다."""
    covered = " ".join(
        " ".join(str(x or "") for x in (it.get("quote"), (it.get("rewrite") or {}).get("target_text"),
                                        (it.get("rewrite") or {}).get("replacement_text")))
        for it in out.get("issues") or [])
    covered_ns = re.sub(r"\s+", "", covered)
    issues = []
    for k, mm in enumerate(find_mismatches(contract_text), 1):
        if re.sub(r"\s+", "", mm["ko_text"]) in covered_ns:
            continue
        right = int_to_ko(mm["dig_value"])
        ko = mm["ko_text"]
        prefix = "일금" if re.match(r"일\s*금", ko) else ("금" if ko.startswith("금") else "")
        suffix = "원정" if ko.rstrip().endswith("정") else "원"
        replacement = f"{prefix}{right}{suffix}"
        art = _clause_of(contract_text, mm["start"])
        confirmed = _digits_confirmed(contract_text, mm["dig_value"])
        basis = ("숫자 금액이 다른 금액과의 합계와 맞으므로 숫자를 기준으로 한글을 고친다." if confirmed else
                 "숫자 기준으로 한글을 고치되, 어느 금액이 합의한 금액인지 사업부가 확인한다.")
        issues.append({
            "id": f"{ISSUE_PREFIX}-{k:02d}",
            "title": f"금액 한글 표기와 숫자가 다름({ko} ↔ {mm['digits']})",
            "clause_path": art or "금액 표기",
            "clause_title": "",
            "risk": "HIGH",
            "action_type": "필수수정",
            "missing_clause": False,
            "quote": ko,
            "current": f"한글 표기 '{ko}'는 {_won(mm['ko_value'])}인데, 숫자 표기는 {mm['digits']}원이다.",
            "problem": ("한글과 숫자 금액이 달라 어느 금액이 합의인지 다툼이 될 수 있다. 분쟁 때 한글(문자) 표기를 우선한다고 "
                        "주장될 수 있어, 그대로 서명하면 다른 금액으로 청구·지급될 위험이 있다."),
            "action": (f"한글 표기를 '{replacement}'{_ro(replacement)} 고친다. {basis} "
                       "실익: 금액 다툼 원천 차단. 수용 가능성: 높음 — 명백한 오기 정정. 양보안: 양보 불가 — 오기 정정. "
                       "상대방 사유: 금액의 한글 표기와 숫자 표기를 일치시키기 위한 정정입니다."),
            "rewrite": {"target_text": ko, "replacement_text": replacement, "location": art or ""},
            "outside_actions": [] if confirmed else [
                {"what": f"{mm['digits']}원과 {_won(mm['ko_value'])} 가운데 합의 금액 확인", "who": "사업부", "when": "서명 전"}],
            "compliance_basis": "",
        })
    return issues


def ensure_amount_consistency(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    """엔진 출력에 금액 표기 불일치 쟁점을 더한 새 출력(원본은 바꾸지 않는다)."""
    extra = amount_issues(out, contract_text)
    if not extra:
        return out
    return {**out, "issues": list(out.get("issues") or []) + extra}
