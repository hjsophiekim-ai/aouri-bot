"""사람 검토자가 짚고 엔진이 놓친 공백을 코드로 보강하는 점검(2026-12-10) — 금액 표기, 우리 해지권, 단락 공유 수정 표시, 항 번호."""
import unittest

LEASE = """임대차계약서
제3조[임대보증금]
(1)임차인은 아래와 같이 임대보증금을 예탁하기로 한다.
계약금 일금삼천이백만원정(\\32,000,000)
잔  금 일금이억팔천팔백원정(\\288,000,000)
합  계 일금삼억이천만원정(\\320,000,000)
제10조[전대 등]
(1)임차인은 임대인의 서면 동의 없이 전대할 수 없다.
(2)임차인은 재실명의를 표시할 수 없다.
제22조[임대인의 계약해지권]
(1)임차인이 다음 각 호에 해당하는 행위를 하였을 때에는 임대인은 최고 없이 본 계약을 해지할 수 있다.
(2)제1항에 따라 해지되는 경우 임차인은 특약에서 정한 위약벌을 지급한다.
제23조[원상복구]
(1)임차인은 원상복구한다.
"""


class AmountWordsTest(unittest.TestCase):
    def test_korean_numerals(self):
        from runtime.review.checklists.amount_words import int_to_ko, ko_to_int

        self.assertEqual(ko_to_int("삼억이천만"), 320_000_000)
        self.assertEqual(ko_to_int("이억팔천팔백"), 200_008_800)
        self.assertEqual(ko_to_int("3억2천만"), 320_000_000)
        self.assertEqual(ko_to_int("오백만"), 5_000_000)
        self.assertEqual(int_to_ko(288_000_000), "이억팔천팔백만")

    def test_mismatch_found_and_fixed_by_digits(self):
        from runtime.review.checklists.amount_words import ensure_amount_consistency

        out = ensure_amount_consistency({"issues": []}, LEASE)
        self.assertEqual(len(out["issues"]), 1)
        it = out["issues"][0]
        self.assertEqual(it["rewrite"]["target_text"], "일금이억팔천팔백원정")
        self.assertEqual(it["rewrite"]["replacement_text"], "일금이억팔천팔백만원정")
        self.assertEqual(it["clause_path"], "제3조")
        self.assertEqual(it["risk"], "HIGH")
        self.assertIn("합계", it["action"])   # 계약금 + 잔금 = 합계로 숫자가 확인됨

    def test_matching_amounts_and_digits_first_form(self):
        from runtime.review.checklists.amount_words import find_mismatches

        self.assertEqual(find_mismatches("대금은 금오백만원(₩5,000,000)으로 한다. 5,000,000원(금오백만원)"), [])
        self.assertEqual(len(find_mismatches("대금은 5,000,000원(금오십만원)으로 한다.")), 1)

    def test_engine_issue_on_same_amount_is_not_duplicated(self):
        from runtime.review.checklists.amount_words import ensure_amount_consistency

        mine = {"issues": [{"quote": "일금이억팔천팔백원정", "rewrite": {"target_text": "일금이억팔천팔백원정"}}]}
        self.assertEqual(len(ensure_amount_consistency(mine, LEASE)["issues"]), 1)


class OurTerminationTest(unittest.TestCase):
    def test_counterparty_only_termination_adds_ours(self):
        from runtime.review.checklists.one_sided_termination import ensure_our_termination

        out = ensure_our_termination({"our_party": {"label": "임차인"}, "counterparty_label": "임대인", "issues": []}, LEASE)
        it = out["issues"][-1]
        self.assertTrue(it["missing_clause"])
        self.assertEqual(it["rewrite"]["location"], "제22조 뒤에 제22조의2 신설")
        self.assertTrue(it["rewrite"]["replacement_text"].startswith("임차인은 "))
        self.assertIn("임차인으로부터", it["rewrite"]["replacement_text"])
        self.assertIn("위약", it["problem"])

    def test_no_issue_when_we_are_the_terminating_party_or_mutual(self):
        from runtime.review.checklists.one_sided_termination import termination_issue

        self.assertIsNone(termination_issue({"our_party": {"label": "임대인"}, "counterparty_label": "임차인"}, LEASE))
        mutual = LEASE + "제24조[해지]\n각 당사자는 상대방이 의무를 위반하면 본 계약을 해지할 수 있다.\n"
        self.assertIsNone(termination_issue({"our_party": {"label": "임차인"}, "counterparty_label": "임대인"}, mutual))

    def test_engine_already_added_ours(self):
        from runtime.review.checklists.one_sided_termination import termination_issue

        out = {"our_party": {"label": "임차인"}, "counterparty_label": "임대인",
               "issues": [{"title": "임차인의 계약해지권 신설", "rewrite": {"replacement_text": "임차인은 … 해지할 수 있다."}}]}
        self.assertIsNone(termination_issue(out, LEASE))


