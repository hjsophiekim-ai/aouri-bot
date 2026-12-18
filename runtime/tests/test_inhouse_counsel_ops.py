"""사내변호사형 검토 보강(2026-12-17) — 거래 운영 장치·우선순위·이미 받은 답 반영과 출력 버그 4건. 가상 당사자(Gana/Dara, 가나/다라)."""
import unittest

from runtime.review.checklists.answered_facts import confirmed_entities, ensure_answered_facts
from runtime.review.checklists.attachments import missing_attachments
from runtime.review.checklists.deal_operations import (
    MAX_CONFIRM_QUESTIONS, MAX_MINOR_ITEMS, group_for_brief, ops_issue_ids, MAX_NEGOTIATION_ITEMS, operations_gaps, ops_followup_focus, prioritize, we_pay,
)
from runtime.review.final_docx_check import check_docx
from runtime.review.pdf_redline import _canon_chars

EN = ("Project Agreement\nAGENCY CLIENT\nDara ApS Gana Group\nLegal entity to be confirmed\n"
      "PROJECT DELIVERY\nIndicatively by the end of April 2027.\n"
      "INVOICING SCHEDULE January 8, 2027: 50%\nMarch 21, 2027: 25%\nApril 30, 2027: 25%\n\n"
      "1.1. These terms apply to all services rendered by Dara ApS or Dara\nSweden AB (\"Dara\") to a client.\n"
      "4.1. If no time schedule has been agreed, the Assignment must be performed at a reasonable speed.\n"
      "5.3. As a result of Dara not undertaking any obligations as to results, see clause 4.3, the Client cannot make any\n"
      "claims based on defects in the outcome of the Assignment.\n"
      "7.2. All expenses, including travel expenses, are to be invoiced separately at the end of the month.\n"
      "8.2. The terms of payment on invoices are net 10 days.\n"
      "11.1. The Client may terminate the Contract. Any amounts already invoiced or paid will not be refunded.\n"
      "12.1. Any disputes are subject to Danish Law.\n")

OUT = {"our_party": {"label": "Client(가나)", "role": "용역을 발주하고 대금을 내는 고객", "basis_quote": ""},
       "counterparty_label": "Dara",
       "money_flows": [{"payer": "Client", "payee": "Dara", "amount": "EUR 100,000", "when": "", "for_what": "",
                        "pass_through": False}],
       "issues": [], "answers": [], "confirm_questions": []}


class OutputBugTest(unittest.TestCase):
    def test_schedule_heading_is_not_an_attachment(self):
        self.assertEqual(missing_attachments("INVOICING SCHEDULE\nJanuary 8, 2027: 50%\nIf no time schedule has been agreed"), [])
        self.assertEqual(missing_attachments("as set out in Schedule A hereto."), ["Schedule A"])
        self.assertEqual(missing_attachments("대금은 별첨 2 기재와 같다."), ["별첨 2"])

    def test_pdf_matching_ignores_invisible_chars_and_expands_ligatures(self):
        self.assertEqual("".join(c for c, _ in _canon_chars("5.3.​The")), "5.3.The")
        self.assertEqual("".join(c for c, _ in _canon_chars("proﬁts ﬀect")), "profitsffect")

    def test_cross_paragraph_proposal_counts_as_reflected(self):
        accepted = ["5.3. Dara does not guarantee a commercial result but the Client may make claims.",
                    "5.4. If the Client wishes to raise a claim, it must give notice within thirty days."]
        live = [{"clause_id": "X1", "display_path": "5.3–5.4", "redline_instruction": {
            "replacement_text": "Dara does not guarantee a commercial result but the Client may make claims. "
                                "5.4. If the Client wishes to raise a claim, it must give notice within thirty days."}}]
        probs = check_docx(accepted, accepted, labels=[], live=live)
        self.assertFalse([p for p in probs if p["code"] == "NOT_IN_DOCX"])


