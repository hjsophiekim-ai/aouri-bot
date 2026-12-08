"""임대차계약이 광고매체 집행형으로 오판돼 사전질문이 전부 광고 질문으로 바뀐 사고(2026-12-08) 회귀 테스트.

실측: 브랜드 공간용 건물 임차 계약서. 임대차 조항의 "간판, 광고물 등의 설치" 가 광고 거래 어휘로, "공급중단·영업을
중단" 이 매체 운영 어휘로 세어졌고, 담당자 설명의 "건물 노출도"·"엘리베이터"·"건물 전면 광고" 가 매체 집행 신호로 읽혀
집행형(확신)이 됐다. 사전질문 11개가 광고기간·송출 기준·미송출 환불 질문으로 모두 바뀌었다.
(당사자·건물 이름은 가렸다.)
"""
from __future__ import annotations

import unittest

from runtime.questions.ad_media_questions import AD_MEDIA_PREFIX
from runtime.review.ad_transaction_model import AD_MEDIA_PLACEMENT, AD_NOT_ADVERTISING, resolve_ad_transaction_model

LEASE = (
    "[페이지 1] 임대차계약서 계약확인 본인(당사)은 다음 사항 등 본 계약내용을 충분히 숙지하고 계약을 체결하는 것임.\n"
    "[페이지 2] 임대차계약서 본 임대차계약은 주식회사 갑부동산(이하 \"임대인\")과 주식회사 을(이하 \"임차인\")간에 체결한다.\n"
    "제5조(임대료) 임차인은 매월 말일까지 임대료를 지급한다.\n"
    "제9조(금지행위) 임차인은 타인에게 혐오감을 주거나 공용시설물에 방해가 되는 간판, 광고물 등의 설치, 상품 등을 방치하는 행위를 하여서는 아니된다.\n"
    "제10조(승인사항) 임차인은 다음 행위를 하고자 할 때에는 임대인의 승인을 받아야 한다. 1.임대차목적물내 실내장식, 칸막이, 광고물의 설치 또는 변경행위\n"
    "제12조(이용제한) 임대인은 임대료 연체 시 냉난방, 전기, 수도 등을 공급중단하는 등 제반설비의 이용을 제한할 수 있다.\n"
    "제15조(해지) 임차인이 자발적으로 영업을 중단하거나 해산결의를 하였을 때 임대인은 계약을 해지할 수 있다.\n"
)
FOCUS = (
    "브랜드 런칭 캠페인의 오프라인 거점으로 브랜드 미디어 공간(콘텐츠 전시 및 베이커리 카페)을 운영하고자 건물 전체를 임차함. "
    "유동인구가 많고 건물 노출도도 좋아 브랜드를 노출할 수 있음. 기존 시설 중 돔엘리베이터 2대는 남긴다. "
    "목적물에서 이루어질 행위: 제과 판매, 콘텐츠 전시, 브랜드 행사, 건물 전면 광고 등"
)


class LeaseIsNotAdContractTest(unittest.TestCase):
    def test_lease_title_beats_incidental_ad_words(self):
        m = resolve_ad_transaction_model(contract_text=LEASE, user_description=FOCUS)
        self.assertEqual(m.model, AD_NOT_ADVERTISING)
        self.assertTrue(m.confident)
        self.assertIn("임대차", m.basis)

    def test_user_chosen_contract_type_is_enough_without_title(self):
        body = LEASE.replace("임대차계약서", "계약서")
        m = resolve_ad_transaction_model(contract_text=body, user_description=FOCUS, contract_type_label="임대차계약서")
        self.assertEqual(m.model, AD_NOT_ADVERTISING)
        m = resolve_ad_transaction_model(contract_text=body, user_description=FOCUS, contract_type_code="real_estate_lease")
        self.assertEqual(m.model, AD_NOT_ADVERTISING)

    def test_generic_words_alone_never_make_confident_media_placement(self):
        """제목·유형 단서가 없어도, 원문에 송출·게재 행위가 없으면 설명의 일상어만으로 집행형을 확신하지 않는다."""
        body = LEASE.replace("임대차계약서", "계약서").replace("임대차계약", "계약")
        m = resolve_ad_transaction_model(contract_text=body, user_description=FOCUS)
        self.assertFalse(m.model == AD_MEDIA_PLACEMENT and m.confident, m)

    def test_real_ad_contract_title_is_not_gated(self):
        body = ("광고대행계약서\n제1조 광고주는 광고물을 매체사에 전달하고 매체사는 엘리베이터 모니터에 송출한다.\n"
                "제2조 송출 횟수는 1일 100회로 하며 광고기간은 3개월로 한다.\n제3조 광고료는 월말에 지급한다.")
        m = resolve_ad_transaction_model(contract_text=body, user_description="엘리베이터 광고 집행 위탁",
                                         contract_type_label="광고대행계약서")
        self.assertEqual(m.model, AD_MEDIA_PLACEMENT)
        self.assertTrue(m.confident)


class LeaseQuestionsTest(unittest.TestCase):
    def test_lease_gets_no_ad_media_questions(self):
        from runtime.questions.generator import generate_questions

        qs = generate_questions("을", "임대차계약서", detected_rule_ids=[], contract_text=LEASE, max_questions=11,
                                review_focus=FOCUS)
        ids = [q.question_id for q in qs]
        self.assertFalse([i for i in ids if i.startswith(AD_MEDIA_PREFIX)], ids)
        blob = " ".join(q.title for q in qs)
        for word in ("송출", "광고기간", "매체 위치"):
            self.assertNotIn(word, blob)


