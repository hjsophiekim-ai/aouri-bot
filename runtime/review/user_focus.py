from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class UserFocusObjective:
    code: str
    title: str
    keywords: list[str]

    def to_dict(self) -> dict[str, object]:
        return {"code": self.code, "title": self.title, "keywords": list(self.keywords)}


_OBJECTIVES: list[UserFocusObjective] = [
    # "지위"/"거래상"/"남용"을 단독 키워드로 두면(2026-09-02 이전) 계약
    # 어디에나 흔한 "본 협약상의 지위"(양도금지 조항 등, 대리점법과 무관)
    # 같은 문구에도 걸려 무관한 조항에 "대리점법상 불이익 제공" finding이
    # 붙는 실사례가 있었다 — "거래상 지위"/"지위 남용"처럼 실제 법률 용어에
    # 해당하는 복합구만 남기고 단독 일반 단어는 제거한다.
    UserFocusObjective(code="dealer_unfair_disadvantage", title="대리점법상 불이익 제공/거래상 지위 남용", keywords=["불이익", "불이익제공", "거래상 지위", "지위 남용", "지위남용", "대리점법", "공정거래"]),
    UserFocusObjective(code="dealer_management_interference", title="경영간섭/영업자율 침해", keywords=["경영간섭", "영업간섭", "인사", "가격", "판매가격", "가격통제", "영업정책", "강제", "지시"]),
    UserFocusObjective(code="dealer_cost_shift", title="비용전가(판촉비/광고비/반품비/원상회복)", keywords=["비용전가", "비용 전가", "비용부담", "판촉비", "판매장려금", "광고비", "반품", "원상회복"]),
    UserFocusObjective(code="termination_abuse", title="계약해지/물량축소/불이익 조치 남용", keywords=["해지", "종료", "물량", "축소", "중단", "불이익", "임의"]),
    UserFocusObjective(code="settlement_offset", title="정산/공제/상계/증빙(대금 리스크)", keywords=["정산", "상계", "공제", "차감", "증빙", "인보이스", "세금계산서"]),
    UserFocusObjective(code="delay_liquidated_damages", title="지체상금(지체상금율/공기지연 책임)", keywords=["지체상금", "공기", "공기지연", "지연", "지연손해금", "손해배상액의 예정", "지체"]),
    UserFocusObjective(code="penalty_clause", title="위약금/위약벌(과도한 페널티)", keywords=["위약금", "위약벌", "벌금", "패널티", "penalty"]),
    UserFocusObjective(code="unilateral_setoff", title="일방적 상계권(이의제기권 부재)", keywords=["일방적 상계", "상계권", "상계", "공제", "차감", "이의", "이의제기", "이의 제기"]),
    UserFocusObjective(code="unfair_unit_price_reduction", title="부당한 단가 인하(하도급/공사 단가 리스크)", keywords=["단가", "단가인하", "단가 인하", "감액", "대금감액", "부당", "하도급", "하도급법"]),
    UserFocusObjective(code="rpm_price_fixing", title="재판매가격 유지행위 강제(가격결정권 침해)", keywords=["재판매", "가격유지", "가격 유지", "판매가격", "가격결정", "가격 결정", "가격강제", "가격 강제", "가격 통제"]),
    UserFocusObjective(code="privacy", title="개인정보/처리위탁/재위탁/침해사고", keywords=["개인정보", "처리위탁", "재위탁", "침해사고", "유출", "개인정보 파기", "개인정보 반환"]),
    UserFocusObjective(code="dispute", title="분쟁해결/재판관할/준거법", keywords=["분쟁", "관할", "전속관할", "합의관할", "준거법", "중재", "조정"]),
    UserFocusObjective(code="exculpatory_clause", title="일방적 면책조항", keywords=["면책", "책임을 지지 아니한다", "책임을지지아니한다", "일체 책임", "일체의 책임", "귀책사유", "고의 또는 중과실", "면책 조항", "면책조항"]),
    UserFocusObjective(code="indemnification_recourse", title="구상권/소송비용 전가", keywords=["구상", "구상권", "소송비용", "변호사 보수", "변호사보수", "전액 배상", "손해 전부"]),
    UserFocusObjective(code="competition_restriction", title="경쟁/타 기관 거래 제한", keywords=["타 기관", "타기관", "유사한 계약", "유사 계약", "사전 통보", "사전통보", "겸업", "동종 업종", "독점적", "경쟁 관계"]),
    UserFocusObjective(code="publicity_marketing_consent", title="광고·판촉 활용 동의 제약", keywords=["광고", "판촉", "홍보", "마케팅", "대외 홍보", "사전 서면 동의", "서면 동의", "성적서 사용", "성과물 사용", "성적서의 사용"]),
    UserFocusObjective(code="external_terms_incorporation", title="외부 약관·내부규정 포괄편입", keywords=["약관", "내부규정", "운영규정", "업무규정", "시험검사업무규정", "준용한다", "따른다", "정하는 바에 따라", "별도로 정하는"]),
    UserFocusObjective(code="ambiguous_guarantee_joint_liability", title="지급보증/연대책임 등 모호한 확대해석 문구", keywords=["지급보증", "연대보증", "연대책임", "연대하여", "보증인", "책임을 진다", "일체의 책임을 진다"]),
    UserFocusObjective(code="termination_right_restricted", title="계약기간 대비 해지권 과도 제한", keywords=["해지할 수 없다", "중도해지", "해지 제한", "해지 불가", "갱신 거절", "자동 연장", "계약기간"]),
]

