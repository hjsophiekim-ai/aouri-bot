"""계약 유형별 시뮬(2026-12-04)에서 드러난 전달 보류 오탐 — 회귀 방지."""
from __future__ import annotations

import unittest

from runtime.review.deal_scenarios import Parties, parse_liability
from runtime.review.final_docx_check import _RX_CIRCLED, _renumber_new_article, _structure
from runtime.review.revision_set_check import _against_us
from runtime.review.verification_gate import _hit, _rx_right, _same_consideration, effect_rows, find_ground


class ClauseSplitTest(unittest.TestCase):
    def test_condition_clause_subject_is_not_right_holder(self):
        p = Parties(ours=["임차인"], theirs=["임대인"])
        s = "임차인이 차임을 1회라도 연체한 경우 임대인은 즉시 이 계약을 해지할 수 있다."
        self.assertFalse(_hit(_rx_right(p, "ours"), s))
        self.assertTrue(_hit(_rx_right(p, "theirs"), s))


class EffectRowsTest(unittest.TestCase):
    P = Parties(ours=["임차인"], theirs=["임대인"])

    def test_narrowed_counterparty_termination_is_not_new_right(self):
        o = {"제6조": "② 임차인이 차임을 1회라도 연체한 경우 임대인은 즉시 이 계약을 해지할 수 있다."}
        r = {"제6조": "② 임차인의 차임 연체액이 3기의 차임액에 달하는 경우, 임대인은 [ ]일 이상의 기간을 정하여 최고한 후에도 "
                     "지급하지 아니하는 때에 한하여 이 계약을 해지할 수 있다."}
        _rows, cands = effect_rows(o, r, self.P)
        self.assertNotIn("THEIR_RIGHT_NEW", [c["code"] for c in cands])
        self.assertNotIn("OUR_RIGHT_REMOVED", [c["code"] for c in cands])

    def test_instalment_rewrite_is_not_new_payment(self):
        p = Parties(ours=["광고주"], theirs=["소속사"])
        o = {"제5조": "② 광고주는 계약 체결일부터 7일 이내에 모델료 전액을 소속사에 지급한다."}
        r = {"제5조": "② 광고주는 모델료를 다음과 같이 나누어 소속사에 지급한다. 1. 계약금: [ ]% 2. 잔금: [ ]%"}
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in cands])

    def test_payment_terms_for_existing_price_elsewhere(self):
        p = Parties(ours=["갑"], theirs=["을"])
        o = {"제3조 제2항": "② 운영·유지보수 대금: 월 금 10,000,000원", "제3조 제3항": "③ 갑은 구축대금 전액을 14일 이내에 지급한다."}
        r = dict(o)
        r["제3조 제2항"] = o["제3조 제2항"] + " 갑은 청구서를 받은 날부터 [ ]일 이내에 운영·유지보수 대금을 지급한다."
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in cands])

    def test_retention_release_is_not_new_payment(self):
        p = Parties(ours=["도급인"], theirs=["수급인"])
        o = {"제3조": "② 도급인은 잔금을 준공검사 완료 후 30일 이내에 지급한다."}
        r = {"제3조": o["제3조"] + " ③ 도급인은 잔금 중 [ ]%를 하자보수 기간 종료 시까지 유보할 수 있다. "
                                   "다만 수급인이 같은 금액의 하자보수보증서를 제출하면 도급인은 유보금을 지급한다."}
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in cands])

    def test_new_payment_still_flagged(self):
        p = Parties(ours=["갑"], theirs=["을"])
        o = {"제3조": "③ 갑은 구축대금 전액을 14일 이내에 지급한다."}
        r = {"제3조": o["제3조"] + " 갑은 을에게 별도의 장려금 1억 원을 지급한다."}
        _rows, cands = effect_rows(o, r, p)
        self.assertIn("OUR_PAYMENT_UP", [c["code"] for c in cands])