class NewParagraphNumberingTest(unittest.TestCase):
    def test_marker_follows_contract_style_and_no_double_number(self):
        from runtime.review.revision_set_check import _RX_LEAD_MARK, _marker

        self.assertEqual(_marker(LEASE, "10", 3), "(3)")
        self.assertEqual(_marker("제5조[대금]\n① 갑은\n② 을은\n", "5", 3), "③ ")
        self.assertEqual(_RX_LEAD_MARK.sub("", "③ (3)임대인은"), "임대인은")
        self.assertEqual(_RX_LEAD_MARK.sub("", "2027년 임대인"), "2027년 임대인")


class SharedParagraphExcerptTest(unittest.TestCase):
    def test_each_card_shows_only_its_own_change(self):
        from runtime.review.business_brief import _own_changes

        para = [["=", "(3)종료일로부터 "], ["-", "14일"], ["+", "30일"], ["=", " 이내에 반출한다. (5)임대료 및 "],
                ["-", "관리비의 2배에"], ["+", "관리비에"], ["=", " 해당하는 금액을 배상한다."]]
        a = _own_changes(para, "(3)종료일로부터 14일 이내에 반출한다.", "(3)종료일로부터 30일 이내에 반출한다.")
        b = _own_changes(para, "(5)임대료 및 관리비의 2배에 해당하는 금액", "(5)임대료 및 관리비에 해당하는 금액")
        self.assertIn(["-", "14일"], a)
        self.assertNotIn(["+", "관리비에"], a)
        self.assertIn(["+", "관리비에"], b)
        self.assertNotIn(["-", "14일"], b)


if __name__ == "__main__":
    unittest.main()


class PdfSpacingVerificationTest(unittest.TestCase):
    def test_split_words_do_not_make_original_sentence_new(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["임차인"], theirs=["임대인"])
        o = {"제17조": "임차인은 임대인의 승낙을 얻어야 한다. 단, 임대인이 지휘 및 감독을 행할 수 있다. 1.설비의 신설, 증 설 행위"}
        r = {"제17조": o["제17조"] + ". 임대인은 승낙을 합리적 이유 없이 거절하거나 지연하지 아니한다."}
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("THEIR_RIGHT_NEW", [c["code"] for c in cands])

    def test_reworded_existing_cost_is_not_new_burden(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["임차인"], theirs=["임대인"])
        o = {"제6조": "임대인은 근저당권을 설정할 수 있도록 서류를 교부키로 하며, 근저당권 설정 및 해지에 따른 비용은 임차인이 부담키로 한다"}
        r = {"제6조": "임차인은 근저당권을 1순위로 설정할 수 있고 임대인은 이에 협조한다. 설정 및 해지에 따른 등기 비용은 임차인이 부담한다."}
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in cands])


class FalseHoldTest(unittest.TestCase):
    def test_mortgage_release_and_counterparty_deduction_are_not_our_protection(self):
        from runtime.review.revision_set_check import _protective_loss

        t1 = "임대인은 근저당권을 설정할 수 있도록 서류를 교부키로 하며, 근저당권 설정 및 해지에 따른 비용은 임차인이 부담키로 한다"
        r1 = "임대인은 전세권 또는 근저당권을 설정하고 서류를 교부한다. 설정 비용은 임차인이 부담한다."
        self.assertNotIn("해지", _protective_loss(t1, r1, ["임차인"], ["임대인"]))
        t2 = "단, 임대인은 임대료와 비용 일체(본 계약에 따른 손해배상금 및 지연이자 등)를 임대보증금에서 공제하고 반환할 수 있다."
        r2 = "단, 임대인은 금액이 확정된 연체 임대료를 임대보증금에서 공제하고 반환할 수 있다."
        self.assertEqual(_protective_loss(t2, r2, ["임차인"], ["임대인"]), [])
        # 우리 문장의 보호는 그대로 잡는다
        self.assertIn("해지", _protective_loss("임차인은 언제든지 해지할 수 있다.", "임차인은 계약을 유지한다.", ["임차인"], ["임대인"]))