_OBJECTIVE_BY_CODE: dict[str, UserFocusObjective] = {o.code: o for o in _OBJECTIVES}


def get_objective_keywords(code: str) -> list[str]:
    """Public accessor: keyword list for a UserFocusObjective code, or []."""
    o = _OBJECTIVE_BY_CODE.get((code or "").strip())
    return list(o.keywords) if o else []


def list_objectives() -> list[UserFocusObjective]:
    """Public accessor: the full catalog of priority risk objectives."""
    return list(_OBJECTIVES)

def _objective_by_code(code: str) -> UserFocusObjective | None:
    c = (code or "").strip()
    if not c:
        return None
    for o in _OBJECTIVES:
        if o.code == c:
            return o
    return None


#: 특정 법률관계를 가리키는 낱말 — 요청문에 나와도 **계약 본문에 그 법률관계의 구조 신호가 있을 때만** 중점 이슈로 센다.
#: "시디즈의 하도급사인 ○○가 원단을 구입하는 계약" 처럼 당사자 소개에 나온 낱말로 하도급 단가 쟁점을 만들던 실측(2026-11-27).
_STATUTE_GATED_KEYWORDS: dict[str, re.Pattern[str]] = {
    "하도급": re.compile(r"하도급|하수급|수급사업자|원사업자|제조\s*위탁|수리\s*위탁|건설\s*위탁|용역\s*위탁|subcontract", re.I),
    "하도급법": re.compile(r"하도급|하수급|수급사업자|원사업자|제조\s*위탁|수리\s*위탁|건설\s*위탁|용역\s*위탁|subcontract", re.I),
    "대리점법": re.compile(r"대리점|위탁판매|판매\s*대리|dealer|distributor", re.I),
}


def _keyword_counts(k: str, low: str, contract_text: str | None) -> bool:
    if not k or k.lower() not in low:
        return False
    gate = _STATUTE_GATED_KEYWORDS.get(k)
    if gate is not None and contract_text is not None and not gate.search(contract_text):
        return False
    return True


