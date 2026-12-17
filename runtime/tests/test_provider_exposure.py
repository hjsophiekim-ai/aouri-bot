"""우리가 용역제공자인 상대방 표준 양식 — 금전 노출 안전망과 수정 문구가 걷히던 원인(2026-12-16 실측, 이름은 가명)."""
from __future__ import annotations

import unittest

from runtime.review.checklists.provider_exposure import (
    exposure_issues, paragraphs, we_are_provider, fix_cap_carveouts,
)
from runtime.review.direction_gate import expand_labels
from runtime.review.revision_set_check import _against_us

CONTRACT = """[페이지 1]
외주 용역 계약서
주식회사 가나(이하 “발주사”)과 (주)다라 (이하 “수행사”)은/는 아래와 같이 외주용역계약을 체결한다.
제6조 (용역대금의 지급)
① “발주사”는 “수행사”가 발행한 세금계산서를 수령한 날로부터 30 일 이내에 “수행사”에 대금을 지급한다. 단, “수행사”가 제 11 조에 따른
보증보험을 제공하지 않은 경우 “발주사”는 대금 지급을 보류할 수 있다.
제11조 (계약이행보증)
① “수행사”는 “발주사”의 요청에 따라 선금 상당액을 보증금액으로 하는 계약보증보험증권을 “발주사”에 제공해야 한다.
제13조 (하자담보책임)
② “수행사”는 목적물 납품 후 검사에 합격한 날로부터 1 년(이하 “하자보증기간”) 동안 하자담보책임을 부담한다.
③ 만일 목적물의 하자가 그 성질상 검사 당시 발견하기 어려운 것인 경우, 제1항에 따른 하자보증기간은 “발주사”가 해당 하자를
실제로 발견한 날부터 기산한다.
제15조 (지식재산권)
① 이 계약에 따라 “수행사”가 제작하여 “발주사”에게 납품한 목적물 및 관련 자료(이하 “목적물 등”)에 대한 일체의 지식재산권은 “발주사”에게 귀속된다.
제18조 (비밀 유지)
① “수행사”는 이 계약의 체결 전후 상대방이 제공한 일체의 정보(이하 “비밀정보”)를 상대방의 서면 동의 없이 제3자에게 누설, 공개하여서는 아니 된다.
③ “수행사”는 “발주사”의 사전 서면 동의 없이 “발주사”의 명칭, 상호, 상표, 로고를 어떠한 방식으로도 사용하여서는 안 된다.
⑥ “수행사”가 본 조를 위반한 경우 그로 인해 “발주사”가 입은 모든 직간접 손해를 배상한다.
제19조 (계약의 해제, 해지)
① “발주사” 또는 “수행사”는 상대방이 이 계약을 위반한 경우 이 계약을 해지할 수 있다.
② 본 조에 따른 계약 해제 또는 해지는 손해배상청구에 영향을 미치지 않는다.
제20조 (손해배상)
당사자 일방이 이 계약을 위반하여 상대방에게 손해가 발생한 경우 그 당사자는 상대방이 입은 모든 손해를 배상하여야 한다.
제22조 (품위 유지)
③ “수행사”가 제1항을 위반하는 경우, “발주사”는 이 계약을 해지할 수 있다. 또한 “수행사”는 손해배상과 별도로 20,000,000원의 위약벌을 “발주사”에 지급해야 한다.
④ “수행사”가 본 조를 위반하여 “발주사”에게 손해가 발생한 경우, 이 계약의 다른 규정에도 불구하고 “수행사”는 그 일체의 손해(특별손해, 간접손해, 기대이익의 상실 등 모든 종류의 손해를 의미하며, 예측할 수 있었는지 여부를 불문한다)를 배상해야 한다.
제24조 (안전 보건 확보)
⑤ “수행사”는 자신의 비용과 책임으로 영업배상책임보험 등 충분한 수준의 보험에 가입하여야 한다.
[페이지 12]
과업 지시서
1. 과업명 업무환경 가이드라인 기준 수립 컨설팅
2. 최종 산출물: 레이아웃 가이드 1종
"""


def _out(issues=None):
    return {"our_party": {"label": "수행사(다라)"}, "counterparty_label": "발주사", "issues": issues or []}


