"""사내변호사 검토 지적(2026-12-21, 설계 용역계약 + 과업내용서 + 견적서) 재발 방지.

실제 계약서 대신 같은 구조의 가상 문장만 쓴다(당사자: 가나/다라, “갑”/“을”).
"""
from __future__ import annotations

import unittest

from runtime.review.checklists.attachments import incorporated_issue, pending_phrases
from runtime.review.checklists.deal_operations import linked_and_promise_gaps, operations_gaps
from runtime.review.checklists.ip_transfer import derivative_issue
from runtime.review.output_quality_gate import contract_articles
from runtime.review.revision_set_check import _worse_for_us
from runtime.review.text_extract import _norm_text

OUT = {"our_party": {"label": "갑", "role": "발주자"}, "counterparty_label": "을", "issues": []}


class HeadingDotTest(unittest.TestCase):
    """PDF 에서 뽑은 글의 ".제19조(통지방법)" — 조를 못 읽어 그 조를 인용한 쟁점·요청이 모두 '없는 조항' 으로 보류됐다."""

    TEXT = "제18조(관할) 분쟁은 갑의 관할 법원으로 한다.\n.제19조(통지방법) 통지는 서면으로 한다.\n．제20조(특약사항) 특약은 별도로 한다."

    def test_norm_strips_stray_dot(self):
        t = _norm_text(self.TEXT)
        self.assertIn("\n제19조(통지방법)", t)
        self.assertIn("\n제20조(특약사항)", t)

    def test_gate_reads_dotted_heading(self):
        arts = contract_articles(self.TEXT)
        self.assertTrue({"19", "20"} <= arts, arts)


class PendingMarkTest(unittest.TestCase):
    def test_draft_marks_and_blank_date(self):
        text = ("착공이 【60】일 이내에 이루어지지 않으면 해지할 수 있다.\n계약면적 약 100㎡ 【실측 후 확정】\n"
                "2026년 12월 일\n【문서 1/2 · 기본 계약서】 가나.pdf")
        words = [w for w, _ in pending_phrases(text)]
        self.assertIn("【60】", words)
        self.assertIn("【실측 후 확정】", words)
        self.assertTrue(any("12월" in w for w in words), words)
        self.assertFalse(any("문서" in w for w in words), words)

    def test_heading_brackets_are_not_pending(self):
        self.assertEqual(pending_phrases("【계약 개요】 다음과 같이 정한다."), [])


class IncorporatedDocTest(unittest.TestCase):
    def test_quote_incorporated_but_missing(self):
        text = "제3조(계약금액) ① 계약금액은 금 일억원으로 한다.\n② 용역비 내역은 2026.12.09 제출 견적서로 갈음한다."
        it = incorporated_issue(OUT, text)
        self.assertIsNotNone(it)
        self.assertIn("견적서", it["title"])
        self.assertIn("본문이 우선", it["action"])

    def test_uploaded_together_is_not_flagged(self):
        text = ("② 용역비 내역은 견적서로 갈음한다.\n\n【문서 2/2 · 견적서】 견적.pdf\nGRAND TOTAL ₩100,000,000")
        self.assertIsNone(incorporated_issue(OUT, text))


class CostCapTest(unittest.TestCase):
    def test_third_party_costs_paid_by_us_are_not_counterparty_claims(self):
        text = ("제6조(비용) 인허가에 필요한 전문업체 비용 및 관공서 납부비 등 실비는 “갑”이 부담한다.\n"
                "제7조(대금) “갑”은 계약금액을 지급한다.")
        keys = [g["key"] for g in operations_gaps(OUT, text)]
        self.assertNotIn("COST-CAP", keys)

    def test_counterparty_claimed_expense_still_flagged(self):
        text = "제6조(비용) “을”은 용역 수행에 든 출장비 등 실비를 “갑”에게 청구할 수 있다."
        gaps = [g for g in operations_gaps(OUT, text) if g["key"] == "COST-CAP"]
        self.assertTrue(gaps)
        self.assertNotIn("예비비", gaps[0]["label"])


class BanTermTest(unittest.TestCase):
    def test_consent_wording_counts_as_existing_ground(self):
        text = ("제10조(양도 금지) “을”은 이 계약상 권리를 제3자에게 양도하거나 하도급할 수 없다.\n"
                "제12조(계약의 해지) “갑”은 다음 각 호의 경우 계약을 해지할 수 있다.\n"
                "2. “을”이 “갑”의 승낙없이 계약상 권리를 제3자에게 양도, 하도급한 경우")
        keys = [g["key"] for g in linked_and_promise_gaps(OUT, text, [])]
        self.assertNotIn("BAN-TERM", keys)


