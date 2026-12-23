"""성과물 권리를 우리에게 넘기는 계약에서 2차적저작물작성권·저작인격권을 빠뜨리지 않는다 — 결정적 점검.

저작권법 제45조 제2항: 저작재산권 전부를 양도해도 2차적저작물작성권은 특약이 없으면 양도되지 않은 것으로 추정한다.
"지식재산권은 갑에게 귀속된다" 만으로는 우리가 성과물을 고쳐 다른 매장·후속 작업에 쓸 권리가 다툼이 된다.
2026-12-21 실측(BI·인테리어 설계 용역계약): 사업부가 저작권 양도를 의도했는데 엔진이 2차적저작물작성권을 짚지 않았다.
업종(콘텐츠 제작 등) 전용 점검표에만 있던 항목을 모든 계약의 권리 귀속 조항에 적용한다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_PREFIX = "IPX"

_RX_GRANT = re.compile(r"(?:저작권|지식\s*재산권|지적\s*재산권|지적\s*소유권|권리\s*일체)[^.\n]{0,60}?(?:귀속|양도)")


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _sentence(text: str, pos: int) -> str:
    """마침표 기준 문장(PDF 에서 뽑은 글은 문장 중간에 줄이 바뀐다 — 줄바꿈은 경계로 보지 않는다). 항 번호 줄머리는 뺀다."""
    a = text.rfind(".", 0, pos) + 1
    b = text.find(".", pos)
    b = b + 1 if b >= 0 else len(text)
    sent = text[a:b].strip()
    return re.sub(r"^(?:제\s*\d+\s*조[^\n]*\n|\d+\s+|[①-⑳]\s*)", "", sent).strip()


def derivative_issue(out: dict[str, Any], contract_text: str) -> dict[str, Any] | None:
    text = contract_text or ""
    if re.search(r"2\s*차적\s*저작물|derivative\s+works?", text, re.I):
        return None
    from runtime.review.checklists.deal_operations import _our_names

    ours = _our_names(out, text, short=True)
    if not ours:
        return None
    for m in _RX_GRANT.finditer(text):
        sent = _sentence(text, m.start())
        # 우리에게 넘어오는 문장만 — "갑에게 귀속", "일룸에게 양도"
        if not any(re.search(rf"[“\"'‘]?{re.escape(n)}[”\"'’]?\s*(?:에게|에|으로)\s*(?:모두\s*|전부\s*)?(?:귀속|양도)", sent) for n in ours):
            continue
        blob = " ".join(_s(i.get("title")) + _s(i.get("action")) + _s((i.get("rewrite") or {}).get("replacement_text"))
                        for i in out.get("issues") or [])
        if re.search(r"2\s*차적\s*저작물", blob):
            return None
        from runtime.review.checklists.one_sided_termination import _j

        def bare(x: str) -> str:   # 조사는 따옴표 안 글자의 받침으로 고른다
            return x.strip("“”")

        lab = next((n for n in ours if len(n) == 1), ours[0])
        q = f"“{lab}”" if len(lab) == 1 else lab
        th = re.sub(r"\s*[(（].*$", "", _s(out.get("counterparty_label"))).strip(" “”\"'‘’")
        tq = (f"“{th}”" if len(th) == 1 else th) if th else "상대방"
        q_ga = q + _j(bare(q), "이가")[len(bare(q)):]
        tq_eun = tq + _j(bare(tq), "은는")[len(bare(tq)):]
        add = (f" 이 경우 저작권법 제45조 제2항에도 불구하고 2차적저작물작성권을 포함한 저작재산권 전부가 {q}에게 양도된 것으로 "
               f"하며, {tq_eun} {q} 및 {q_ga} 지정하는 자에 대하여 저작인격권을 행사하지 아니한다.")
        return {
            "id": f"{ISSUE_PREFIX}-01",
            "title": "성과물 권리 귀속에 2차적저작물작성권·저작인격권 불행사가 없음",
            "clause_path": "",
            "clause_title": "",
            "risk": "MEDIUM",
            "action_type": "필수수정",
            "missing_clause": False,
            "quote": sent[:120],
            "current": "성과물의 권리가 우리에게 귀속된다고만 되어 있고 2차적저작물작성권과 저작인격권에 대한 정함이 없다.",
            "problem": ("저작권법 제45조 제2항은 2차적저작물작성권을 특약이 없으면 양도되지 않은 것으로 추정한다. 성과물을 고치거나 "
                        "다른 매장·후속 작업에 쓰려 할 때 상대방이 권리를 주장할 수 있고, 저작인격권(성명표시·동일성유지)으로 수정을 막을 수 있다."),
            "action": ("귀속 문장 뒤에 2차적저작물작성권 포함 양도와 저작인격권 불행사를 붙인다. 실익: 성과물 수정·확장 사용 근거 확보. "
                       "수용 가능성: 높음 — 이미 귀속에 합의한 범위를 법 문언에 맞게 적는 것. 양보안: 상대방의 포트폴리오 사용은 허용한다. "
                       "상대방 사유: 귀속 합의를 저작권법 문언에 맞게 정리하기 위한 요청입니다."),
            "rewrite": {"target_text": sent, "replacement_text": sent.rstrip() + add},
            "outside_actions": [],
            "compliance_basis": "",
        }
    return None


def ensure_derivative_rights(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    it = derivative_issue(out, contract_text)
    if not it:
        return out
    return {**out, "issues": list(out.get("issues") or []) + [it]}


__all__ = ["derivative_issue", "ensure_derivative_rights"]
