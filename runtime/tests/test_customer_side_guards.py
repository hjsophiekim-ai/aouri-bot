"""우리가 서비스를 받는 쪽(고객)일 때의 일반 안전장치 — 가상 당사자(가나/다라)."""
import unittest

from runtime.prototype.review import to_review
from runtime.review.checklists.provider_exposure import we_are_customer
from runtime.review.direction_gate import narrows_their_liability
from runtime.review.revision_set_check import _RX_STATUTE_REF

TEXT = ("가나 주식회사(이하 ‘고객사’)와 다라 주식회사(이하 ‘공급사’)는 다음과 같이 계약한다.\n"
        "제4조 (대금지급) 고객사는 공급사가 청구하는 이용료를 지급조건에 따라 아래 계좌로 현금 입금한다.\n"
        "제6조 (보안관리) ③ 본 조를 위반하여 상대방에게 손해가 발생한 경우 위반당사자는 상대방에게 발생한 손해를 배상하여야 한다.\n"
        "제7조 (양도금지) 고객사와 공급사는 권리를 양도할 수 없다.")


class CustomerSideTest(unittest.TestCase):
    def test_statute_reference_is_not_contract_article(self):
        self.assertEqual(_RX_STATUTE_REF.sub(r"\1", "개인정보 보호법 제26조에 따른 위탁"), "개인정보 보호법에 따른 위탁")
        self.assertEqual(_RX_STATUTE_REF.sub(r"\1", "「민법」 제398조 제2항"), "「민법」")
        self.assertEqual(_RX_STATUTE_REF.sub(r"\1", "제5조 제5항에 따라"), "제5조 제5항에 따라")
        self.assertEqual(_RX_STATUTE_REF.sub(r"\1", "방법 제3조"), "방법 제3조")

    def test_we_are_customer(self):
        self.assertTrue(we_are_customer(TEXT, "고객사", "공급사"))
        self.assertFalse(we_are_customer(TEXT, "공급사", "고객사"))
        self.assertTrue(we_are_customer("", "갑", "을", role="서비스 이용 고객"))

    def test_narrowing_mutual_damages_detected(self):
        t = "본 조를 위반하여 상대방에게 손해가 발생한 경우 위반당사자는 상대방에게 발생한 손해를 배상하여야 한다."
        r = "본 조를 위반하여 상대방에게 손해가 발생한 경우 위반당사자는 상대방에게 발생한 통상손해를 배상하여야 한다."
        self.assertTrue(narrows_their_liability(t, r, ours=["고객사"], theirs=["공급사"]))
        ours_only = t + " 다만, 고객사의 배상 책임은 연간 이용료를 한도로 한다."
        self.assertFalse(narrows_their_liability(t, ours_only, ours=["고객사"], theirs=["공급사"]))

    def test_to_review_drops_adverse_damages_issue_for_customer(self):
        t = "본 조를 위반하여 상대방에게 손해가 발생한 경우 위반당사자는 상대방에게 발생한 손해를 배상하여야 한다."
        out = {"our_party": {"label": "가나 주식회사(고객사)", "role": "고객"}, "counterparty_label": "다라(공급사)",
               "issues": [{"id": "I-7", "clause_path": "제6조 ③", "quote": t, "missing_clause": False, "title": "배상 범위",
                           "risk": "MEDIUM", "action_type": "권장수정", "current": "", "problem": "", "action": "",
                           "rewrite": {"location": "제6조 ③", "target_text": t,
                                       "replacement_text": t.replace("발생한 손해를", "발생한 통상손해를")},
                           "outside_actions": []}]}
        pr = to_review(out, contract_text=TEXT)
        self.assertEqual([c["clause_id"] for c in pr.clause_results], [])
        self.assertTrue(any("상대방 배상" in d["why"] for d in pr.dropped))


if __name__ == "__main__":
    unittest.main()