class WorseThanOriginalTest(unittest.TestCase):
    def test_our_forum_replaced_by_specific_court(self):
        why = _worse_for_us("분쟁은 “갑”의 관할 법원으로 한다.", "분쟁은 서울중앙지방법원을 전속 관할로 한다.", ["갑"], ["을"])
        self.assertIn("관할", why)

    def test_new_claim_right_for_counterparty(self):
        why = _worse_for_us("실비는 “갑”이 부담한다.", "“을”은 사전 승인된 실비·예비비를 “갑”에게 청구할 수 있다.", ["갑"], ["을"])
        self.assertIn("청구권", why)

    def test_neutral_edit_passes(self):
        self.assertEqual(_worse_for_us("대금은 10일 이내 지급한다.", "대금은 검수 후 10일 이내 지급한다.", ["갑"], ["을"]), "")


class DerivativeRightsTest(unittest.TestCase):
    def test_grant_without_derivative_right(self):
        text = "제9조(권리 귀속) 성과물의 지적재산권은 “갑”에게 귀속된다."
        it = derivative_issue(OUT, text)
        self.assertIsNotNone(it)
        rep = it["rewrite"]["replacement_text"]
        self.assertIn("2차적저작물작성권", rep)
        self.assertIn("“을”은", rep)
        self.assertIn("“갑”이 지정하는", rep)

    def test_already_has_derivative_right(self):
        text = "성과물의 저작권(2차적저작물작성권 포함)은 “갑”에게 귀속된다."
        self.assertIsNone(derivative_issue(OUT, text))

    def test_rights_to_counterparty_not_flagged(self):
        self.assertIsNone(derivative_issue(OUT, "성과물의 저작권은 “을”에게 귀속된다."))


if __name__ == "__main__":
    unittest.main()


class CourtVenueTest(unittest.TestCase):
    def test_seoul_districts(self):
        from runtime.review.court_venue import court_for_address
        self.assertEqual(court_for_address("서울특별시 송파구 가나로 1"), "서울동부지방법원")
        self.assertEqual(court_for_address("서울 강남구 다라로 2"), "서울중앙지방법원")
        self.assertEqual(court_for_address("부산광역시 해운대구"), "부산지방법원")
        self.assertEqual(court_for_address("경기도 수원시"), "")

    def test_forum_to_our_hq_court_is_allowed(self):
        why = _worse_for_us("분쟁은 “갑”의 관할 법원의 판결에 따른다.", "서울동부지방법원을 제1심 관할법원으로 한다.", ["갑"], ["을"],
                            evidence="우리 본점 주소: 서울특별시 송파구 가나로 1")
        self.assertEqual(why, "")

    def test_forum_without_address_evidence_is_held(self):
        why = _worse_for_us("분쟁은 “갑”의 관할 법원의 판결에 따른다.", "서울동부지방법원을 제1심 관할법원으로 한다.", ["갑"], ["을"])
        self.assertIn("관할", why)


class HygieneTest(unittest.TestCase):
    TEXT = ("제12조(해지) ① “갑”은 다음 각 호의 경우 해지할 수 있다.\n"
            "1. “을”이 어음 부도, 금치산, 한정치산, 파산선고 또는 회사정리의 신청 등으로 계약이행이 불가능한 경우\n"
            "2. “을”이 계약을 위반한 경우\n"
            "제4조(대금)\n③ 2항의 선급금 지급함과 동시에 “을”은 “갑”에게 선급금 전액에 대한 공제증서를 제출하여야 한다.\n"
            "제19조(통지)\n② 통지를 받은 날로부터 7일 이내에 회신이 없는 경우에는 통지내용을 승낙한 것으로 본다.")

    def test_three_fixes(self):
        from runtime.review.checklists.legal_hygiene import hygiene_issues
        its = {i["id"]: i["rewrite"] for i in hygiene_issues(OUT, self.TEXT)}
        self.assertEqual(set(its), {"HYG-01", "HYG-02", "HYG-03"})
        self.assertIn("파산 또는 회생절차 개시의 신청", its["HYG-01"]["replacement_text"])
        self.assertNotIn("2.", its["HYG-01"]["target_text"])
        self.assertNotIn("승낙한 것으로 본다", its["HYG-02"]["replacement_text"])
        self.assertTrue(its["HYG-03"]["replacement_text"].startswith("③ 선급금을 지급받기 전에"))

    def test_supplier_side_not_flagged_for_payer_items(self):
        from runtime.review.checklists.legal_hygiene import hygiene_issues
        out = {**OUT, "our_party": {"label": "을", "role": "수급인"}, "counterparty_label": "갑"}
        self.assertEqual([i["id"] for i in hygiene_issues(out, self.TEXT)], ["HYG-01"])