class ProviderExposureTest(unittest.TestCase):
    def setUp(self):
        self.out, self.extra = exposure_issues(_out(), CONTRACT)
        self.by = {i["id"]: i for i in self.extra}

    def test_we_are_provider(self):
        self.assertTrue(we_are_provider(CONTRACT, "수행사", "발주사"))
        self.assertFalse(we_are_provider(CONTRACT, "발주사", "수행사"))

    def test_paragraphs_join_lines_and_skip_pages(self):
        p = next(p for p in paragraphs(CONTRACT) if p["article"] == "13" and p["mark"] == "③")
        self.assertIn("실제로 발견한 날부터 기산한다.", p["text"])
        self.assertNotIn("[페이지", " ".join(x["text"] for x in paragraphs(CONTRACT)))

    def test_penalty_deleted_keeping_previous_sentence(self):
        rw = self.by["PEN-1"]["rewrite"]
        self.assertIn("위약벌", rw["target_text"])
        self.assertNotIn("위약벌", rw["replacement_text"])
        self.assertTrue(rw["replacement_text"].startswith("“수행사”가 제1항을 위반하는 경우"))
        self.assertEqual(self.by["PEN-1"]["risk"], "HIGH")

    def test_expansive_damages_narrowed(self):
        dmg = [i for i in self.extra if i["id"].startswith("DMG")]
        severe = next(i for i in dmg if "22조" in i["clause_path"])
        self.assertEqual(severe["risk"], "HIGH")
        new = severe["rewrite"]["replacement_text"]
        self.assertIn("통상손해", new)
        self.assertNotIn("특별손해", new)
        self.assertNotIn("다른 규정에도 불구하고", new)
        self.assertTrue(any("18조" in i["clause_path"] for i in dmg))

    def test_cap_added_with_only_intent_carveout(self):
        rep = self.by["CAP-1"]["rewrite"]["replacement_text"]
        self.assertIn("한도로 한다", rep)
        self.assertIn("고의 또는 중대한 과실", rep)
        self.assertNotIn("비밀유지", rep)

    def test_preexisting_ip_carveout_on_ownership_sentence(self):
        it = self.by["IP-PRE"]
        self.assertIn("귀속된다", it["rewrite"]["target_text"])
        rep = it["rewrite"]["replacement_text"]
        self.assertIn("기보유 지식재산", rep)
        self.assertIn("“수행사”에게 귀속", rep)
        self.assertIn("“목적물 등”에 포함되더라도", rep)

    def test_open_warranty_bounded(self):
        rep = self.by["WAR-OPEN"]["rewrite"]["replacement_text"]
        self.assertIn("하자보증기간 내에", rep)
        self.assertNotIn("발견한 날부터", rep)

    def test_security_insurance_excluded_for_document_service(self):
        it = self.by["SEC-SCOPE"]
        rep = it["rewrite"]["replacement_text"]
        self.assertIn("제11조", rep)
        self.assertIn("제24조 제5항", rep)
        self.assertIn("보류하지 아니한다", rep)
        self.assertEqual(it["rewrite"]["location"], "제24조 뒤에 제25조 신설")

    def test_no_security_exclusion_when_field_work(self):
        _o, extra = exposure_issues(_out(), CONTRACT.replace("레이아웃 가이드 1종", "가구 설치 공사"))
        self.assertNotIn("SEC-SCOPE", {i["id"] for i in extra})

    def test_termination_settlement_and_confidentiality(self):
        self.assertIn("이행된 부분에 대한 대금을 정산", self.by["PAY-TERM"]["rewrite"]["replacement_text"])
        self.assertTrue(self.by["CONF-MUTUAL"]["rewrite"]["replacement_text"].startswith("“수행사”와 “발주사”는"))
        self.assertIn("포트폴리오", self.by["CONF-PORT"]["rewrite"]["replacement_text"])

    def test_engine_rewrite_on_same_sentence_suppresses_injection(self):
        engine = {"id": "I-03", "rewrite": {
            "target_text": "또한 “수행사”는 손해배상과 별도로 20,000,000원의 위약벌을 “발주사”에 지급해야 한다.",
            "replacement_text": "위약벌은 부과하지 아니한다."}}
        _o, extra = exposure_issues(_out([engine]), CONTRACT)
        self.assertNotIn("PEN-1", {i["id"] for i in extra})

    def test_engine_ip_rewrite_gets_carveout_appended(self):
        tgt = ("이 계약에 따라 “수행사”가 제작하여 “발주사”에게 납품한 목적물 및 관련 자료(이하 “목적물 등”)에 대한 "
               "일체의 지식재산권은 “발주사”에게 귀속된다.")
        engine = {"id": "I-01", "rewrite": {"target_text": tgt, "replacement_text": tgt + " 단, 2차적저작물은 협의한다."}}
        out, extra = exposure_issues(_out([engine]), CONTRACT)
        self.assertNotIn("IP-PRE", {i["id"] for i in extra})
        self.assertIn("기보유 지식재산", out["issues"][0]["rewrite"]["replacement_text"])

    def test_engine_carveout_written_as_exclusion_is_not_duplicated(self):
        tgt = ("이 계약에 따라 “수행사”가 제작하여 “발주사”에게 납품한 목적물 및 관련 자료(이하 “목적물 등”)에 대한 "
               "일체의 지식재산권은 “발주사”에게 귀속된다.")
        rep = tgt.replace("지식재산권은", "지식재산권은, “수행사”가 이 계약 체결 전부터 보유한 도면·데이터(이하 “수행사 자산”)를 제외하고")
        engine = {"id": "I-01", "rewrite": {"target_text": tgt, "replacement_text": rep}}
        out, extra = exposure_issues(_out([engine]), CONTRACT)
        self.assertEqual(out["issues"][0]["rewrite"]["replacement_text"], rep)
        self.assertNotIn("IP-PRE", {i["id"] for i in extra})

    def test_buyer_side_gets_no_provider_items(self):
        out = {"our_party": {"label": "발주사"}, "counterparty_label": "수행사", "issues": []}
        _o, extra = exposure_issues(out, CONTRACT)
        ids = {i["id"] for i in extra}
        self.assertFalse(ids & {"CAP-1", "IP-PRE", "SEC-SCOPE", "PAY-TERM", "WAR-OPEN", "PEN-1"})