def parse_user_focus_issues(text: str | None, contract_text: str | None = None) -> list[UserFocusObjective]:
    """요청문에서 중점 이슈를 뽑는다. `contract_text` 를 주면 특정 법률관계 낱말은 계약 구조 신호가 있을 때만 센다."""
    from runtime.questions.user_words import user_own_words

    # 사전질문 답변 블록의 질문 문구("위약금이나 할인 반환 조건이 있나요?")는 담당자가 제기한 쟁점이 아니다(2026-12-08)
    s = user_own_words(text).strip()
    if not s:
        return []
    low = s.lower()
    out: list[UserFocusObjective] = []

    for o in _OBJECTIVES:
        if any(_keyword_counts(k, low, contract_text) for k in o.keywords if k):
            out.append(o)

    parts = re.split(r"[\n\r,;/]+", s)
    for p in [x.strip() for x in parts if x.strip()]:
        if len(p) < 2:
            continue
        if any(o.title == p for o in out):
            continue
        if "대리점" in p and "불이익" in p:
            o = _objective_by_code("dealer_unfair_disadvantage")
            if o is not None:
                out.append(o)
            continue
        if "경영" in p and ("간섭" in p or "통제" in p):
            o = _objective_by_code("dealer_management_interference")
            if o is not None:
                out.append(o)
            continue

    uniq: dict[str, UserFocusObjective] = {}
    for o in out:
        uniq[o.code] = o
    result = list(uniq.values())

    # Order by where each objective is first raised in the user's text (not by
    # fixed catalog order). Otherwise, when a review_focus raises more concerns
    # than fit under max_questions, whichever objective happens to sit earlier
    # in _OBJECTIVES wins the slot regardless of what the user actually
    # emphasized -- e.g. a concern mentioned first in review_focus could get
    # silently dropped in favor of one the user mentioned last.
    def _first_pos(o: UserFocusObjective) -> int:
        best = len(low) + 1
        for k in o.keywords:
            if not k:
                continue
            idx = low.find(k.lower())
            if idx != -1 and idx < best:
                best = idx
        return best

    result.sort(key=_first_pos)
    return result


def objective_codes_to_clause_topics(codes: list[str]) -> set[str]:
    out: set[str] = set()
    for c in codes:
        if c in ("dealer_unfair_disadvantage",):
            out.update({"dealer_unfair", "termination"})
        if c in ("dealer_management_interference",):
            out.update({"dealer_unfair"})
        if c in ("dealer_cost_shift", "settlement_offset"):
            out.update({"cost_burden", "payment_settlement", "dealer_unfair"})
        if c in ("termination_abuse",):
            out.update({"termination", "dealer_unfair"})
        if c in ("delay_liquidated_damages", "penalty_clause", "unfair_unit_price_reduction"):
            out.add("payment_settlement")
        if c in ("unilateral_setoff",):
            out.update({"payment_settlement", "dealer_unfair"})
        if c in ("rpm_price_fixing",):
            out.add("dealer_unfair")
        if c in ("privacy",):
            out.add("personal_data")
        if c in ("dispute",):
            out.add("dispute")
        # exculpatory_clause / indemnification_recourse / competition_restriction /
        # publicity_marketing_consent intentionally have no clause_topic mapping:
        # classify_clause_topic() has no matching bucket for them (they'd fall
        # into the catch-all "other" topic, which most unrelated clauses also get,
        # causing over-broad matches). Rely on the per-code keyword match in
        # clause_level.py's focus_keywords_by_code_obj instead, which is precise.
    return out


def derive_focus_objectives_from_answers(answers: dict[str, object] | None) -> list[UserFocusObjective]:
    ans = dict(answers or {})
    out: list[UserFocusObjective] = []

    def _is_yes(v: object) -> bool:
        if isinstance(v, bool):
            return bool(v)
        if isinstance(v, (int, float)):
            return bool(v)
        if isinstance(v, str):
            s = v.strip().lower()
            return s in ("yes", "y", "true", "t", "1") or ("있" in s) or ("해당" in s)
        return False

    def _has_text(v: object) -> bool:
        return isinstance(v, str) and v.strip() != ""

    if _is_yes(ans.get("Q-DL-002-cost-shift")) or _is_yes(ans.get("Q-CA-001-dealer-cost")) or _is_yes(ans.get("Q-007-dealer")):
        out.append(_OBJECTIVES[2])
    if _is_yes(ans.get("Q-DL-003-settlement")):
        out.append(_OBJECTIVES[4])
    if _is_yes(ans.get("Q-DL-004-termination")):
        out.append(_OBJECTIVES[3])
    if _is_yes(ans.get("Q-DL-006-unfair-interference")):
        out.append(_OBJECTIVES[0])
        out.append(_OBJECTIVES[1])
    if _is_yes(ans.get("Q-DL-005-privacy")) or _is_yes(ans.get("Q-003-personal-data")):
        out.append(_OBJECTIVES[5])
    if _has_text(ans.get("Q-DL-007-dispute-special")):
        out.append(_OBJECTIVES[6])

    uniq: dict[str, UserFocusObjective] = {}
    for o in out:
        uniq[o.code] = o
    return list(uniq.values())