class AnsweredFactsTest(unittest.TestCase):
    def test_entity_extraction(self):
        self.assertEqual(confirmed_entities({"q": "국내 법인인 (주)가나 입니다. 상대방은 Dara ApS 입니다."}),
                         {"ko": ["가나"], "foreign": ["Dara ApS"]})
        self.assertEqual(confirmed_entities({"q": "계약 법인은 가나(주)이고"})["ko"], ["가나"])

    def test_korean_contract_pending_entity_is_fixed_not_reasked(self):
        text = "갑: 가나그룹 (계약 법인 미정)\n을: 다라 주식회사\n제1조 (목적) 본 계약은 용역에 관한 것이다."
        out = {"issues": [], "confirm_questions": ["갑 측 계약 법인명을 서명 전에 확정할 수 있습니까?",
                                                   "론칭 예정일을 정해 주세요."]}
        res = ensure_answered_facts(out, text, {"q": "(주)가나 입니다"})
        ent = [i for i in res["issues"] if i["id"] == "ENT-01"]
        self.assertTrue(ent)
        self.assertEqual(ent[0]["rewrite"]["replacement_text"], "법인: 주식회사 가나")
        self.assertEqual(res["confirm_questions"], ["론칭 예정일을 정해 주세요."])

    def test_english_name_is_not_invented(self):
        res = ensure_answered_facts({"issues": []}, EN, {"q": "(주)가나 입니다. 상대방은 Dara ApS"})
        self.assertFalse([i for i in res["issues"] if i["id"] == "ENT-01"])   # 영문 법인명 정보 없음 → 지어내지 않음
        two = [i for i in res["issues"] if i["id"] == "ENT-02"]
        self.assertTrue(two)
        self.assertEqual(two[0]["rewrite"]["target_text"], "Dara ApS or Dara Sweden AB")
        self.assertEqual(two[0]["rewrite"]["replacement_text"], "Dara ApS")

    def test_remaining_details_are_still_asked(self):
        out = {"issues": [], "confirm_questions": ["상대방 법인명과 등록번호·주소를 확인해 주세요."]}
        res = ensure_answered_facts(out, EN, {"q": "상대방은 Dara ApS"})
        self.assertEqual(len(res["confirm_questions"]), 1)
        self.assertIn("등록번호", res["confirm_questions"][0])