class LiabilityParseTest(unittest.TestCase):
    def test_nominal_baesang_is_not_predicate(self):
        p = Parties(ours=["도급인"], theirs=["수급인"])
        s = "공사 지연으로 도급인의 운영이 중단되어 생긴 영업손실과 도급인이 고객에게 부담한 손해배상액은 수급인이 배상한다."
        rules, _caps = parse_liability("제8조", s, p)
        self.assertEqual([r.obligor for r in rules], ["theirs"])

    def test_insurance_minimum_and_cap_exclusion_are_not_caps(self):
        p = Parties(ours=["갑"], theirs=["을"])
        for s in ("을은 배상책임보험(보상한도 [ ]원 이상)에 가입한다.",
                  "을의 고의 또는 중대한 과실로 인한 손해에는 배상 한도를 적용하지 아니한다."):
            _rules, caps = parse_liability("p", s, p)
            self.assertEqual(caps, [], s)

    def test_english_excluding_and_to_the_extent(self):
        p = Parties(ours=["Company"], theirs=["Dealer"])
        s = ("Company shall indemnify Dealer against third-party claims to the extent they are finally determined to have been "
             "caused by a defect in the Products, excluding any claim arising from the acts or omissions of Dealer.")
        (rule,), _ = parse_liability("7.2", s, p)
        self.assertTrue(rule.limited)
        self.assertIn("negligence", rule.except_causes["theirs"])
        self.assertFalse(rule.causes["theirs"])


class AgainstUsTest(unittest.TestCase):
    def test_our_obligation_with_penalty(self):
        t = "계약기간이 종료되면 광고주는 즉시 모든 매체에서 광고물을 삭제하여야 하며, 이를 위반하면 위반 1건당 모델료의 50%를 위약금으로 지급한다."
        self.assertTrue(_against_us(t, ["광고주"], ["소속사"]))
        self.assertFalse(_against_us(t, ["소속사"], ["광고주"]))


class DocxStructureTest(unittest.TestCase):
    def test_branch_number_is_not_duplicate(self):
        self.assertIsNone(_RX_CIRCLED.match("②-2 운영·유지보수 대금은 …"))
        self.assertIsNone(_RX_CIRCLED.match("②의2 …"))
        _a, subs, _n = _structure(["제3조(대금)", "② 운영 대금", "②-2 지급 시기"])
        self.assertEqual(subs.get(("3", "②")), 1)

    def test_duplicate_new_article_is_renumbered(self):
        a = {"clause_id": "a", "display_path": "제1조", "redline_instruction": {"replacement_text": "제9조의2(해지) ① …"}}
        b = {"clause_id": "b", "display_path": "제2조", "redline_instruction": {"replacement_text": "제9조의2(갑의 해지) 갑은 …"}}
        acts = _renumber_new_article({"code": "DUP_ARTICLE", "where": "제9의2조"}, [a, b], ["제9조의2(해지)", "제9조의2(갑의 해지)"])
        self.assertEqual(len(acts), 1)
        self.assertTrue(b["redline_instruction"]["replacement_text"].startswith("제9조의3(갑의 해지)"))
        self.assertTrue(a["redline_instruction"]["replacement_text"].startswith("제9조의2"))


class ComplianceGroundTest(unittest.TestCase):
    def test_compliance_basis_grounds_protection_loss(self):
        cr = {"compliance_basis": "대리점법 제6조(구입강제 금지)"}
        g = find_ground({"code": "OUR_RIGHT_REMOVED", "paths": ["제7조"]}, [cr], request_text="", answers_text="",
                        agreements=[], revised_text="", parties=Parties(ours=["갑"], theirs=["을"]))
        self.assertEqual((g or {}).get("kind"), "법령 준수")
        self.assertIsNone(find_ground({"code": "OUR_LIABILITY_UP", "paths": ["제7조"]}, [cr], request_text="", answers_text="",
                                      agreements=[], revised_text="", parties=Parties(ours=["갑"], theirs=["을"])))

    def test_consideration_stoplist(self):
        self.assertFalse(_same_consideration("촬영 완료 후 지급한다", "작업 완료 후 지급한다"))


if __name__ == "__main__":
    unittest.main()