if __name__ == "__main__":
    unittest.main()


class WholeContractNatureGatesKeywordPacksTest(unittest.TestCase):
    """계약 전체를 읽은 판단이 키워드 질문 묶음보다 먼저다(2026-12-08)."""

    AD_HEAVY_LEASE = LEASE + (
        "제20조(옥상 광고) 임차인은 임대인의 승인을 받아 옥상에 광고물을 게재·송출할 수 있으며 송출 횟수·광고기간은 따로 정한다.\n"
    )

    def _plan(self, nature: str):
        from runtime.questions.contract_question_agent import ContractQuestionPlan
        from runtime.questions.model import Question

        q = Question(question_id="Q-AI-001-x", title="운영 위탁사가 공간을 점유하나요?", description="전대 해당 여부",
                     answer_type="text", required=False, options=[], tags=["topic:transaction_structure"], related_rule_ids=[])
        return ContractQuestionPlan(status="ai", contract_nature=nature, our_side="임차인", questions=[q])

    def test_ai_lease_judgment_blocks_ad_pack_even_with_ad_words(self):
        from runtime.questions.generator import generate_questions

        gr: dict = {}
        qs = generate_questions("을", "", detected_rule_ids=[], contract_text=self.AD_HEAVY_LEASE, max_questions=7,
                                review_focus=FOCUS, question_plan=self._plan("부동산 임대차(상가 건물 통임대)"), gate_report=gr)
        ids = [q.question_id for q in qs]
        self.assertFalse([i for i in ids if i.startswith(AD_MEDIA_PREFIX)], ids)
        self.assertEqual(ids[0], "Q-AI-001-x")
        self.assertEqual(gr["contract_nature"]["source"], "ai")
        self.assertIn("lease", gr["contract_nature"]["families"])

    def test_pack_allowed_follows_nature(self):
        from runtime.questions.contract_nature import ContractNature, pack_allowed, resolve_contract_nature

        n = resolve_contract_nature(plan=self._plan("광고 집행 위탁(위임)"))
        self.assertTrue(pack_allowed(n, "advertising"))
        self.assertFalse(pack_allowed(n, "construction"))
        n = resolve_contract_nature(plan=self._plan("임대차"))
        self.assertFalse(pack_allowed(n, "advertising"))
        # 성격을 모르면 막지 않는다(각 모델이 스스로 판단)
        self.assertTrue(pack_allowed(ContractNature(), "advertising"))
        # '도급' 만으로는 건설이 아니다(콘텐츠 제작도 도급)
        self.assertNotIn("construction", resolve_contract_nature(plan=self._plan("도급(콘텐츠 제작)")).families)

    def test_lease_fallback_asks_lease_facts_not_generic_templates(self):
        from runtime.questions.generator import generate_questions

        qs = generate_questions("을", "임대차계약서", detected_rule_ids=[], contract_text=LEASE, max_questions=7,
                                review_focus=FOCUS + " 베이커리는 직접 운영하지 않고 운영 위탁사가 운영할 예정")
        ids = [q.question_id for q in qs]
        self.assertIn("Q-LEASE-sublease-third-party", ids)   # 부정문("직접 운영하지 않고")을 '답함' 으로 읽지 않는다
        self.assertFalse([i for i in ids if i.startswith("Q-EFF-")], ids)


class QuestionWordsAreNotUserWordsTest(unittest.TestCase):
    """답변을 합친 요청문의 질문 문구가 담당자 설명으로 되읽히지 않는다(2026-12-08)."""

    MERGED = FOCUS + (
        "\n\n[사용자 확인 답변]\n"
        "- 광고기간, 매체 위치와 수량이 계약서(또는 별첨)에 확정되어 있나요?: 임대차계약이야 왜 광고계약을 물어봐.\n"
        "- 송출 횟수·시간대·1회 노출 길이 등 노출 기준이 정해져 있나요?: 송출이 아니라니깐\n"
        "- 중도해지가 가능한가요? 위약금이나 할인 반환 조건이 있나요?: 아니야"
    )

    def test_user_own_words_keeps_answers_drops_question_text(self):
        from runtime.questions.user_words import user_own_words

        t = user_own_words(self.MERGED)
        self.assertIn("송출이 아니라니깐", t)
        self.assertIn("브랜드 런칭", t)
        for w in ("광고기간", "매체 위치", "위약금", "할인 반환"):
            self.assertNotIn(w, t)

    def test_merged_answers_do_not_create_focus_issues(self):
        from runtime.review.user_focus import parse_user_focus_issues

        codes = {o.code for o in parse_user_focus_issues(self.MERGED, contract_text=LEASE)}
        self.assertNotIn("penalty_clause", codes)
        self.assertNotIn("privacy", codes)

    def test_merged_answers_do_not_reinforce_ad_model(self):
        body = LEASE.replace("임대차계약서", "계약서").replace("임대차계약", "계약")
        m = resolve_ad_transaction_model(contract_text=body, user_description=self.MERGED)
        self.assertFalse(m.model == AD_MEDIA_PLACEMENT and m.confident, m)
