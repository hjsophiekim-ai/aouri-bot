"""사업부 답변이 계약서의 명시적 사실 여러 개와 어긋날 때 — 답변만 믿고 계약 구조를 바꾸지 않는다.

2026-12-23 숏폼 광고 계약 실측: 사업부가 "630만원어치 제품을 계약금액으로 지급하는 구조" 라고 답했다(나중에 잘못된 정보로
확인 — 실제로는 현금 630만원과 제품을 따로 준다). 계약서에는 현금 계약금액(부가세 별도), 입금 계좌, 세금계산서 발행일,
대금 지급 일정, 크리에이터별 금액(합계가 계약금액과 같음), 대금 지연손해금이 모두 있었다. 엔진은 답변을 그대로 믿고 표지의
현금 금액을 지우고 "현금 지급 의무 없음" 을 넣었으며, 대금 지연손해금을 제품 배송 지연으로 바꾸고, 배상액에서 제품 가액을
빼게 했다. 법무팀은 같은 문구를 "현업 확인 필요" 로 남겼다.

사내변호사는 답변과 문서가 어긋나면 어느 쪽이 맞는지 확정하기 전에는 대가 구조를 바꾸지 않는다:
1. 엔진에 미리 알린다(conflict_note) — 답변이 문서의 무엇과 어긋나는지.
2. 답변을 전제로 현금 지급 장치를 지우거나 바꾼 수정은 뺀다(guard) — 같은 수정 안의 다른 보완 문장은 남긴다.
3. 대가 구조를 '체결 전 확인' 쟁점으로 올리고, 구조가 모호한 문장만 두 경우를 고르는 문구로 고친다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_ID = "ANS-PAY"

_RX_ANS_NO_CASH = re.compile(
    r"(?:제품|물품|현물|상품)[^.\n]{0,40}(?:계약\s*금액|대가|대금)\s*(?:으로|로)\s*(?:지급|갈음|제공)"
    r"|(?:계약\s*금액|대가|대금)[^.\n]{0,15}(?:제품|물품|현물)[^.\n]{0,10}(?:으로|로)\s*(?:지급|갈음)"
    r"|현금[^.\n]{0,20}(?:지급하지\s*않|지급\s*없|주지\s*않|안\s*(?:주|드리))"
    r"|바터\s*(?:계약|구조|거래)\s*(?:만|으로|이(?:다|며|고))")

_SIGNALS: list[tuple[str, re.Pattern[str]]] = [
    ("현금 계약금액(부가세 별도)", re.compile(r"(?:원정|₩|\\)\s*[\d,(\s]*[^\n]{0,30}(?:부가세|부가가치세|VAT)\s*별도", re.I)),
    ("입금 계좌", re.compile(r"입금\s*계좌|계좌\s*번호|\d{3}-\d{2,6}-\d{4,6}")),
    ("세금계산서 발행일", re.compile(r"세금\s*계산서\s*발행")),
    ("대금 지급 일정", re.compile(r"대금\s*지급\s*(?:일정|기한|일|조건)")),
    ("대금 지연손해금", re.compile(r"대금을?\s*지급하지\s*(?:못|아니|않)[^\n]{0,220}지연\s*손해금")),
]
_RX_AMOUNT = re.compile(r"(\d{1,3}(?:,\d{3})+)\s*원")


def _won(s: str) -> int:
    return int(s.replace(",", ""))


def _breakdown(text: str) -> bool:
    """사람·항목별 금액의 합이 계약금액과 같다 — 현금을 나눠 받는 구조의 흔적(크리에이터별 출연료 등)."""
    total = re.search(r"계\s*약\s*금\s*액[\s\S]{0,60}?(\d{1,3}(?:,\d{3})+)", text)
    if not total:
        return False
    parts = [_won(m.group(1)) for m in re.finditer(r"\(\s*(\d{1,3}(?:,\d{3})+)\s*원\s*\)", text)]
    return len(parts) >= 2 and sum(parts) == _won(total.group(1))


def consideration_conflict(contract_text: str, answers_text: str) -> dict[str, Any] | None:
    """답변은 '현금 없이 제품(현물)으로 대가 지급' 인데 계약서에는 현금 지급 장치가 셋 이상 있으면 충돌."""
    t, a = contract_text or "", answers_text or ""
    m = _RX_ANS_NO_CASH.search(a)
    if not m:
        return None
    ev = [label for label, rx in _SIGNALS if rx.search(t)]
    if _breakdown(t):
        ev.append("항목별 금액(합계가 계약금액과 같음)")
    if len(ev) < 3:
        return None
    s = max(0, a.rfind("\n", 0, m.start()) + 1)
    e = a.find("\n", m.end())
    line = a[s: e if e > 0 else len(a)].strip()
    q = line.rfind("?:", 0, m.start() - s)
    if q >= 0:
        line = line[q + 2:].strip()   # "- 질문…?: 답변" — 답변만
    return {"answer": line[:160], "evidence": ev}


def conflict_note(contract_text: str, answers_text: str) -> str:
    c = consideration_conflict(contract_text, answers_text)
    if not c:
        return ""
    return ("[사업부 답변과 계약서가 어긋남 — 절차 지침 원칙 36] 답변은 대가를 현금 없이 제품(현물)으로 준다는 취지('"
            + c["answer"] + "')인데, 계약서에는 " + "·".join(c["evidence"]) + " 이 있다. 답변만 믿고 대가 구조를 바꾸지 마라 — "
            "현금 계약금액·입금 계좌·지급 일정·세금계산서·대금 지연손해금을 지우거나 제품 기준으로 바꾸지 않는다. 대가 구조는 "
            "체결 전 확인 사항으로 올리고, 구조가 모호한 문장(제품 가액이 계약 금액에 '반영' 등)만 두 경우를 고르는 문구로 고친다. "
            "나머지 쟁점은 계약서에 적힌 구조(현금 지급 + 제품 제공)를 전제로 검토한다.")


#: 답변을 전제로 쓴 문장 — 현금 지급을 없애거나 제품으로 갈음
_RX_PREMISE = re.compile(r"(?:제품|물품|현물)[^.]{0,40}(?:으로|로)\s*갈음|제품\s*제공으로\s*갈음|현금\s*등\s*별도의\s*대가를\s*지급할\s*의무가\s*없"
                         r"|현금[^.]{0,20}지급할\s*의무가\s*없|제공\s*제품의\s*가액을\s*공제"
                         r"|제공\s*제품을\s*배송하지\s*못하는\s*경우[^.]{0,200}지연\s*손해금")
#: 현금 지급 장치가 담긴 원문 문장
_RX_CASH_TARGET = re.compile(r"원정|₩|\\\s*[\d,]|입금\s*계좌|대금\s*지급\s*일정|대금을\s*지급하지|세금\s*계산서|지연\s*손해금")
_RX_AMBIG = re.compile(r"[^.\n]*가액은[^.\n]{0,30}계약\s*금액[^.\n]{0,20}반영[^.\n]*\.")


def _sentences(s: str) -> list[str]:
    return [x for x in re.split(r"(?<=다\.)\s+", s.strip()) if x.strip()]


def guard_consideration(out: dict[str, Any], contract_text: str, answers: dict[str, Any] | None,
                        review_focus: str = "") -> dict[str, Any]:
    atext = "\n".join([review_focus or "", *[str(v) for v in (answers or {}).values()]])
    c = consideration_conflict(contract_text, atext)
    if not c:
        return out
    issues, dropped = [], []
    for it in out.get("issues") or []:
        it = dict(it)
        rw = dict(it.get("rewrite") or {})
        tgt, repl = str(rw.get("target_text") or ""), str(rw.get("replacement_text") or "")
        if repl and _RX_PREMISE.search(repl):
            if _RX_CASH_TARGET.search(tgt):
                # 현금 지급 장치를 지우거나 바꾼 수정 — 통째로 뺀다
                dropped.append(str(it.get("id") or ""))
                continue
            kept = [x for x in _sentences(repl) if not _RX_PREMISE.search(x)]
            new = " ".join(kept).strip()
            if not new or re.sub(r"\s+", "", new) == re.sub(r"\s+", "", tgt):
                dropped.append(str(it.get("id") or ""))
                continue
            rw["replacement_text"] = new
            it["rewrite"] = rw
        if re.search(r"바터|제품\s*대가\s*구조|현금\s*지급처럼", str(it.get("title") or "")) and not rw.get("replacement_text"):
            dropped.append(str(it.get("id") or ""))
            continue
        issues.append(it)
    amb = _RX_AMBIG.search(contract_text or "")
    rewrite: dict[str, Any] = {}
    quote = ""
    clause_path = "【계약 내역】 계약 금액"
    if amb and (contract_text or "").count(amb.group(0).strip()) == 1:
        tgt = amb.group(0).strip()
        subj = tgt[: tgt.find("가액은")].strip()
        subj = re.sub(r"\s*의$", "", subj) or "제공 제품"
        last = subj[-1]
        josa = "은" if "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 else "는"
        rewrite = {"target_text": tgt,
                   "replacement_text": f"{subj}{josa} [계약 금액과 별도로 무상 제공하며, 계약 금액은 전액 현금으로 지급한다 / 계약 금액에 "
                                       "포함되며, 현금으로 지급할 금액은 [ ]원으로 한다].",
                   "location": ""}
        quote = tgt
        heads = list(re.finditer(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", (contract_text or "")[: amb.start()]))
        if heads:
            h = heads[-1]
            where = f"제{h.group(1)}조" + (f"의{h.group(2)}" if h.group(2) else "")
            num = re.findall(r"(?m)^\s*(\d{1,2})\s*\.", (contract_text or "")[h.end(): amb.start()])
            clause_path = where + (f" 제{num[-1]}항" if num else "")
    if not quote:
        m0 = _SIGNALS[0][1].search(contract_text or "")
        quote = m0.group(0).strip() if m0 else ""
    issues.insert(0, {
        "id": ISSUE_ID, "clause_path": clause_path, "clause_title": "대가 구조",
        "title": "대가 구조 미확정 — 사업부 답변과 계약서가 다름(현금 지급 여부)", "risk": "HIGH",
        "action_type": "체결 전 확인", "missing_clause": False,
        "current": "사업부 답변: " + c["answer"] + " / 계약서: " + "·".join(c["evidence"]) + ".",
        "problem": "답변대로면 현금 지급 장치를 모두 지워야 하고, 계약서대로면 현금과 제품을 함께 준다. 어느 쪽인지 정하지 않고 "
                   "서명하면 현금 이중 지급 또는 대가 미지급 다툼이 생긴다.",
        "action": "상대방과 실제 대가 구조를 서면으로 확정한다: (가) 현금 계약금액을 지급하고 제품은 별도 무상 제공 — 계약서 구조 "
                  "유지, 제품 가액 '반영' 문구만 정리 (나) 제품으로 대가 지급 — 표지의 현금 금액·입금 계좌·세금계산서·지급 일정과 "
                  "대금 지연손해금 조항을 함께 고친다. 확정 전까지 다른 수정은 계약서의 현재 구조를 전제로 한다.",
        "quote": quote, "rewrite": rewrite,
    })
    # 확인 질문도 하나로 — 기본·추가·운영 단계가 같은 '현금이냐 제품이냐' 질문을 문장만 바꿔 셋 실었다(2026-12-23 숏폼 실측)
    qs, asked = [], False
    for q in out.get("confirm_questions") or []:
        if _RX_PAY_QUESTION.search(str(q)):
            if asked:
                continue
            asked = True
            q = PAY_QUESTION
        qs.append(q)
    if not asked:
        qs.insert(0, PAY_QUESTION)
    return {**out, "issues": issues, "confirm_questions": qs, "answer_conflict": {**c, "dropped": dropped}}


PAY_QUESTION = ("대가가 무엇인지 확정해 주세요: 계약서대로 현금 계약금액(부가세 별도)을 지급하고 제품은 별도로 제공합니까, "
                "아니면 제품만 대가입니까? 계약서에는 현금 금액·입금 계좌·세금계산서·지급 일정이 있어 답변과 다릅니다.")
_RX_PAY_QUESTION = re.compile(r"(?=[\s\S]*현금)(?=[\s\S]*(?:제품|현물))(?=[\s\S]*(?:대가|대금|계약\s*금액|지급|갈음|갚))")


__all__ = ["ISSUE_ID", "conflict_note", "consideration_conflict", "guard_consideration"]