class CapCarveoutTest(unittest.TestCase):
    def test_provider_cap_exceptions_reduced(self):
        rep = ("당사자 일방은 통상손해를 배상하며, 그 책임은 용역대금 총액을 한도로 한다. 다만 고의 또는 중과실, 제3자 "
               "지식재산권 침해, 비밀유지의무 위반, 인명·재산 피해로 인한 손해에는 위 한도를 적용하지 않는다.")
        out = fix_cap_carveouts({"issues": [{"rewrite": {"target_text": "x", "replacement_text": rep}, "action": "a. 실익: b"}]}, True)
        new = out["issues"][0]["rewrite"]["replacement_text"]
        self.assertIn("다만, 고의 또는 중대한 과실로 인한 손해에는 위 한도를 적용하지 아니한다.", new)
        self.assertNotIn("지식재산권 침해", new)

    def test_buyer_keeps_broad_exceptions(self):
        rep = "책임은 계약금액을 한도로 한다. 다만 고의, 제3자 지식재산권 침해로 인한 손해에는 위 한도를 적용하지 않는다."
        out = fix_cap_carveouts({"issues": [{"rewrite": {"replacement_text": rep}}]}, False)
        self.assertEqual(out["issues"][0]["rewrite"]["replacement_text"], rep)


class LabelAndHoldFixTest(unittest.TestCase):
    def test_company_suffix_parenthesis_is_not_a_label(self):
        labs = expand_labels(["발주사"], CONTRACT)
        self.assertEqual(sorted(labs), ["가나", "발주사"])   # "(주)다라" 의 '주'·'과' 는 호칭이 아니다

    def test_engine_label_with_parenthesis_keeps_our_rewrites(self):
        from runtime.prototype import review as P
        tgt = "“수행사”는 “발주사”의 요청에 따라 선금 상당액을 보증금액으로 하는 계약보증보험증권을 “발주사”에 제공해야 한다."
        out = _out([{"id": "I-01", "title": "t", "clause_path": "제11조 ①", "risk": "MEDIUM", "action_type": "권장수정",
                     "quote": tgt, "problem": "p", "action": "a",
                     "rewrite": {"target_text": tgt, "replacement_text": "“수행사”는 “발주사”가 서면으로 요청한 경우에만 계약보증보험증권을 제공한다.",
                                 "location": "제11조 ①"}}])
        pr = P.to_review(out, contract_text=CONTRACT)
        dropped = pr.meta["prototype"].get("dropped") or []
        self.assertFalse([d for d in dropped if d["id"] == "I-01"], dropped)

    def test_penalty_and_our_duty_sentences_are_against_us(self):
        self.assertTrue(_against_us("또한 “수행사”는 손해배상과 별도로 20,000,000원의 위약벌을 “발주사”에 지급해야 한다.",
                                    ["수행사"], ["발주사"]))
        self.assertTrue(_against_us("“수행사”는 목적물이 이 계약에 명시된 기능에 적합한 신품임을 보증한다.", ["수행사"], ["발주사"]))
        self.assertFalse(_against_us("“수행사”는 대금을 청구할 수 있다.", ["수행사"], ["발주사"]))