class IncorporationMirrorTest(unittest.TestCase):
    TEXT = ("제3조 ④ 설계 용역비 내역은 2026.12.09 제출 견적서로 갈음한다.\n"
            "【문서 2/2 · 과업내용서】 b.pdf\nC-5. 설계 용역비 내역은 2026.12.09 견적서로 갈음하며 공사비 적산은 별도\n"
            "5) 설계 용역 견적서(2026.12.09 제출본으로 갈음, 공사 적산 별도)")

    def test_mirrors_only_after_engine_limited_one(self):
        from runtime.review.checklists.attachments import incorporation_mirror
        self.assertEqual(incorporation_mirror({"issues": []}, self.TEXT), [])
        out = {"issues": [{"rewrite": {"target_text": "제3조 ④ 설계 용역비 내역은 2026.12.09 제출 견적서로 갈음한다.",
                                       "replacement_text": "… 견적서를 용역비 산출 근거로만 원용하며 지불조건은 적용하지 아니한다."}}]}
        reps = [i["rewrite"]["replacement_text"] for i in incorporation_mirror(out, self.TEXT)]
        self.assertEqual(len(reps), 2)
        self.assertIn("갈음하며(견적서는 용역비 산출 근거로만 원용하며", reps[0])
        self.assertIn("제출본으로 갈음, 용역비 산출 근거로만 원용, 공사 적산 별도", reps[1])


class DesignGapTest(unittest.TestCase):
    TEXT = ("인테리어 설계 용역 계약서. 설계 디자인 감리 설계 디자인 BI 디자인 설계.\n"
            "제4조(대금) ① 선급금 40%: 계약 시. 중도금 50%: 실시설계 납품 및 제8조에 따른 검수 완료 후 10일 이내. 잔금 10%: 감리 완료 후.\n"
            "제9조(권리) ① 대가의 지급이 이루어 지지 않은 자료는 제외한다. ③ “을”은 “갑”과 협의된 관련 사진 자료를 홍보 등에 사용할 수 있다.\n"
            "제11조(양도) “을”은 합의된 디자인 협력업체를 활용할 수 있다.\n"
            "제16조(정산) 금액은 계약서 상의 설계단계에 의하여 산정한다. “을”은 기지급 대가를 환불한다.\n"
            "제18조(관할) 분쟁은 “갑”의 관할 법원의 판결에 따른다.\n"
            "- 대체자재 제안 검토 및 승인(최종 발주·시공 승인은 “갑”과 시공사 담당). 수량은 착수 전 협의. 면적 약 100㎡ 【실측 후 확정】\n"
            "건축주(“갑”)\n주 소: 서울특별시 송파구 가나로 1\n설계사(“을”)\n주 소: 서울시 용산구 다라로 2\n")

    def test_all_design_gaps(self):
        from runtime.review.checklists.design_service import design_gaps
        keys = {g["key"] for g in design_gaps(OUT, self.TEXT, [])}
        self.assertEqual(keys, {"DS-PUBLICITY", "DS-PREDISCLOSE", "DS-UNPAID", "DS-SUBCON", "DS-INTEGRITY", "DS-DEFER",
                                "DS-RATIO", "DS-ROLE", "DS-REFUND", "DS-AREA", "DS-COURT"})
        court = next(g for g in design_gaps(OUT, self.TEXT, []) if g["key"] == "DS-COURT")
        self.assertIn("서울동부지방법원", court["ask"])

    def test_engine_already_handled(self):
        from runtime.review.checklists.design_service import design_gaps
        out = {**OUT, "issues": [{"id": "I-9", "rewrite": {"target_text": "x", "replacement_text":
               "“을”은 “갑”이 공개하기 전까지 SNS에 공개하지 아니한다."}}]}
        self.assertNotIn("DS-PREDISCLOSE", {g["key"] for g in design_gaps(out, self.TEXT, [])})

    def test_supplier_side_skipped(self):
        from runtime.review.checklists.design_service import design_gaps
        out = {**OUT, "our_party": {"label": "을", "role": "수급인"}, "counterparty_label": "갑"}
        self.assertEqual(design_gaps(out, self.TEXT, []), [])

    def test_accept_pay_not_triggered_by_summary_table(self):
        keys = {g["key"] for g in operations_gaps(OUT, self.TEXT)}
        self.assertNotIn("ACCEPT-PAY", keys)

    def test_counterparty_address_is_not_ours(self):
        from runtime.review.court_venue import our_courts
        self.assertEqual(our_courts(self.TEXT, ["갑"], ["을"]), {"서울동부지방법원"})


