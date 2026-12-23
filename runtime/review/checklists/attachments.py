"""본문이 인용하는 별첨이 실제로 붙어 있는가, 미확정 문구("추후 변경 예정")가 남아 있는가 — 결정적 점검.

2026-12-10 실측(라운지 운영 위탁계약): 제4조가 "비용의 상세항목은 '별첨 2' 기재와 같다" 고 하는데 별첨 2 가 없었고,
별첨 1 의 업무 항목에 "(추후 변경 예정)" 이 남아 있었다. 팀원은 "첨부 후 계약체결", "확정하여 명시 후 계약체결" 로
짚었지만 엔진은 놓쳤다. 대금·업무 범위의 근거가 되는 별첨이 없거나 미확정이면 서명 후 범위·금액 다툼이 된다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_PREFIX = "ATT"

_KIND = r"(?:별첨|별지|첨부|부속서|Annex|Appendix|Schedule|Exhibit|Attachment)"
# 영문 기호는 대문자 한 글자이고 뒤에 글자가 붙지 않아야 한다 — "INVOICING SCHEDULE\nJanuary" 의 'J',
# "schedule has been agreed" 의 'h' 를 별첨 이름으로 읽던 오탐(2026-12-17 실측)
_NUM = r"(?:\d{1,2}(?!\d)|(?-i:[A-Z])(?![A-Za-z])|[一二三四五六七八九十]|[①-⑩])"
#: 본문 인용 — "별첨 2 기재", "'별첨 2'", "Schedule A" (기호는 같은 줄에 있어야 한다)
_RX_REF = re.compile(rf"({_KIND})[ \t\u00a0]*(?:제[ \t]*)?({_NUM})(?:[ \t]*호)?", re.I)
#: 별첨 머리글 — 줄 맨 앞(괄호 허용)의 "[별첨1] 업무 내용", "별첨 2. 비용 내역", "<Schedule A>"
_RX_HEAD = re.compile(rf"(?m)^[ \t]*[\[<〔【(（『「]?\s*({_KIND})\s*(?:제\s*)?({_NUM})(?:\s*호)?\s*[\]>〕】)）』」]?\s*(?:[.:：\-–—]|\s|$)", re.I)
#: 미확정 문구
_RX_PENDING = re.compile(r"추후\s*(?:변경|확정|결정|작성|첨부|제공|보완)\s*(?:예정|할\s*예정|한다|키로)?"
                         r"|(?<![가-힣])미정(?![가-힣])|미확정|\bTBD\b|\bTBC\b|to\s+be\s+(?:determined|agreed|confirmed)", re.I)


def _key(kind: str, num: str) -> str:
    k = kind.lower()
    k = {"별지": "별첨", "첨부": "별첨", "부속서": "별첨", "annex": "schedule", "appendix": "schedule", "exhibit": "schedule",
         "attachment": "schedule"}.get(k, k)
    return f"{k}{num.upper()}"


def missing_attachments(contract_text: str) -> list[str]:
    """본문이 인용하지만 머리글이 없는 별첨(표기 그대로, 중복 없이)."""
    text = contract_text or ""
    heads = {_key(m.group(1), m.group(2)) for m in _RX_HEAD.finditer(text)}
    if not heads and not re.search(rf"(?m)^[ \t]*[\[<〔【(（]?\s*{_KIND}", text, re.I):
        # 머리글이 하나도 없는 문서는 별첨을 따로 받은 경우가 많다(본문만 업로드) — 그래도 인용한 별첨은 확인 대상이다
        pass
    out: dict[str, str] = {}
    for m in _RX_REF.finditer(text):
        k = _key(m.group(1), m.group(2))
        if k in heads:
            continue
        # 머리글 줄 자체의 인용은 건너뛴다
        line_start = text.rfind("\n", 0, m.start()) + 1
        if _RX_HEAD.match(text, line_start) and _key(*_RX_HEAD.match(text, line_start).groups()) == k:
            continue
        out.setdefault(k, re.sub(r"\s+", " ", m.group(0)).strip())
    return list(out.values())


#: 확정 전 표시 — 【60】(검은 괄호로 강조한 협상 중 숫자), 【실측 후 확정】, "실측 후 확정", "착수 후 협의"
#: (2026-12-21 실측: 설계 용역계약 "【60】일", "【실측 후 확정】" 이 남았는데 '체결 전 필수 확정 0건' 으로 나감)
_RX_DRAFT_MARK = re.compile(r"【\s*(?:[\d.,]+\s*%?|[^】\n]{0,20}?(?:확정|협의|결정|미정|예정)[^】\n]{0,10}?)\s*】"
                            r"|(?<![가-힣])[가-힣]{1,6}\s*후\s*(?:확정|결정)(?![가-힣])")
#: 날짜 공란 — "2026년 12월 일", "년 월 일"
_RX_DATE_BLANK = re.compile(r"\d{4}\s*년\s*\d{1,2}\s*월\s+일(?![가-힣\d])|(?<![\d가-힣])년\s+월\s+일(?![가-힣])")


def pending_phrases(contract_text: str) -> list[tuple[str, str]]:
    """미확정 문구와 그 줄(앞뒤 문맥)."""
    text = contract_text or ""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    marks = list(_RX_PENDING.finditer(text)) + list(_RX_DRAFT_MARK.finditer(text)) + list(_RX_DATE_BLANK.finditer(text))
    marks.sort(key=lambda m: m.start())
    for m in marks:
        a = text.rfind("\n", 0, m.start()) + 1
        if text.startswith("【문서 ", a):
            continue   # 여러 문서 묶음의 문서 머리표
        if m.re is _RX_DATE_BLANK and m.group(0) in {w for w, _ in out}:
            continue
        b = text.find("\n", m.end())
        line = re.sub(r"\s+", " ", text[a:b if b >= 0 else len(text)]).strip()[:120]
        if line in seen:
            continue
        seen.add(line)
        out.append((m.group(0), line))
    return out


def _covered(out: dict[str, Any], words: list[str]) -> bool:
    blob = re.sub(r"\s+", "", " ".join(
        " ".join(str(x or "") for x in (it.get("title"), it.get("problem"), it.get("action"), it.get("quote")))
        for it in out.get("issues") or []))
    return all(re.sub(r"\s+", "", w) in blob for w in words)


def attachment_issues(out: dict[str, Any], contract_text: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    miss = [m for m in missing_attachments(contract_text) if not _covered(out, [m])]
    if miss:
        names = ", ".join(miss)
        issues.append({
            "id": f"{ISSUE_PREFIX}-01",
            "title": f"본문이 인용한 {names}이(가) 계약서에 붙어 있지 않음",
            "clause_path": "별첨",
            "clause_title": "",
            "risk": "HIGH",
            "action_type": "체결 전 확인",
            "missing_clause": False,
            "quote": miss[0],
            "current": f"본문은 {names}을(를) 근거로 삼는데, 받은 계약서에는 해당 별첨이 없다.",
            "problem": ("대금 산정·업무 범위·사양의 근거가 별첨에 있으면, 별첨 없이 서명할 경우 무엇을 얼마에 하기로 했는지 "
                        "다툼이 된다. 서명 후 상대방이 만든 별첨이 붙으면 그대로 구속될 수 있다."),
            "action": (f"{names}을(를) 받아 내용을 확인하고 계약서에 첨부한 뒤 서명한다. 별첨이 없는 상태로는 서명하지 않는다. "
                       "실익: 금액·범위 다툼 차단. 수용 가능성: 높음 — 계약서가 스스로 인용한 문서. 양보안: 양보 불가 — "
                       "서명 전 첨부. 상대방 사유: 계약서가 인용한 별첨을 계약서와 함께 확정하기 위한 요청입니다."),
            "rewrite": {},
            "outside_actions": [{"what": f"{names} 수령·내용 확인 후 계약서에 첨부", "who": "사업부", "when": "서명 전"}],
            "compliance_basis": "",
        })
    pend = [(w, line) for w, line in pending_phrases(contract_text) if not _covered(out, [w])]
    if pend:
        lines = "; ".join(f"'{line}'" for _w, line in pend[:4])
        issues.append({
            "id": f"{ISSUE_PREFIX}-02",
            "title": "계약서에 미확정 문구(" + ", ".join(list(dict.fromkeys(w for w, _ in pend))[:4]) + ")가 남아 있음",
            "clause_path": "미확정 문구",
            "clause_title": "",
            "risk": "HIGH",
            "action_type": "체결 전 확인",
            "missing_clause": False,
            "quote": pend[0][0],
            "current": f"다음 부분이 확정되지 않은 채 남아 있다: {lines}",
            "problem": ("미확정으로 둔 업무·금액·조건은 서명 후 어느 한쪽이 정할 수 있는 것처럼 읽히거나 합의가 없는 것으로 "
                        "다툼이 된다. 특히 업무 범위가 미확정이면 대금은 고정인데 범위만 줄거나 늘 수 있다."),
            "action": ("해당 내용을 확정해 적고 미확정 표기를 지운 뒤 서명한다. 서명 후 바꿀 필요가 있으면 '양 당사자가 서면으로 "
                       "합의하여 변경한다' 로 쓴다. 실익: 범위·금액 다툼 차단. 수용 가능성: 높음. 양보안: 확정이 어렵다면 변경 시 "
                       "서면 합의와 대금 조정 원칙을 함께 적는다. 상대방 사유: 미확정 부분을 확정해 해석 차이를 없애기 위한 요청입니다."),
            "rewrite": {},
            "outside_actions": [{"what": "미확정 부분 내용 확정", "who": "사업부", "when": "서명 전"}],
            "compliance_basis": "",
        })
    return issues


#: 다른 문서를 계약 내용으로 끌어들이는 문장 — "설계 용역비 내역은 2026.12.09 제출 견적서로 갈음한다"
_RX_INCORP = re.compile(r"(견적서|제안서|산출\s*내역서?|사업\s*계획서|발주서)[^.\n]{0,25}?(?:으로|로)\s*갈음"
                        r"|(견적서|제안서|산출\s*내역서?)[^.\n]{0,30}?(?:계약의\s*일부|일부를\s*구성|효력을\s*가진다)")


def incorporated_issue(out: dict[str, Any], contract_text: str) -> dict[str, Any] | None:
    """편입 문서(견적서 등)를 끌어들이는데 그 문서가 함께 오지 않았으면 — 그 문서의 지급조건·제외 범위가 계약 내용이 된다.

    2026-12-21 실측(설계 용역계약): "용역비 내역은 견적서로 갈음" 하는데 견적서에는 '인허가·현장 감리 별도' 와 40/40/20 지급조건이
    있었다(계약서는 인허가·감리 포함, 40/50/10). 엔진은 견적서 첨부 여부만 사업부에 묻고 이 구조 문제를 짚지 않았다.
    함께 올라온 경우의 실제 대조는 여러 문서 검토(multidoc.crosscheck)가 한다.
    """
    text = contract_text or ""
    m = _RX_INCORP.search(text)
    if not m:
        return None
    doc = re.sub(r"\s+", "", m.group(1) or m.group(2))
    if re.search(rf"(?m)^【문서\s*\d+/\d+\s*·\s*{doc}", text):
        return None
    if _covered(out, [doc, "우선"]):
        return None
    line = re.sub(r"\s+", " ", m.group(0)).strip()
    return {
        "id": f"{ISSUE_PREFIX}-03",
        "title": f"{doc}를 계약 내용으로 끌어들이는데 {doc}가 붙어 있지 않고 본문과의 우선순위가 없음",
        "clause_path": "편입 문서",
        "clause_title": "",
        "risk": "HIGH",
        "action_type": "체결 전 확인",
        "missing_clause": False,
        "quote": m.group(0),
        "current": f"계약서는 '{line}' 라고 해 {doc}를 계약 내용으로 삼는데, 받은 문서에는 {doc}가 없다.",
        "problem": (f"{doc}에 적힌 지급조건·업무 범위·제외 항목(예: '인허가·감리 별도')도 계약 내용이 된다. 본문과 다르면 상대방이 "
                    f"유리한 쪽을 주장해 대금·범위 다툼이 생긴다."),
        "action": (f"{doc}를 받아 본문(지급조건·과업 범위·금액)과 대조하고 계약서에 붙인 뒤 서명한다. '{doc}는 용역비 산출 내역에 "
                   f"한하여 효력이 있고, 지급조건·업무 범위 등이 본문·과업내용서와 다르면 본문이 우선한다' 는 문장을 넣는다. "
                   "실익: 대금·범위 다툼 차단. 수용 가능성: 높음 — 상대방이 낸 문서의 효력 범위를 정하는 것. 양보안: 우선순위만 정한다. "
                   f"상대방 사유: {doc}와 본문의 관계를 명확히 해 해석 차이를 없애기 위한 요청입니다."),
        "rewrite": {},
        "outside_actions": [{"what": f"{doc} 수령 후 본문(지급조건·과업 범위·금액)과 대조", "who": "사업부·법무", "when": "서명 전"}],
        "compliance_basis": "",
    }


_RX_INCORP_AT = re.compile(r"(견적서|제안서)[^\n]{0,20}?(?:로|으로)\s*갈음\s*(하며|하고|한다\.?|함|[,)])")
_INCORP_LIMIT = "용역비 산출 근거로만 원용"


def incorporation_mirror(out: dict[str, Any], contract_text: str) -> list[dict[str, Any]]:
    """견적서 원용 한정을 한 곳에만 넣으면 같은 "견적서로 갈음" 문장이 남은 다른 문서(과업내용서)가 다시 견적서를 끌어들인다
    (2026-12-21 실측: 계약서 제3조만 고치고 과업내용서 C-5·2.3 5)는 그대로 — 법무팀은 둘 다 고침). 엔진이 어딘가에 원용 한정을
    넣었을 때만, 아직 한정이 없는 나머지 "갈음" 문장에 같은 한정을 붙인다."""
    def _sentence(t: str, pos: int) -> str:   # 그 줄 — 날짜("2026.12.09")의 점에서 끊지 않는다
        a = t.rfind("\n", 0, pos) + 1
        b = t.find("\n", pos)
        return t[a: b if b >= 0 else len(t)].strip()

    text = contract_text or ""
    reps = [str((i.get("rewrite") or {}).get("replacement_text") or "") for i in out.get("issues") or []]
    if not any(re.search(r"산출\s*근거|적용하지\s*아니", r) and "견적서" in r for r in reps):
        return []
    touched = [str((i.get("rewrite") or {}).get("target_text") or "") for i in out.get("issues") or []]
    found: list[dict[str, Any]] = []
    for m in _RX_INCORP_AT.finditer(text):
        sent = _sentence(text, m.start())
        if not sent or any(sent[:30] in t or (t and t[:30] in sent) for t in touched if t) or _INCORP_LIMIT in sent:
            continue
        if text.count(sent) != 1:
            continue
        doc, tail = m.group(1), m.group(2)
        lim = f"{doc}는 {_INCORP_LIMIT}하며, {doc}의 업무범위 제외 사항 및 지불조건은 적용하지 아니함"
        if tail.startswith("한다"):
            repl = sent.replace(m.group(0), m.group(0).rstrip(".") + (". " if m.group(0).endswith(".") else ". ")
                                + f"다만 {doc}는 {_INCORP_LIMIT}하며, {doc}의 업무범위 제외 사항 및 지불조건은 적용하지 아니한다.", 1)
        elif tail in ",)":
            repl = sent.replace(m.group(0), m.group(0)[:-1] + f", {_INCORP_LIMIT}" + tail, 1)
        else:
            repl = sent.replace(m.group(0), m.group(0) + f"({lim})", 1)
        if repl == sent:
            continue
        found.append({
            "id": f"{ISSUE_PREFIX}-M{len(found) + 1}", "title": f"다른 문서의 '{doc}로 갈음' 문구에도 원용 범위 한정을 맞춤",
            "clause_path": "", "clause_title": "", "risk": "LOW", "action_type": "권장수정", "missing_clause": False,
            "quote": sent[:120], "current": sent[:160],
            "problem": f"계약서에서 {doc}의 원용 범위를 한정해도 이 문장이 그대로면 {doc}의 제외 사항·지불조건이 다시 계약 내용이 된다.",
            "action": f"계약서와 같은 한정 문구를 붙인다. 상대방 사유: 계약서와 문구를 맞추기 위한 정리입니다.",
            "rewrite": {"target_text": sent, "replacement_text": repl}, "outside_actions": [], "compliance_basis": "",
        })
    return found


def ensure_attachments(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    extra = attachment_issues(out, contract_text)
    inc = incorporated_issue(out, contract_text)
    if inc:
        extra.append(inc)
    if not extra:
        return out
    return {**out, "issues": list(out.get("issues") or []) + extra}
