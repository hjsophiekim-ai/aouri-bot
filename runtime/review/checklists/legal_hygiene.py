"""법무팀이 손으로 고친 일반 결함 — 결정적 점검(2026-12-21, 법무팀 수정본에서 일반화).

1. 폐지된 도산·행위능력 용어 — "금치산, 한정치산, 파산선고 또는 회사정리의 신청" (2013년 성년후견제 시행, 2006년 채무자회생법
   시행으로 없어진 제도). 회생절차를 해지 사유에서 놓칠 해석 다툼이 생긴다 → "파산 또는 회생절차 개시의 신청".
2. 통지조의 침묵 승낙 간주 — "통지를 받은 날로부터 7일 이내에 회신이 없는 경우에는 통지내용을 승낙한 것으로 본다".
   우리가 대금을 내는 계약에서는 침묵만으로 설계변경 대가·추가 정산·일정 연장이 확정될 수 있다 → 회신 노력 의무로 바꾸고 간주는 없앤다.
3. 선급금과 보증서의 순서 — "선급금 지급함과 동시에 … 공제증서를 제출" 은 보증 없이 돈이 먼저 나갈 수 있다 → 지급 전 제출.
엔진이 같은 문장을 이미 고쳤으면 더하지 않는다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_PREFIX = "HYG"

_RX_OBSOLETE = re.compile(r"금치산|한정치산|회사\s*정리")
_RX_DEEMED = re.compile(r"(?:회신|답변|이의)(?:이|가)?\s*없(?:는\s*경우(?:에는)?|으면)[^.\n]{0,30}?(?:승낙|동의|승인)한\s*것으로\s*본다")
#: "선급금 지급함과 동시에"(우리 쪽 표현)·"선급금을 지급받음과 동시에"(상대방 쪽 표현)·"수령과 동시에" — 받는 쪽 표현을 놓쳤다
#: (2026-12-21 교육계약 실측: 법무 검토자는 고쳤고 엔진은 놓침)
_RX_ADV_SAME_TIME = re.compile(r"(?:제?\s*\d+\s*항의\s*)?선급금(?:을|를)?\s*(?:지급(?:함|하는\s*것)?|지급\s*받(?:음|는\s*것)|수령(?:함|하는\s*것)?)과\s*동시에"
                               r"|(?:제?\s*\d+\s*항의\s*)?선급금(?:을|를)?\s*지급\s*받는\s*즉시")


_RX_ITEM_START = re.compile(r"\n\s*(?:[①-⑳]|\d{1,2}(?:\.|\s))")


def _sentence(text: str, pos: int) -> str:
    """그 위치의 문장·호 — 마침표 없이 끝나는 호("…불가능한 경우")는 다음 호·페이지 표시 앞에서 끊는다."""
    a = text.rfind(".", 0, pos) + 1
    starts = [m.end() - len(m.group(0).lstrip("\n")) for m in _RX_ITEM_START.finditer(text, a, pos)]
    if starts:
        a = starts[-1]
    ends = [x for x in (text.find(".", pos) + 1, text.find("[페이지", pos)) if x > 0]
    nxt = _RX_ITEM_START.search(text, pos)
    if nxt:
        ends.append(nxt.start())
    b = min(ends) if ends else len(text)
    return text[a:b].strip()


def _split_lead(sent: str) -> tuple[str, str]:
    m = re.match(r"^\s*(?:[①-⑳]|\d{1,2}\.?)\s+", sent)
    return (m.group(0), sent[m.end():]) if m else ("", sent)


def _fix_obsolete(sent: str) -> str:
    s = re.sub(r"금치산\s*[,·]?\s*", "", sent)
    s = re.sub(r"한정치산\s*[,·]?\s*", "", s)
    s = re.sub(r"파산\s*선고", "파산", s)
    s = re.sub(r"회사\s*정리(?:\s*절차)?(?:\s*개시)?(?:의)?\s*", "회생절차 개시의 ", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def _issue(n: int, title: str, sent: str, repl: str, problem: str, action: str, risk: str = "MEDIUM") -> dict[str, Any]:
    return {"id": f"{ISSUE_PREFIX}-{n:02d}", "title": title, "clause_path": "", "clause_title": "", "risk": risk,
            "action_type": "권장수정" if risk != "HIGH" else "필수수정", "missing_clause": False, "quote": sent[:120],
            "current": sent[:160], "problem": problem, "action": action,
            "rewrite": {"target_text": sent, "replacement_text": repl}, "outside_actions": [], "compliance_basis": ""}


def hygiene_issues(out: dict[str, Any], contract_text: str) -> list[dict[str, Any]]:
    from runtime.review.checklists.deal_operations import _touched, we_pay

    text = contract_text or ""
    found: list[dict[str, Any]] = []
    m = _RX_OBSOLETE.search(text)
    if m:
        sent = _sentence(text, m.start())
        repl = _fix_obsolete(sent)
        if repl != sent and not _touched(out, sent):
            found.append(_issue(1, "폐지된 도산·행위능력 용어(금치산·한정치산·회사정리)가 해지 사유에 남아 있음", sent, repl,
                                "금치산·한정치산(2013년 성년후견제)과 회사정리(2006년 채무자회생법)는 없어진 제도다. 상대방이 회생절차를 "
                                "신청해도 해지 사유에 해당하는지 다툼이 생긴다.",
                                "현행 용어 '파산 또는 회생절차 개시의 신청' 으로 바꾼다. 실익: 회생 신청 시 해지 근거 확보. 수용 가능성: 높음 — "
                                "법령 용어 정리. 양보안: 없음. 상대방 사유: 폐지된 법률 용어를 현행 법령에 맞게 정리하기 위한 요청입니다."))
    if we_pay(out, text):
        m = _RX_DEEMED.search(text)
        if m:
            sent = _sentence(text, m.start())
            if not re.search(r"검수|인수|합격", sent) and not _touched(out, sent):
                days = re.search(r"(\d+)\s*(?:영업)?일", sent)
                d = days.group(1) if days else "7"
                lead, _ = _split_lead(sent)
                repl = (lead + f"통지를 받은 당사자는 통지를 받은 날부터 {d}영업일 이내에 서면으로 회신하도록 "
                        "노력한다. 다만 회신이 없다는 사정만으로 통지 내용을 승낙한 것으로 보지 아니한다.")
                found.append(_issue(2, "통지에 회신이 없으면 승낙한 것으로 보는 간주 조항", sent, repl,
                                    "침묵만으로 상대방이 통지한 설계변경 대가·추가 정산·일정 연장이 확정될 수 있다. 연말·휴가철 담당자 부재에도 "
                                    "그대로 효력이 생긴다.",
                                    "간주 승낙을 없애고 회신 노력 의무로 바꾼다(검수 간주는 검수 조항의 요건에 따른다). 실익: 의도하지 않은 대금·"
                                    "일정 확정 차단. 수용 가능성: 보통. 양보안: 간주 효과를 통지서에 명시하고 담당자 이메일로 보낸 경우에 한해 "
                                    "기간을 늘려 인정. 상대방 사유: 쌍방 모두 담당자 부재로 인한 의도치 않은 합의를 막기 위한 요청입니다."))
        m = _RX_ADV_SAME_TIME.search(text)
        if m and re.search(r"보증|공제\s*증서|증권", _sentence(text, m.start())):
            sent = _sentence(text, m.start())
            if not _touched(out, sent):
                lead, body = _split_lead(sent)
                repl = lead + _RX_ADV_SAME_TIME.sub("선급금을 지급받기 전에", body, count=1)
                found.append(_issue(3, "선급금을 보증서 없이 먼저 지급하게 되는 순서", sent, repl,
                                    "'선급금 지급과 동시에' 증서를 내게 되어 있어, 증서가 늦어지면 보증 없이 선급금이 먼저 나간다.",
                                    "증서를 받은 뒤 지급하도록 순서를 바꾸고, 대금 조항의 선급금 지급 시점도 '계약 시' 에서 '보증서를 "
                                    "제출받은 날부터 [10]일 이내' 로 맞춘다. 보증기관·보증채권자·금액(부가세 포함)·기간(최종 검수 후 [30]일까지)과 "
                                    "기한 내 미제출 시 해제권을 함께 적는다. 실익: 선급금 회수 담보. 수용 가능성: 높음 — 보증서 제출은 이미 합의된 "
                                    "의무. 양보안: 계약 후 [14]일 안 제출. 상대방 사유: 합의된 보증서 제출과 선급금 지급의 순서를 정리하기 위한 "
                                    "요청입니다.", risk="HIGH"))
    return found


def ensure_hygiene(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    extra = hygiene_issues(out, contract_text)
    if not extra:
        return out
    return {**out, "issues": list(out.get("issues") or []) + extra}


__all__ = ["ensure_hygiene", "hygiene_issues"]