class FixedPointTest(unittest.TestCase):
    EV = "목표: 12월 착수, 2027.01.15 BI 확정, 01.31 설계 마감, 02.15 공사 착수"

    def test_fill_known_dates(self):
        from runtime.review.checklists.fixed_points import fill_known_dates
        s = "BI 확정일은 2027년 1월 [ ], 설계 마감일은 2027년 1월 [ ], 공사 착수(2027년 2월 [ ] 목표)"
        self.assertEqual(fill_known_dates(s, self.EV),
                         "BI 확정일은 2027년 1월 15일, 설계 마감일은 2027년 1월 31일, 공사 착수(2027년 2월 15일 목표)")

    def test_unknown_or_ambiguous_date_stays_blank(self):
        from runtime.review.checklists.fixed_points import fill_known_dates
        self.assertEqual(fill_known_dates("잔금은 2027년 3월 [ ]일에 지급", self.EV), "잔금은 2027년 3월 [ ]일에 지급")
        ev = "2027.01.10 BI 확정 시안, 2027.01.20 BI 확정 최종"
        self.assertIn("[ ]", fill_known_dates("BI 확정 2027년 1월 [ ]", ev))

    def test_restore_dropped_law(self):
        from runtime.review.checklists.fixed_points import restore_laws
        t = "건축법, 소방시설공사업법, 산업안전보건법, 중대재해처벌법 등 관련 법령을 준수"
        r = "건축법, 소방시설공사업법, 산업안전보건법 등 관련 법령과 식품위생법을 준수"
        self.assertEqual(restore_laws(t, r), "건축법, 소방시설공사업법, 산업안전보건법, 중대재해처벌법 등 관련 법령과 식품위생법을 준수")
        self.assertEqual(restore_laws("민법에 따른다", "상법에 따른다"), "상법에 따른다")

    def test_defect_and_priority_gaps(self):
        from runtime.review.checklists.design_service import design_gaps
        t = DesignGapTest.TEXT + "하자담보책임기간 당 프로젝트의 준공완료 시까지. 과업내용서와 견적서를 별첨한다.\n"
        keys = {g["key"] for g in design_gaps(OUT, t, [])}
        self.assertTrue({"DS-DEFECT", "DS-PRIORITY"} <= keys)
        t2 = t.replace("준공완료 시까지", "준공일부터 1년").replace("별첨한다.", "별첨한다. 문서의 우선순위는 계약서, 과업내용서, 견적서 순이다.")
        keys2 = {g["key"] for g in design_gaps(OUT, t2, [])}
        self.assertFalse({"DS-DEFECT", "DS-PRIORITY"} & keys2)


class EventContractTest(unittest.TestCase):
    TEXT = ("교육 계약서. 갑의 장학생 교육 캠프를 을이 수행한다. 교육생 교육 강사 교육 캠프 교육 연수원 숙박.\n"
            "제3조 (계약당사자의 책임)\n1 “을”은 교육을 수행하여야 한다.\n"
            "제4조 (강사)\n1 “을”이 부득이한 사유로 강사를 교체할 경우, “을”은 “갑”의 사전 동의를 얻어야 한다.\n"
            "제6조 (보수)\n1 총액은 61,200,000원으로 한다. 실제 장학생이 60명에 미달하는 경우, 인원에 따라 변동하는 항목은 실제 인원에 따른 "
            "실비를 적용하고, 그 외 항목은 할인 전 견적 금액을 적용하여 총액을 다시 산정한다. “을”은 선급금을 지급받음과 동시에 "
            "선급금 지급보증보험증권을 “갑”에게 제출하여야 한다.\n"
            "제7조 (교육장소)\n1 “을”은 ○○연수원에서 교육을 수행한다.\n"
            "제9조 (기밀)\n1 “을”이 제출한 운영보고서와 영상·사진은 “갑”이 사용할 수 있다.\n"
            "제10조 (해지)\n1 본 계약은 다음 각 호의 경우에 해지된다.\n1. 합의한 경우\n"
            "2 다음 각호의 사유가 있으면 즉시 해지할 수 있다.\n1. 파산 신청이 있는 경우\n2. 압류가 있는 경우\n"
            "3. 이행할 수 없음이 명백한 경우\n4. 시정 요구 후 14일 이내에 시정하지 않은 경우\n"
            "3 을의 귀책으로 해지된 경우 산출물을 제출하여야 한다.\n"
            "제12조 (개인정보보호)\n1 “갑”과 “을”은 개인정보보호법을 준수해야 한다.\n")

    def test_event_and_scenario_gaps(self):
        keys = {g["key"] for g in operations_gaps(OUT, self.TEXT)}
        self.assertTrue({"EV-SAFETY", "EV-PORTRAIT", "EV-PRIVACY", "EV-VENUE", "EV-INSTRUCTOR", "EV-REPORT-DUE",
                         "EV-PROOF", "SC-DISCOUNT"} <= keys, keys)

    def test_supplier_side_has_no_event_gaps(self):
        out = {**OUT, "our_party": {"label": "을", "role": "수급인"}, "counterparty_label": "갑"}
        keys = {g["key"] for g in operations_gaps(out, self.TEXT)}
        self.assertFalse({k for k in keys if k.startswith(("EV-", "SC-"))})

    def test_advance_received_wording(self):
        from runtime.review.checklists.legal_hygiene import hygiene_issues
        reps = [i["rewrite"]["replacement_text"] for i in hygiene_issues(OUT, self.TEXT)]
        self.assertTrue(any("선급금을 지급받기 전에" in r for r in reps), reps)

    def test_placement_path_anchor_and_item_number(self):
        from runtime.review.checklists.placement import place
        out = {"issues": [
            {"id": "A", "clause_path": "별첨 1, 제2조 제1항", "rewrite": {"target_text": "을의 귀책으로 해지된 경우 산출물을 제출하여야 한다.",
                                                                     "replacement_text": "x", "location": ""}},
            {"id": "B", "clause_path": "제10조 제2항", "rewrite": {"target_text": "", "replacement_text": "5. 교육을 중단한 경우",
                                                               "location": "제10조 제2항 제4호 뒤에 제5호 신설"}},
            {"id": "C", "clause_path": "제10조 제2항", "rewrite": {"target_text": "", "replacement_text": "5. 무단 양도한 경우",
                                                               "location": "제10조 제2항 제4호 뒤에 제5호 신설"}}]}
        res = {i["id"]: i for i in place(out, self.TEXT)["issues"]}
        self.assertEqual(res["A"]["clause_path"], "제10조 제3항")
        self.assertTrue(res["B"]["rewrite"]["anchor_text"].startswith("시정 요구 후 14일"))
        self.assertTrue(res["C"]["rewrite"]["replacement_text"].startswith("6. "))
        self.assertIn("제6호 신설", res["C"]["rewrite"]["location"])