class V3OutputParsingTest(unittest.TestCase):
    def test_parse_rows_and_state_normalization(self):
        from runtime.prototype.review import parse_rows
        rows = parse_rows(["대리점 | 반품 기준 | 불충분 | I-3, I-4", "대리점 | 갱신 | 없음 | ", "x | 하도급 | 비비적용 | 이유"],
                          ("type", "item", "status", "issue_ids"))
        self.assertEqual(rows[0]["issue_ids"], ["I-3", "I-4"])
        self.assertEqual(rows[1]["issue_ids"], [])
        self.assertEqual(rows[2]["status"], "비적용")

    def test_schema_has_no_object_arrays_for_checklists(self):
        # 객체 배열은 엄격 출력 문법을 한도 밖으로 키운다(API 400) — 문자열 배열이어야 한다
        from runtime.prototype.review import SCHEMA
        for k in ("checklist", "criteria_check"):
            self.assertEqual(SCHEMA["properties"][k]["items"]["type"], "string")


class MoreCapAndReferenceTest(unittest.TestCase):
    def test_non_liability_limits_are_not_caps(self):
        p = Parties(ours=["Company", "임차인"], theirs=["Dealer", "임대인"])
        for s in ("The aggregate outstanding amount owed by Dealer shall not exceed the credit limit of [ ].",
                  "임대인은 차임 증액을 청구할 수 있으나, 증액 청구 당시 차임의 [ ]%를 초과하지 못한다.",
                  "임대인의 배상책임에는 상한을 두지 않는다."):
            self.assertEqual(parse_liability("p", s, p)[1], [], s)

    def test_display_path_mismatch_uses_host_clause(self):
        from runtime.review.verification_gate import build_maps
        clauses = [{"display_path": "제8조 제1항", "text": "① 을의 배상책임은 대금의 10%를 한도로 한다."}]
        crs = [{"clause_id": "a", "display_path": "제8조 ①", "risk_tier": "HIGH", "has_rewrite_change": True,
                "original_text": "을의 배상책임은 대금의 10%를 한도로 한다.",
                "redline_instruction": {"edit_type": "replace", "target_text": "을의 배상책임은 대금의 10%를 한도로 한다.",
                                        "replacement_text": "을의 배상책임은 대금의 [ ]%를 한도로 한다."}}]
        orig, rev, owners = build_maps(clauses, crs)
        self.assertIn("[ ]%", rev.get("제8조 제1항", ""))
        self.assertNotIn("제8조 ①", rev)

    def test_topic_switch_in_later_clause(self):
        p = Parties(ours=["매수인"], theirs=["매도인"])
        s = ("매도인은 사유 발생 즉시 매수인에게 통지하고 피해 최소화 조치를 취해야 하며, 사유가 [ ]일 이상 지속되면 매수인은 "
             "이 계약을 해지하고 선급금의 반환을 청구할 수 있다.")
        self.assertFalse(_hit(_rx_right(p, "theirs"), s))
        self.assertTrue(_hit(_rx_right(p, "ours"), s))
        self.assertTrue(_hit(_rx_right(Parties(ours=["갑"], theirs=["을"]), "ours"), "갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다."))

    def test_redline_does_not_double_paragraph_marker(self):
        from runtime.review.docx_redline import _dedupe_lead_marker
        self.assertEqual(_dedupe_lead_marker("③ 갑은 전액을 지급한다.", "갑은 전액을 지급한다.", "③ 갑은 나누어 지급한다."),
                         "갑은 나누어 지급한다.")
        self.assertEqual(_dedupe_lead_marker("갑은 전액을 지급한다.", "갑은 전액을 지급한다.", "③ 갑은 나누어 지급한다."),
                         "③ 갑은 나누어 지급한다.")


class SetLevelProtectionTest(unittest.TestCase):
    def test_narrowing_counterparty_termination_is_not_loss(self):
        from runtime.review.revision_set_check import _check_applied_set
        body = "임대인은 재건축 시 3개월 전 통지로 이 계약을 해지할 수 있다."
        cr = {"clause_id": "a", "display_path": "제6조"}
        ri = {"target_text": body, "replacement_text": "임대인은 법정 요건을 갖춘 경우에 한하여 갱신을 거절하거나 해지하는 것으로 한다."}
        report = {"held": []}
        _check_applied_set([(cr, ri)], body, report, ["임차인"], ["임대인"])
        self.assertFalse(ri.get("held"))
        ri2 = {"target_text": "임차인은 임대인이 위반하면 이 계약을 해지할 수 있다.", "replacement_text": "임차인은 협의한다."}
        _check_applied_set([({"clause_id": "b"}, ri2)], ri2["target_text"], report, ["임차인"], ["임대인"])
        self.assertTrue(ri2.get("held"))