class DealOperationsTest(unittest.TestCase):
    def test_we_pay_from_money_flows(self):
        self.assertTrue(we_pay(OUT, EN))
        self.assertFalse(we_pay({**OUT, "money_flows": [{"payer": "Dara", "payee": "Client(가나)", "pass_through": False}],
                                 "our_party": {"label": "Client(가나)", "role": ""}}, EN))

    def test_missing_mechanisms_are_found(self):
        keys = [g["key"] for g in operations_gaps(OUT, EN)]
        self.assertEqual(keys, ["ACCEPT-PAY", "FIRM-DUE", "DELAY-LD", "DEFECT-REMEDY", "COST-CAP", "PAY-TERM",
                                "TERM-SETTLE", "DISPUTE"])

    def test_mechanism_counts_only_when_rewrite_targets_the_sentence(self):
        unrelated = {**OUT, "issues": [{"title": "지급기한 30일", "rewrite": {
            "target_text": "11.1. The Client may terminate the Contract.", "replacement_text": "within 30 days"}}]}
        self.assertIn("PAY-TERM", [g["key"] for g in operations_gaps(unrelated, EN)])
        fixed = {**OUT, "issues": [{"title": "", "rewrite": {
            "target_text": "8.2. The terms of payment on invoices are net 10 days.",
            "replacement_text": "8.2. The Client shall pay within 30 days after receiving a correct invoice."}}]}
        self.assertNotIn("PAY-TERM", [g["key"] for g in operations_gaps(fixed, EN)])

    def test_provider_side_has_no_customer_gaps(self):
        prov = {**OUT, "our_party": {"label": "Dara", "role": "용역을 제공하는 공급자(Agency)"}}
        self.assertEqual(operations_gaps(prov, EN), [])

    def test_followup_focus_lists_items(self):
        f = ops_followup_focus("요청", operations_gaps(OUT, EN))
        self.assertIn("원칙 26", f)
        self.assertIn("[DELAY-LD]", f)

    def test_prioritize_keeps_requested_and_practical_items(self):
        issues = [{"id": f"I{n}", "risk": "MEDIUM", "action_type": "권장수정", "title": f"대금 지급 조건 {n}"} for n in range(10)]
        issues += [{"id": "M1", "risk": "MEDIUM", "action_type": "권장수정", "title": "정의 조항 문구 정리"},
                   {"id": "M2", "risk": "MEDIUM", "action_type": "권장수정", "title": "통지 방법 정리"},
                   {"id": "M3", "risk": "MEDIUM", "action_type": "권장수정", "title": "제목 표기 통일"},
                   {"id": "H1", "risk": "HIGH", "action_type": "필수수정", "title": "책임 한도"}]
        out = {"issues": issues, "answers": [{"issue_ids": ["M1"]}], "confirm_questions": [f"q{n}" for n in range(8)]}
        res = prioritize(out)
        risk = {i["id"]: i["risk"] for i in res["issues"]}
        self.assertEqual(risk["M1"], "MEDIUM")     # 사업부 요청과 연결된 쟁점은 항상 남는다
        self.assertEqual(risk["H1"], "HIGH")
        self.assertEqual(risk["M2"], "LOW")
        self.assertEqual(risk["M3"], "LOW")
        self.assertEqual(sum(1 for r in risk.values() if r != "LOW"), MAX_NEGOTIATION_ITEMS)
        self.assertEqual(len(res["confirm_questions"]), MAX_CONFIRM_QUESTIONS)

    def test_split_rewrites_of_requested_issue_and_ops_items_are_kept(self):
        issues = [{"id": f"I{n}", "risk": "HIGH", "action_type": "필수수정", "title": f"책임 한도 {n}"} for n in range(12)]
        issues += [{"id": "R-06a", "risk": "HIGH", "action_type": "필수수정", "title": "문구"},
                   {"id": "R-06b", "risk": "MEDIUM", "action_type": "권장수정", "title": "문구"},
                   {"id": "OP3", "risk": "MEDIUM", "action_type": "권장수정", "title": "지체상금"}]
        res = prioritize({"issues": issues, "answers": [{"issue_ids": ["R-06"]}]})
        risk = {i["id"]: i["risk"] for i in res["issues"]}
        self.assertEqual((risk["R-06a"], risk["R-06b"], risk["OP3"]), ("HIGH", "MEDIUM", "MEDIUM"))
        self.assertEqual(len(res["issues"]), len(issues))   # 내린 것은 지우지 않는다

    def test_prioritize_sends_only_a_few_minor_items(self):
        issues = [{"id": f"L{n}", "risk": "LOW", "action_type": "권장수정", "title": f"표기 정리 {n}"} for n in range(9)]
        issues.append({"id": "L9", "risk": "LOW", "action_type": "권장수정", "title": "문구"})
        res = prioritize({"issues": issues, "answers": [{"issue_ids": ["L9"]}]})
        ids = [i["id"] for i in res["issues"]]
        self.assertIn("L9", ids)
        self.assertEqual(len(ids), MAX_MINOR_ITEMS + 1)
        self.assertEqual(len(res["triage"]["dropped_minor"]), 9 - MAX_MINOR_ITEMS)

class GroupForBriefTest(unittest.TestCase):
    def test_split_rewrites_become_one_brief_item(self):
        crs = [{"clause_id": "I-08a", "risk_tier": "HIGH", "issue_title": "중간 산출물까지 양도"},
               {"clause_id": "I-08b", "risk_tier": "MEDIUM", "issue_title": "기존 자료 이용"},
               {"clause_id": "I-08c", "risk_tier": "HIGH", "issue_title": "계열사 사용 허용"},
               {"clause_id": "I-09", "risk_tier": "HIGH", "issue_title": "홍보 승인"},
               {"clause_id": "I-04a", "risk_tier": "LOW", "issue_title": "지급기한"},
               {"clause_id": "I-04b", "risk_tier": "LOW", "issue_title": "독촉 수수료"}]
        group_for_brief(crs)
        by = {c["clause_id"]: c for c in crs}
        self.assertEqual(by["I-08a"]["translation_ids"], ["I-08c", "I-08b"])
        self.assertEqual(by["I-08b"]["brief_merge_into"], "I-08a")
        self.assertIn("계열사 사용 허용", by["I-08a"]["issue_title"])
        self.assertNotIn("brief_merge_into", by["I-09"])
        self.assertNotIn("brief_merge_into", by["I-04b"])   # 기타 정리는 묶지 않는다


class OpsIdsTest(unittest.TestCase):
    def test_ops_ids_group_by_gap(self):
        gaps = [{"key": "FIRM-DUE"}, {"key": "DELAY-LD"}, {"key": "DISPUTE"}]
        got = ops_issue_ids([{"id": "DISPUTE"}, {"id": "FIRM-DUE"}, {"id": "dispute-b"}, {"id": "I-03a"}], gaps)
        self.assertEqual([i["id"] for i in got], ["OP1", "OP3a", "OP3b", "OP4"])