class PlainDigitMarkerTest(unittest.TestCase):
    def test_plain_digit_paragraph_style(self):
        from runtime.review.revision_set_check import _RX_LEAD_MARK, _marker
        body = "제4조 (강사)\n1 “을”은 교육한다.\n2 “을”은 성실히 한다.\n3 “을”이 강사를 교체한다.\n제5조 (효력)\n"
        self.assertEqual(_marker(body, "4", 4), "4 ")
        self.assertEqual(_RX_LEAD_MARK.sub("", "4 “을”은 사본을 제출한다."), "“을”은 사본을 제출한다.")
        self.assertEqual(_RX_LEAD_MARK.sub("", "60명 기준"), "60명 기준")
        self.assertEqual(_marker("제3조 (가)\n① 가나\n② 다라\n", "3", 3), "③ ")

    def test_loose_handled_match_does_not_hide_gap(self):
        from runtime.review.checklists.event_service import event_gaps
        out = {**OUT, "issues": [{"id": "I-4", "rewrite": {"target_text": "x", "replacement_text":
               "취소 비용은 영수증 등 증빙으로 확인되는 금액에 한한다. 사본을 체결 후 [7]일 이내에 제출한다."}}]}
        keys = {g["key"] for g in event_gaps(out, EventContractTest.TEXT, [])}
        self.assertTrue({"EV-PROOF", "EV-REPORT-DUE"} <= keys, keys)


