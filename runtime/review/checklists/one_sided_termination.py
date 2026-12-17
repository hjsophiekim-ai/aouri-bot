"""상대방에게만 해지권 조항이 있는 계약 — 우리 해지권을 신설하는 결정적 보강(2026-12-10 지시, 모든 계약).

계약서에 "제22조[임대인의 계약해지권]" 처럼 상대방 해지권만 따로 정하고 우리(임차인·발주자·매수인 …) 해지 사유가 없으면,
상대방이 의무를 어겨도 우리는 민법상 일반 해제 요건(상당한 기간을 정한 최고, 이행불능)에 기대야 하고 위약금도 받지 못한다.
사람 검토자는 이 공백을 바로 짚지만 모델은 있는 조항만 고치다 놓친다. 그래서 엔진도 쟁점으로 만들지 않은 경우에만
상호 구조의 신설 쟁점 하나를 더한다(엔진 출력과 같은 형식 — 이후 검증·변경추적본 경로를 그대로 탄다).
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_ID = "TERM-OURS"

_RX_HEAD = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?\s*[\[(（【<]\s*([^\])）】>\n]{0,30}?)\s*[\])）】>]")
_RX_TERM_WORD = re.compile(r"해지|해제|termination", re.I)


def _s(v: Any) -> str:
    return str(v or "")


def _j(word: str, pair: str) -> str:
    """조사 붙이기 — pair 는 "은는"·"이가"·"을를"·"으로로". 낱말 끝 글자의 받침으로 고른다(한글이 아니면 뒤쪽)."""
    ch = (word or " ")[-1]
    jong = (ord(ch) - 0xAC00) % 28 if "가" <= ch <= "힣" else 0
    if pair == "으로로":
        return word + ("으로" if jong and jong != 8 else "로")
    return word + (pair[0] if jong else pair[1])


def _bare(label: str) -> str:
    return re.sub(r"\s*[(（].*$", "", _s(label)).strip(" “”\"'‘’")


def _we_can_terminate(text: str, ours: str, theirs: str) -> bool:
    """우리가 해지·해제할 수 있다는 문장이 있는가 — "해지할 수 있다" 앞 가장 가까운 주제어(…은/는)가 우리이거나 양 당사자.
    조건절의 주어("임차인이 … 하였을 때에는 임대인은 … 해지할 수 있다")는 권리자가 아니다."""
    for m in re.finditer(r"(?:해지|해제)(?:를)?\s*(?:할\s*수\s*있|하거나|를\s*할\s*수\s*있)", text):
        start = max(text.rfind(".", 0, m.start()), text.rfind("。", 0, m.start()), text.rfind("\n(", 0, m.start()))
        head = text[start + 1:m.start()]
        if re.search(r"각\s*당사자|당사자\s*(?:일방|쌍방|어느\s*일방)|어느\s*당사자|양\s*당사자", head):
            return True
        best, side = -1, ""
        for lab, sd in ((ours, "ours"), (theirs, "theirs")):
            for mm in re.finditer(rf"{re.escape(lab)}[”\"’']?\s*(?:은|는)\s", head):
                if mm.start() > best:
                    best, side = mm.start(), sd
        if side == "ours":
            return True
    return False


def termination_issue(out: dict[str, Any], contract_text: str) -> dict[str, Any] | None:
    text = contract_text or ""
    from runtime.review.direction_gate import resolve_party_label

    ours = resolve_party_label(_s((out.get("our_party") or {}).get("label")), text) or _bare((out.get("our_party") or {}).get("label"))
    theirs = resolve_party_label(_s(out.get("counterparty_label")), text) or _bare(out.get("counterparty_label"))
    if not ours or not theirs or ours == theirs:
        return None
    heads = [(m, f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else ""), m.group(3)) for m in _RX_HEAD.finditer(text)]
    theirs_head = next(((m, path) for m, path, title in heads
                        if _RX_TERM_WORD.search(title) and theirs in title and ours not in title), None)
    if theirs_head is None:
        return None
    if any(_RX_TERM_WORD.search(title) and (ours in title or "당사자" in title or theirs not in title)
           for _m, _p, title in heads):
        return None   # 우리 또는 양 당사자 해지 조항이 따로 있다
    if _we_can_terminate(text, ours, theirs):
        return None
    for it in out.get("issues") or []:
        head = " ".join(_s(x) for x in (it.get("title"), it.get("action")))
        repl = _s((it.get("rewrite") or {}).get("replacement_text"))
        # 엔진이 이미 우리 해지권을 다뤘는가 — 제목·조치가 '우리 해지권' 을 말하거나, 수정 문구에서 우리가 주어로 '해지할 수 있다'.
        # '해제할 수 있다'(잔금 전 권리변동 시 해제 등 한 가지 사유)는 해지권 조항이 아니다(2026-12-10 실측: 담보 쟁점의 해제 문구를
        # 해지권으로 보고 신설을 건너뜀).
        if re.search(rf"{re.escape(ours)}\s*(?:의)?\s*(?:계약\s*)?해지권", head) \
                or re.search(rf"{re.escape(ours)}[”\"’']?\s*(?:은|는)\s[^.。]{{0,200}}?해지할\s*수\s*있", repl):
            return None
    m, path = theirs_head
    has_penalty = bool(re.search(r"위약벌|위약금", text))
    o_eun, o_ga, o_ro = _j(ours, "은는"), _j(ours, "이가"), _j(ours, "으로로")
    t_eun, t_ga = _j(theirs, "은는"), _j(theirs, "이가")
    return {
        "id": ISSUE_ID,
        "title": f"{theirs} 해지권만 있고 {ours} 해지권이 없음",
        "clause_path": f"{path}의2",
        "clause_title": f"{ours}의 계약해지권",
        "risk": "HIGH",
        "action_type": "필수수정",
        "missing_clause": True,
        "quote": "",
        "current": f"{_j(path, '은는')} {theirs}의 해지 사유만 정하고, {t_ga} 의무를 어겼을 때 {o_ga} 해지할 수 있는 조항은 없다.",
        "problem": (f"{t_ga} 계약상 의무를 이행하지 않거나 사용·이행을 방해해도 {o_eun} 민법상 일반 해제 요건에 기대야 하고, "
                    "투자·선지급한 금액의 반환과 손해배상 근거가 약하다."
                    + (f" {theirs}의 해지에는 위약금·위약벌이 있는데 {ours}에게는 없어 비대칭이다." if has_penalty else "")),
        "action": (f"{path} 뒤에 {ours}의 해지권 조항을 신설한다: {theirs}의 의무 위반 후 서면 시정 요구에도 [14]일 내 미시정, "
                   f"위반이 중대해 계약 목적을 달성할 수 없는 경우, {theirs}의 도산·강제집행 등으로 계약 이행이나 금전 반환이 어려운 경우. "
                   "해지 시 이미 받은 금액 중 해지일 이후분 반환과 손해배상. 제안값: 시정 기한 14일. "
                   "실익: 상대방 위반 시 계약에서 빠져나와 투자·선지급금을 회수할 근거. "
                   "수용 가능성: 보통 — 상대방 해지 조항과 같은 구조의 상호 조건. "
                   f"양보안: 사유를 '{theirs}의 중대한 의무 위반 후 시정 기간 경과'로 좁힌다. "
                   f"상대방 사유: {theirs}의 해지 조항과 균형을 맞춰 양 당사자의 해지 요건을 명확히 하고자 합니다."),
        "rewrite": {
            "target_text": "",
            "replacement_text": (
                f"{o_eun} 다음 각 호의 어느 하나에 해당하는 경우 {theirs}에게 서면으로 통지하여 본 계약을 해지할 수 있다. "
                f"1. {t_ga} 본 계약상 의무를 위반하고 {o_ro}부터 서면으로 시정을 요구받은 날부터 14일 이내에 이를 시정하지 "
                f"아니한 경우 2. {theirs}의 의무 위반이 중대하여 {o_ga} 본 계약의 목적을 달성할 수 없는 경우 "
                f"3. {theirs}에 대하여 파산·회생 절차 개시 신청, 압류·가압류·가처분 또는 강제집행이 있어 본 계약의 이행이나 "
                f"{ours}에게 반환할 금액의 지급이 어렵다고 인정되는 경우. 이 조에 따라 본 계약이 해지된 경우 {t_eun} "
                f"이미 지급받은 금액 중 해지일 이후 기간에 해당하는 금액을 해지일부터 14일 이내에 {ours}에게 반환하고, "
                f"{o_ga} 입은 손해를 배상한다."),
            "location": f"{path} 뒤에 {path}의2 신설",
        },
        "outside_actions": [],
        "compliance_basis": "",
    }


def ensure_our_termination(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    extra = termination_issue(out, contract_text)
    if extra is None:
        return out
    return {**out, "issues": list(out.get("issues") or []) + [extra]}
