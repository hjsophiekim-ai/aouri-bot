"""임대차보증금 담보권(전세권·근저당권) 설정 조항 — 우리가 임차인일 때 빠지지 않게 하는 결정적 보강(2026-12-08 지시).

상가 임대차 보증금은 대개 수억 원이다. 환산보증금이 대통령령 기준을 넘으면 확정일자에 의한 우선변제권이 없고
(상가건물 임대차보호법 제2조 제1항·제3항, 제5조 제2항), 건물이 경매·공매되면 보증금은 일반채권으로 밀린다.
그래서 임차인 쪽 검토에서는 "선순위 담보권이 없으면 임차인은 전세권 또는 근저당권을 설정할 수 있고, 임대인은 협조한다"
는 조항을 기본으로 요구한다. 임대인이 거절할 수 있으므로 양보안(근저당만, 보증보험, 보증금 감액)을 함께 낸다.

사내변호사 엔진(AI)이 체크리스트(type_checklists.md H)대로 이 쟁점을 만들면 그대로 둔다. 계약서에 담보권 설정 조항이
아예 없는데 엔진도 쟁점으로 만들지 않은 경우에만 신설 쟁점 하나를 더한다(엔진 출력과 같은 형식 — 이후 검증·변경추적본
경로를 그대로 탄다).
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_ID = "LEASE-DEP"

_RX_LEASE = re.compile(r"임대차")
_RX_SECURITY_CLAUSE = re.compile(r"(?:전세권|근저당권?)[^.。\n]{0,30}?설정")
_RX_DEPOSIT_HEAD = re.compile(r"제\s*(\d+)\s*조\s*[\[\(（【<]?\s*(?:임대차?\s*)?보증금")
_RX_AMOUNT = re.compile(r"\\?\s*(\d{1,3}(?:,\d{3}){2,})")
_RX_ISSUE_COVERS = re.compile(r"전세권|근저당")

#: 이 금액 미만이면 등기 비용에 비해 실익이 작다 — 금액을 읽었을 때만 적용한다(읽지 못하면 조항을 낸다).
MIN_DEPOSIT = 100_000_000


def _s(v: Any) -> str:
    return str(v or "")


def we_are_tenant(out: dict[str, Any]) -> bool:
    our = out.get("our_party") or {}
    ours = f"{_s(our.get('label'))} {_s(our.get('role'))}"
    return "임차인" in ours and "임대인" not in _s(our.get("label"))


def deposit_article(contract_text: str) -> str:
    m = _RX_DEPOSIT_HEAD.search(contract_text)
    return f"제{m.group(1)}조" if m else ""


def deposit_amount(contract_text: str) -> int | None:
    """보증금 조항(없으면 첫 '보증금' 언급) 뒤 600자 안의 가장 큰 금액. 합계 행이 있으면 그것이 가장 크다."""
    m = _RX_DEPOSIT_HEAD.search(contract_text)
    i = m.start() if m else contract_text.find("보증금")
    if i < 0:
        return None
    nums = [int(x.replace(",", "")) for x in _RX_AMOUNT.findall(contract_text[i:i + 600])]
    return max(nums) if nums else None


def _won(n: int) -> str:
    eok, man = divmod(n // 10_000, 10_000)
    return (f"{eok}억" if eok else "") + (f" {man:,}만" if man else "") + "원"


def deposit_security_issue(out: dict[str, Any], contract_text: str) -> dict[str, Any] | None:
    """필요하면 엔진 쟁점 형식의 신설 쟁점 하나를 돌려준다. 필요 없으면 None."""
    text = contract_text or ""
    if not _RX_LEASE.search(text) or "임대인" not in text or "임차인" not in text or "보증금" not in text:
        return None
    if not we_are_tenant(out):
        return None
    if _RX_SECURITY_CLAUSE.search(text):
        return None   # 계약서에 이미 담보권 설정 조항이 있다 — 고칠 점은 엔진 쟁점(체크리스트 H)이 다룬다
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        blob = " ".join(_s(x) for x in (it.get("title"), it.get("action"), rw.get("replacement_text")))
        if _RX_ISSUE_COVERS.search(blob):
            return None   # 엔진이 이미 쟁점으로 만들었다
    amt = deposit_amount(text)
    if amt is not None and amt < MIN_DEPOSIT:
        return None
    art = deposit_article(text)
    amt_txt = f"보증금 {_won(amt)}" if amt else "보증금"
    return {
        "id": ISSUE_ID,
        "title": "보증금 담보(전세권·근저당권) 설정 조항 없음",
        "clause_path": art or "보증금 조항",
        "clause_title": "임대보증금",
        "risk": "HIGH",
        "action_type": "필수수정",
        "missing_clause": True,
        "quote": "",
        "current": f"{amt_txt}을 임대인에게 맡기지만, 이를 담보할 전세권·근저당권 설정 조항이 계약서에 없다.",
        "problem": (f"건물이 경매·공매되거나 임대인의 다른 채권자가 먼저 담보를 잡으면 {amt_txt}은 일반채권으로 밀려 "
                    "돌려받지 못할 수 있다. 환산보증금이 대통령령 기준을 넘으면 확정일자에 의한 우선변제권도 없다"
                    "(상가건물 임대차보호법 제2조 제1항·제3항, 제5조 제2항)."),
        "action": ("보증금 조항에 '선순위 담보권이 없으면 임차인이 전세권 또는 근저당권(채권최고액은 보증금의 120% 수준)을 "
                   "설정할 수 있고 임대인은 서류 교부 등 이에 협조한다'는 문구를 넣는다. "
                   "양보안: 임대인이 거절하면 근저당권만 받거나, 보증금 반환보증보험 가입(보험료 분담)이나 보증금 감액(차임 전환)으로 "
                   "노출 금액을 줄인다. "
                   "상대방 사유: 보증금 규모가 커서 회수 안전장치가 필요하며, 설정·말소 비용 분담은 협의할 수 있다."),
        "rewrite": {
            "target_text": "",
            "replacement_text": (
                "임대인은 이 계약 체결일 현재 임대차목적물(건물과 그 부지)에 근저당권 등 선순위 담보권이 없음을 확인한다. "
                "임차인은 임대보증금 반환채권을 담보하기 위하여 임대차목적물에 임차인을 권리자로 하는 전세권 또는 "
                "근저당권(채권최고액 임대보증금의 120%)을 설정할 수 있으며, 임대인은 임차인의 요청이 있으면 지체 없이 "
                "설정에 필요한 서류를 교부하는 등 이에 협조한다. 임차인은 임대보증금 전액을 반환받은 때에 그 등기의 "
                "말소에 협조한다."),
            "location": f"{art} 끝에 항 신설" if art else "보증금 조항 끝에 신설",
        },
        "outside_actions": [
            {"what": "계약금·잔금 지급 전에 건물·토지 등기부등본으로 선순위 근저당권·가압류·신탁 여부 확인(있으면 말소 또는 순위 처리 합의)",
             "who": "법무·사업부", "when": "계약금 지급 전, 잔금 지급 전"},
            {"what": "인도 즉시 사업자등록·확정일자 받기", "who": "사업부", "when": "인도일"},
        ],
        "compliance_basis": "",
    }


def ensure_deposit_security(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    """엔진 출력에 보증금 담보권 쟁점이 필요하면 더한 새 출력을 돌려준다(원본은 바꾸지 않는다)."""
    extra = deposit_security_issue(out, contract_text)
    if extra is None:
        return out
    return {**out, "issues": list(out.get("issues") or []) + [extra]}


__all__ = ["ISSUE_ID", "deposit_amount", "deposit_article", "deposit_security_issue", "ensure_deposit_security",
           "we_are_tenant"]