class ContentProductionTest(unittest.TestCase):
    OUT = {"our_party": {"label": "가나", "role": "위탁자"}, "counterparty_label": "다라", "issues": []}
    TEXT = ("영상 콘텐츠 제작 계약서. “가나”와 “다라”는 영상 제작 계약(이하 “본 계약”이라 한다)을 체결한다.\n"
            "제2조 (정의) 2. “원본 파일”이란 영상물의 최종 마스터 파일, 촬영 원본, 편집 프로젝트 파일을 말한다.\n"
            "제3조 (범위) 영상 기획, 촬영, AI 생성·합성, 편집, 쇼츠 편집, 스틸 촬영, 영상 후반 작업, 영상 납품.\n"
            "제7조 (출연자) ① 출연자의 모델 계약은 “가나”가 출연자 측과 직접 체결한다. 출연자 출연자 모델 소속사 출연자.\n"
            "제10조 (AI) ① “다라”는 AI 도구가 영상물의 상업적 이용을 허용하는 것임을 보증한다. ② 출연자 AI 합성은 모델 계약 범위에서만 한다.\n"
            "제11조 (납품 및 검수)\n① 영상물을 납품한다.\n② 검수를 받는다.\n③ 원본 파일을 제출한다.\n④ 백업한다.\n"
            "제13조 (권리) ① 영상물의 저작재산권은 대금 지급과 동시에 “가나”에 귀속된다.\n"
            "제18조 (불가항력) 천재지변 등으로 이행하지 못한 경우 그 당사자는 책임을 지지 아니한다.\n"
            "제6조 (대금) 선금 30%를 지급한다.\n")

    def test_content_gaps(self):
        keys = {g["key"] for g in operations_gaps(self.OUT, self.TEXT)}
        self.assertTrue({"CT-AI-NONCOPY", "CT-AI-SOURCE", "CT-AI-TOOL", "CT-AI-LABEL", "CT-TALENT", "CT-EXTRA",
                         "CT-DEFECT", "CT-FORCE"} <= keys, keys)

    def test_no_agency_devices_when_we_sign_talent(self):
        keys = {g["key"] for g in operations_gaps(self.OUT, self.TEXT)}
        self.assertFalse({k for k in keys if k.startswith("AG-")}, keys)

    def test_own_contract_definition_is_not_subcontract(self):
        from runtime.review.checklists.deal_operations import _DOWNSTREAM_DEF
        self.assertIsNone(_DOWNSTREAM_DEF.search("영상 제작 계약(이하 “본 계약”이라 한다)을 체결한다."))
        self.assertIsNotNone(_DOWNSTREAM_DEF.search("“모델 계약”이란 출연자와 체결하는 계약을 말한다."))

    def test_force_majeure_rule_ignores_cost_sharing(self):
        from runtime.review.checklists.content_ai import content_gaps
        t = self.TEXT.replace("그 당사자는 책임을 지지 아니한다", "비용은 협의하여 정한다")
        self.assertNotIn("CT-FORCE", {g["key"] for g in content_gaps(self.OUT, t, [])})

    def test_out_of_order_paragraph_insert_moves_to_end(self):
        from runtime.review.checklists.placement import place
        out = {"issues": [{"id": "X", "clause_path": "제11조", "rewrite": {"target_text": "", "replacement_text": "⑤ 표현을 승인받는다.",
                                                                         "location": "제11조 ② 뒤에 ⑤ 신설"}}]}
        rw = place(out, self.TEXT)["issues"][0]["rewrite"]
        self.assertEqual(rw["location"], "제11조 ④ 뒤에 ⑤ 신설")
        self.assertTrue(rw["anchor_text"].startswith("백업한다"))