if __name__ == "__main__":
    unittest.main()


class PipelineFixTest(unittest.TestCase):
    def test_resolve_party_label_variants(self):
        from runtime.review.direction_gate import resolve_party_label
        self.assertEqual(resolve_party_label("(주)다라", CONTRACT), "수행사")
        self.assertEqual(resolve_party_label("주식회사 가나(가나)", CONTRACT), "발주사")
        self.assertEqual(resolve_party_label("“수행사”((주)다라)", CONTRACT), "수행사")

    def test_empty_replacement_deletes_sentence(self):
        from runtime.prototype.review import _deletion_as_replace
        tgt, rep = _deletion_as_replace("또한 “수행사”는 손해배상과 별도로 20,000,000원의 위약벌을 “발주사”에 지급해야 한다.", CONTRACT)
        self.assertIn("위약벌", tgt)
        self.assertEqual(rep, "“수행사”가 제1항을 위반하는 경우, “발주사”는 이 계약을 해지할 수 있다.")

    def test_rewriting_our_duty_only_paragraph_is_not_held(self):
        from runtime.review.revision_set_check import _nothing_for_us
        self.assertTrue(_nothing_for_us("“수행사”는 자신의 비용과 책임으로 영업배상책임보험 등 충분한 수준의 보험에 가입하여야 한다.",
                                        ["수행사"], ["발주사"]))
        self.assertTrue(_nothing_for_us("“수행사”가 장소를 관리하며, “발주사”는 별도의 관리를 하지 않는다.", ["수행사"], ["발주사"]))
        self.assertFalse(_nothing_for_us("“수행사”는 대금 지급을 청구할 수 있다.", ["수행사"], ["발주사"]))
        self.assertFalse(_nothing_for_us("“발주사”는 검사 결과를 7일 이내에 통지하여야 한다.", ["수행사"], ["발주사"]))

    def test_weakening_reads_subject_per_clause(self):
        from runtime.review.direction_gate import check_weakening
        tgt = ("“수행사”가 위반하는 경우, “발주사”는 이 계약을 해지할 수 있고, 대금 지급 의무를 부담하지 않으며, "
               "“수행사”는 이미 지급받은 대금 전액을 “발주사”에 반환해야 한다.")
        rep = "“수행사”가 중대하게 위반한 경우 “발주사”는 서면 시정 요구 후 이 계약을 해지할 수 있다."
        self.assertEqual(check_weakening(tgt, rep, ours=["수행사"], theirs=["발주사"]), [])


class NewArticleLocationTest(unittest.TestCase):
    def test_new_article_heading_overrides_paragraph_location(self):
        from runtime.prototype import review as P
        out = _out([{"id": "I-06", "title": "t", "clause_path": "제24조", "risk": "MEDIUM", "action_type": "권장수정",
                     "quote": "", "missing_clause": True, "problem": "p", "action": "a",
                     "rewrite": {"target_text": "", "location": "제24조 뒤에 제24조의2 신설(제24조 ⑤ 뒤 제25조 신설)",
                                 "replacement_text": "제25조 (특약) 제11조는 적용하지 아니한다."}}])
        pr = P.to_review(out, contract_text=CONTRACT)
        self.assertEqual(pr.clause_results[0]["redline_instruction"]["edit_location"], "제24조 뒤에 제25조 신설")


class NewArticleKeptTest(unittest.TestCase):
    def test_article_heading_is_not_moved_into_paragraph(self):
        from runtime.review.revision_set_check import check_revision_set
        body = "제1조 (목적) 이 계약은 목적을 정한다.\n제2조 (보험) ① “수행사”는 보험에 가입한다.\n② 보험료는 “수행사”가 부담한다."
        cr = {"clause_id": "X", "article_number": "2", "display_path": "제2조", "risk_tier": "MEDIUM",
              "redline_instruction": {"edit_type": "insert_after", "target_text": "",
                                      "replacement_text": "제3조 (특약) 제2조는 적용하지 아니한다.",
                                      "edit_location": "제2조 뒤에 제3조 신설"}}
        check_revision_set([cr], clause_index={}, contract_text=body, ours=["수행사"], theirs=["발주사"])
        ri = cr["redline_instruction"]
        self.assertEqual(ri["edit_location"], "제2조 뒤에 제3조 신설")
        self.assertFalse(ri.get("held"), ri.get("hold_reason"))