class SavingsTest(unittest.TestCase):
    CONTRACT = ("PROJECT DELIVERY\nIndicatively by the end of April 2027. The final delivery date depends on research.\n"
                "8.1 The Client shall pay the Agency the fees within 30 days of invoice.\n")

    def test_engine_delivery_fix_counts_and_is_kept(self):
        # 엔진이 이미 확정 납기·지체 감액을 넣었으면 보완 호출을 하지 않고, 그 쟁점은 우선순위 정리에서 남긴다
        out = {"our_party": {"role": "client"}, "money_flows": [{"payer": "우리", "payee": "상대방"}],
               "issues": [{"id": "I-11", "risk": "MEDIUM", "title": "납기",
                           "rewrite": {"target_text": "Indicatively by the end of April 2027. The final delivery date depends on research.",
                                       "replacement_text": "Delivery by 30 April 2027; any change requires the Parties' written "
                                                           "agreement. If delayed, Invoice 3 is reduced by [ ]% per week of delay."}}]}
        keys = [g["key"] for g in operations_gaps(out, self.CONTRACT)]
        self.assertNotIn("FIRM-DUE", keys)
        self.assertNotIn("DELAY-LD", keys)
        self.assertIn("I-11", out["ops_handled"])

    def test_contract_text_is_cacheable_prefix(self):
        from runtime.prototype import review as P
        a = P.user_text_parts(contract_text="본문", entity="가나", review_focus="1차", answers={"q": "a"})
        b = P.user_text_parts(contract_text="본문", entity="가나", review_focus="[시니어 재검토] …", answers={"q": "a"})
        self.assertEqual(a[0], b[0])
        self.assertIn("본문", a[0])
        self.assertNotIn("1차", a[0])


class MergeOpsIntoEngineTest(unittest.TestCase):
    def test_ops_duplicates_fold_under_engine_issue_without_losing_edits(self):
        crs = [{"clause_id": "I-09", "risk_tier": "HIGH", "display_path": "제1페이지 Invoicing Schedule, 제8조",
                "issue_title": "검수 연동 없는 대금 청구, 10일 지급기한"},
               {"clause_id": "I-10", "risk_tier": "LOW", "display_path": "제12.1항, 제12.2항", "issue_title": "코펜하겐 법원 관할"},
               {"clause_id": "I-01", "risk_tier": "HIGH", "display_path": "제5.3항", "issue_title": "하자 청구 배제"},
               {"clause_id": "I-01b", "risk_tier": "MEDIUM", "display_path": "제5.4항", "issue_title": "5일 통지 실권"},
               {"clause_id": "OP1a", "risk_tier": "HIGH", "display_path": "INVOICING SCHEDULE 1회차", "issue_title": "착수금 청구를 착수 후로"},
               {"clause_id": "OP1b", "risk_tier": "MEDIUM", "display_path": "제8조 8.1", "issue_title": "청구서에 승인 증빙"},
               {"clause_id": "OP2", "risk_tier": "HIGH", "display_path": "제5조 5.2", "issue_title": "최종 납품일 확정"},
               {"clause_id": "OP5a", "risk_tier": "MEDIUM", "display_path": "제12조 12.1", "issue_title": "준거법 변경"},
               {"clause_id": "OP5b", "risk_tier": "MEDIUM", "display_path": "제12조 12.2", "issue_title": "관할을 중재로"}]
        group_for_brief(crs)
        by = {c["clause_id"]: c for c in crs}
        self.assertEqual(by["OP1a"]["brief_merge_into"], "I-09")
        self.assertEqual(by["OP1b"]["brief_merge_into"], "I-09")
        self.assertEqual(set(by["I-09"]["translation_ids"]), {"OP1a", "OP1b"})   # 수정 문구는 모두 대표 아래 실린다
        self.assertEqual(by["I-10"]["brief_merge_into"], "OP5a")                 # 낮은 위험의 엔진 항목은 보완 항목 아래로
        self.assertEqual(by["I-01b"]["brief_merge_into"], "I-01")
        self.assertNotIn("brief_merge_into", by["OP2"])                          # 하자(제5조)와 납기는 다른 주제


if __name__ == "__main__":
    unittest.main()