class ShortFormPostingTest(unittest.TestCase):
    """2026-12-23 숏폼 광고 계약(가나 = 우리 위임인, 다라 = 대행사) — 답변·계약서 충돌, 번호, 게시형 규칙."""
    TEXT = ("표준 광고 계약서\n【계약 내역】\n계약 금액\n일금 육백만원정 (\\ 6,000,000) *부가세 별도\n"
            "전자세금계산서 발행일\n2027년 2월 5일\n대금 지급 일정\n~ 2027년 2월 19일\n대금 입금 계좌\n가나은행 100-200-300400 (다라)\n"
            "캠페인 참여 크리에이터\n갑크리에이터 (4,000,000원)\n을크리에이터 (2,000,000원)\n"
            "유튜브 쇼츠 업로드, 업로드일부터 120일간 전체 공개로 유지\n"
            "제 3 조 지식재산권\n1. \n저작물에 대한 권리는 “다라”에게 있다.\n2. \n“다라”는 제3자의 권리를 침해하지 아니함을 보증한다.\n"
            "3. \n“가나” 또는 “다라”는 회사의 업무 홍보 등을 위하여 본 계약 목적에 위반되지 않는 범위 내에서 용역의 결과물을 이용할 수 있다.\n"
            "제 4 조 용역의 범위\n1. \n기획안의 수정은 최대 2회까지 가능하다.\n2. \n크리에이터가 업로드한다. 크리에이터 크리에이터.\n"
            "3. \n“가나”가 3일 이내에 통지하지 않으면 승인된 것으로 간주한다.\n"
            "4. \n광고 활용을 위해서는 “다라”와의 사전 협의를 통해 라이선스를 계약 및 발급받아야 한다.\n"
            "제 4 조의 2 제품 제공\n1. \n“가나”는 제품을 제공하며, 제공 제품의 가액은 계약 금액 산정 시 반영되었다.\n"
            "제 8 조 손해배상\n1. \n손해배상금은 본 계약 금액을 초과하지 않는다.\n"
            "2. \n천재지변, 플랫폼 정책 변경 등으로 인하여 발생시킨 손해에 대하여\n책임을 지지 아니한다.\n"
            "4. \n“다라”는 지연일수만큼 계산된 지체상금을 “가나”에게\n반환한다.\n"
            "5. \n“가나”가 대금 지급 일정까지 대금을 지급하지 못하는 경우, 지연일수만큼 전체비용에서 연 12% 비율로 계산된 지연손해금을 전체비용에 가산해 지급한다.\n"
            "6. \n기획안을 제공한 경우 : 계약 금액의 20% 배상\n초안을 전달한 경우 : 계약 금액의 70% 배상\n"
            "제 9 조 분쟁 해결\n분쟁의 발생시 서울중앙지방법원을 관할법원으로 한다.\n")
    ANSWERS = {"q1": "600만원 어치의 제품을 계약금액으로 지급하는 구조입니다."}

    def test_conflict_detected(self):
        from runtime.review.checklists.answer_conflict import conflict_note, consideration_conflict
        c = consideration_conflict(self.TEXT, self.ANSWERS["q1"])
        self.assertIsNotNone(c)
        self.assertGreaterEqual(len(c["evidence"]), 3)
        self.assertIn("항목별 금액(합계가 계약금액과 같음)", c["evidence"])
        self.assertIn("원칙 36", conflict_note(self.TEXT, self.ANSWERS["q1"]))
        # 계약서에 현금 장치가 없으면(진짜 바터 계약) 충돌이 아니다
        self.assertIsNone(consideration_conflict("계약 금액: 제품 2대 제공. 제5조 제품을 인도한다.", self.ANSWERS["q1"]))

    def test_guard_drops_cash_rewrites_and_adds_confirm_item(self):
        from runtime.review.checklists.answer_conflict import ISSUE_ID, guard_consideration
        out = {"issues": [
            {"id": "I-01", "title": "표지가 현금 지급처럼 적혀 있음", "rewrite": {
                "target_text": "일금 육백만원정 (\\ 6,000,000) *부가세 별도",
                "replacement_text": "계약 금액은 제공 제품으로 갈음하여 지급하며, 현금 등 별도의 대가를 지급할 의무가 없다."}},
            {"id": "I-06", "title": "배상 한도", "rewrite": {
                "target_text": "손해배상금은 본 계약 금액을 초과하지 않는다.",
                "replacement_text": "손해배상금은 본 계약 금액을 초과하지 않는다. 다만 고의로 인한 손해는 그러하지 아니하다. "
                                    "배상액을 산정할 때에는 이미 제공한 제공 제품의 가액을 공제한다."}},
            {"id": "N-03", "title": "지연손해금", "rewrite": {
                "target_text": "“가나”가 대금 지급 일정까지 대금을 지급하지 못하는 경우",
                "replacement_text": "“가나”가 제공 제품을 배송하지 못하는 경우 미배송 제품 가액에 대하여 지연손해금을 청구할 수 있다."}},
        ]}
        res = guard_consideration(out, self.TEXT, self.ANSWERS)
        ids = [it["id"] for it in res["issues"]]
        self.assertEqual(ids[0], ISSUE_ID)
        self.assertNotIn("I-01", ids)
        i06 = next(it for it in res["issues"] if it["id"] == "I-06")
        self.assertIn("고의", i06["rewrite"]["replacement_text"])
        self.assertNotIn("공제", i06["rewrite"]["replacement_text"])
        ans = res["issues"][0]
        self.assertEqual(ans["action_type"], "체결 전 확인")
        self.assertIn(" / ", ans["rewrite"]["replacement_text"])
        self.assertTrue(ans["clause_path"].startswith("제4조의2"))
        self.assertTrue(ans["quote"])

    def test_posting_rules(self):
        from unittest import mock

        import runtime.review.checklists.deal_operations as D
        with mock.patch.object(D, "we_pay", return_value=True):
            keys = {g["key"] for g in operations_gaps({"issues": []}, self.TEXT)}
        for k in ("IF-MORALS", "IF-CHANGE", "IF-DISCLOSE", "IF-REWORK", "IF-LICENSE", "IF-OUTSIDE", "TERM-COMP-CAP",
                  "LD-WORD", "LATE-BASE", "VENUE-EXCL"):
            self.assertIn(k, keys)
        # 소액 게시형 — 별지 확약서·선금 서류를 붙이지 않고, 납품형 하자 보수도 쓰지 않는다
        self.assertFalse({"AG-UNDERTAKE", "AG-PRECOND", "CT-DEFECT"} & keys, keys)

    def test_posting_rules_skip_production_contract(self):
        from unittest import mock

        import runtime.review.checklists.influencer as F
        prod = ("영상 제작 계약. 제11조 납품 및 검수 ① 영상물을 납품한다. 제13조 권리 ① 저작권은 우리에게 귀속된다.\n"
                "제15조 분쟁은 서울중앙지방법원을 제1심 전속적 합의관할로 한다.")
        with mock.patch("runtime.review.checklists.deal_operations.we_pay", return_value=True):
            keys = {g["key"] for g in F.influencer_gaps({"issues": []}, prod, [])}
        self.assertFalse({k for k in keys if k.startswith("IF-")}, keys)
        self.assertNotIn("VENUE-EXCL", keys)

    def test_dot_numbered_paragraph_inserts(self):
        from runtime.review.checklists.placement import place
        out = {"issues": [
            {"id": "A", "clause_path": "제3조", "rewrite": {"target_text": "", "replacement_text": "4. 이용권을 부여한다.",
                                                          "location": "제3조 제1항 마지막 문장 뒤에 제4항 신설"}},
            {"id": "B", "clause_path": "제3조", "rewrite": {"target_text": "", "replacement_text": "5. 동의를 확보한다.",
                                                          "location": "제3조 제2항 뒤에 제5항 신설"}}]}
        res = place(out, self.TEXT)["issues"]
        self.assertEqual(res[0]["rewrite"]["location"], "제3조 제3항 뒤에 제4항 신설")
        self.assertEqual(res[1]["rewrite"]["location"], "제3조 제3항 뒤에 제5항 신설")
        self.assertTrue(res[0]["rewrite"]["anchor_text"].startswith("“가나” 또는"))

    def test_dot_marker_and_lead_number(self):
        from runtime.review.checklists.our_side import keep_item_number
        from runtime.review.revision_set_check import _marker
        self.assertEqual(_marker(self.TEXT, "3", 4), "4. ")
        self.assertEqual(keep_item_number("“가나”가 3일 이내에 통지하지 않으면", "3. “다라”는 승인 후 업로드한다. “가나”가 5일 이내에"),
                         "“다라”는 승인 후 업로드한다. “가나”가 5일 이내에")

    def test_new_article_heads(self):
        from runtime.review.revision_set_check import _RX_NEW_ART_AFTER, _renumber_head
        self.assertIsNotNone(_RX_NEW_ART_AFTER.match("제9조 뒤, 서명 전 제10조 신설"))
        self.assertEqual(_renumber_head("제 10 조 크리에이터 확약서\n1. 내용", "11"), "제 11 조 크리에이터 확약서\n1. 내용")
        self.assertEqual(_renumber_head("제10조(존속) 내용", "10"), "제10조(존속) 내용")

    def test_blanks_are_pre_signing_items(self):
        from runtime.review.business_brief import BriefItem, _is_must_confirm
        it = BriefItem.__new__(BriefItem)
        for f, v in dict(action_type="권장수정", risk="MEDIUM", title="이용권", undecided=["[ ]개월"], sources=[],
                         clauses=["제3조"]).items():
            setattr(it, f, v)
        self.assertTrue(_is_must_confirm(it))
        it.clauses, it.title = ["계약서 끝 [별지]"], "확약서 서식 신설"
        self.assertFalse(_is_must_confirm(it))