class KoreanLiabilityParseTest(unittest.TestCase):
    def test_prepositioned_exception_is_not_blanket_exemption(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import _table

        p = Parties(ours=["임차인"], theirs=["임대인"])
        s = "임대인은 임대인의 고의, 과실에 의하지 않는 한 임차인의 재산손실에 대하여 추가 배상 책임을 지지 아니한다."
        self.assertNotEqual(_table({"x": s}, p, "theirs")[0]["x"]["their_negligence"], "책임 없음")

    def test_person_list_between_party_and_fault(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import _table

        p = Parties(ours=["임차인"], theirs=["임대인"])
        s = "임차인 또는 임차인의 사용인, 고객 및 방문자의 고의, 과실로 인하여 임대인에게 손해를 입힌 경우 임차인은 그 손해를 배상하여야 한다."
        self.assertEqual(_table({"x": s}, p, "ours")[0]["x"]["our_negligence"], "책임 있음")


class TerminationCoverageTest(unittest.TestCase):
    def test_rescission_on_one_event_does_not_count_as_termination_right(self):
        from runtime.review.checklists.one_sided_termination import termination_issue

        out = {"our_party": {"label": "임차인"}, "counterparty_label": "임대인",
               "issues": [{"title": "보증금 담보권 보강", "action": "",
                           "rewrite": {"replacement_text": "잔금일까지 권리변동이 생기면 임차인은 본 계약을 해제할 수 있다."}}]}
        self.assertIsNotNone(termination_issue(out, LEASE))


class NarrowingNotFlaggedTest(unittest.TestCase):
    def test_short_reworded_cost_sentence(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["임차인"], theirs=["임대인"])
        o = {"제6조": "임대인은 근저당권을 설정할 수 있도록 서류를 교부키로 하며, 근저당권 설정 및 해지에 따른 비용은 임차인이 부담키로 한다"}
        r = {"제6조": "임차인은 전세권 또는 근저당권을 1순위로 설정할 수 있고, 임대인은 서류를 교부하는 등 이에 협조한다. 설정 및 말소 비용은 임차인이 부담한다."}
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in effect_rows(o, r, p)[1]])

    def test_unconditional_penalty_limited_to_gross_breach(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["임차인"], theirs=["임대인"])
        o = {"제22조": "(2) 임대인이 해지하는 경우 임차인은 임대인이 입은 손해를 배상하여야 하고, 이와는 별도로 위약벌을 지급하여야 한다."}
        r = {"제22조": "(2) 임대인이 해지하는 경우 임차인은 임대인이 입은 실제 손해를 배상하여야 하며, 위약벌은 임차인의 고의 또는 중대한 의무 위반으로 인한 해지의 경우에 한하여 지급한다."}
        self.assertNotIn("OUR_LIABILITY_UP", [c["code"] for c in effect_rows(o, r, p)[1]])


class LoungeContractRegressionTest(unittest.TestCase):
    def test_numbered_paragraph_without_dot_is_new_sentence(self):
        from runtime.review.deal_scenarios import sentences

        t = "2 손해 발생 시 을은 손해배상의 책임을 진다. 3 갑의 귀책사유로 해지되면 비용을 갑은 을에게 지급한다."
        self.assertEqual(len(sentences(t)), 2)

    def test_date_range_is_not_paragraph_reference(self):
        import re as _re
        from runtime.review import final_docx_check as F

        src = open(F.__file__, encoding="utf-8").read()
        self.assertIn("len(m.group(1)) == 4", src)

    def test_unlocated_problem_is_bound_to_quoting_item(self):
        from runtime.review.business_brief import AppendixEdit, BriefItem, BusinessBrief, _items_by_quote

        a = BriefItem.__new__(BriefItem); a.edits = [AppendixEdit("1", "쟁점 1", "제4조", "문장 교체", "x", "운영비 : 사업 기간 12개월(2027.1-2027.12) 중 상반기")]
        b = BriefItem.__new__(BriefItem); b.edits = [AppendixEdit("2", "쟁점 2", "제6조", "문장 교체", "y", "안전사고 발생 시 즉시 보고한다")]
        br = BusinessBrief.__new__(BusinessBrief); br.cards = [a, b]; br.appendix = []
        hit = _items_by_quote(br, "없는 항 참조 '2027.12': 운영비 : 사업 기간 12개월(2027.1-2027.12) 중 상반기(2027.1.1")
        self.assertEqual(hit, [a])


class AttachmentCheckTest(unittest.TestCase):
    def test_missing_attachment_and_pending_phrase(self):
        from runtime.review.checklists.attachments import attachment_issues

        t = ("제4조(대금) 비용의 상세항목은 '별첨 2' 기재와 같다. 업무 범위는 '별첨 1' 기재와 같다.\n"
             "[별첨1] 업무 내용\n3. 라운지 서비스 운영 (추후 변경 예정)\n")
        iss = attachment_issues({"issues": []}, t)
        self.assertEqual([i["id"] for i in iss], ["ATT-01", "ATT-02"])
        self.assertIn("별첨 2", iss[0]["title"])
        self.assertNotIn("별첨 1", iss[0]["title"])
        self.assertEqual(iss[0]["action_type"], "체결 전 확인")

    def test_present_attachments_and_settlement_word_are_clean(self):
        from runtime.review.checklists.attachments import attachment_issues

        t = "단가는 부속서 1 「단가표」에 따른다. 미정산 금액은 익월 정산한다.\n부속서 1 단가표: 별도 첨부\n"
        self.assertEqual(attachment_issues({"issues": []}, t), [])