class RestatedDutyGateTest(unittest.TestCase):
    """원문에 이미 있는 '3일 이내 승인 여부 통지' 를 문장으로 다시 적은 수정은 '우리 의무 확대' 가 아니다(2026-12-23 숏폼)."""

    def test_restated_notice_period_is_not_new_duty(self):
        from runtime.review.direction_gate import _added_part, check_added_text
        tg = "“가나”가 최종 저작물을 수령한 이후 영업일 기준 3일 이내에 “다라”에게 승인 여부를 통지하지 않는 경우 승인된 것으로 간주한다."
        rp = ("“다라”는 “가나”의 서면 승인을 받은 후에만 업로드하여야 한다. “가나”는 최종 저작물을 수령한 후 영업일 기준 3일 이내에 "
              "승인 여부를 통지하며, 통지가 없는 경우 “다라”는 재확인을 요청할 수 있고 “가나”가 2일 이내에도 통지하지 않으면 승인된 것으로 본다.")
        self.assertEqual(check_added_text(_added_part(tg, rp), contract_text=tg, ours=["가나"], theirs=["다라"], original=tg), [])

    def test_new_duty_with_new_deadline_still_flagged(self):
        from runtime.review.direction_gate import _restates_duty
        self.assertFalse(_restates_duty("“가나”는 10일 이내에 정산서를 제출하고", "“다라”는 3일 이내에 통지한다."))
        self.assertTrue(_restates_duty("“가나”는 3일 이내에 승인 여부를 통지하며", "3일 이내에 승인 여부를 통지하지 않는 경우"))


class PayQuestionDedupTest(unittest.TestCase):
    def test_one_payment_question(self):
        from runtime.review.checklists.answer_conflict import PAY_QUESTION, guard_consideration
        out = {"issues": [], "confirm_questions": [
            "대가가 600만원 현금(부가세 별도)인지, 제품으로만 갚는 것인지 확정해 주세요.",
            "크리에이터는 전속입니까?",
            "계약 대가는 현금 600만원과 제품 제공 중 무엇입니까?"]}
        res = guard_consideration(out, ShortFormPostingTest.TEXT, ShortFormPostingTest.ANSWERS)
        self.assertEqual(res["confirm_questions"], [PAY_QUESTION, "크리에이터는 전속입니까?"])
