"""거래 구조·우리 쪽 방향·결과물 정확성 점검(2026-12-18) — 전대차 실측에서 놓친 것들을 계약 일반 규칙으로."""
import unittest

from runtime.review.checklists import deal_operations as D
from runtime.review.checklists import our_side as O

SUBLEASE = """전 대 차 계 약 서
전 대 인 주식회사 가나(000-00-00000)
전 차 인 다라상회 대표 홍길동 (590101-1234567)
제2조 (계약기간) 전대차 기간은 원임대차 기간 내로 한다.
제7조 (공과금) 2. 전차인의 명의로 변경신고가 불가능한 제 공과금은 전대인이 납부하고 즉시 전차인에게 청구한다.
제16조 (양도) ① 전차인이 원할 경우, 전대인은 임대인의 동의를 전제로 별도의 권리금 없이 양수를 보장한다.
② 전대인이 임대차 계약을 연장할 경우 전대차에 대하여 전차인에게 우선권을 부여한다.
제17조 (기타) 임대인의 동의를 받은 전대차이다.
"""
OUT = {"our_party": {"label": "전대인", "role": "원임대차의 임차인으로서 매장을 전대하는 공급자"},
       "money_flows": [{"payer": "전차인", "payee": "전대인"}], "issues": [], "checklist": []}


class StructureGapsTest(unittest.TestCase):
    def test_sublease_safeguards_and_our_promises(self):
        gaps = D.operations_gaps(dict(OUT), SUBLEASE)
        keys = [g["key"] for g in gaps]
        self.assertIn("LINK-END", keys)          # 원임대차 종료 연동
        self.assertEqual(2, len([k for k in keys if k.startswith("OUR")]))   # 양수 보장·우선권
        self.assertIn("REPAY", keys)             # 대납 공과금 상환 기한

    def test_number_only_fix_does_not_count_as_handling_promise(self):
        out = {**OUT, "issues": [{"id": "I-1", "rewrite": {
            "target_text": "② 전대인이 임대차 계약을 연장할 경우 전대차에 대하여 전차인에게 우선권을",
            "replacement_text": "② 전대인이 제17조의 임대차 계약을 연장할 경우 전대차에 대하여 전차인에게 우선권을"}}]}
        self.assertEqual(2, len([g for g in D.operations_gaps(out, SUBLEASE) if g["key"].startswith("OUR")]))

    def test_plain_lease_is_not_linked_deal(self):
        lease = "임 대 차 계 약 서\n임대인 가나 임차인 다라\n제5조 임차인은 임대인의 동의 없이 전대할 수 없다."
        self.assertNotIn("LINK-END", [g["key"] for g in D.operations_gaps(dict(OUT), lease)])

    def test_framework_rows_without_rewrite_are_followed_up(self):
        out = {**OUT, "checklist": [{"type": "연결", "item": "원임대차 종료 시 전대차 종료", "status": "없음", "issue_ids": []},
                                    {"type": "의무", "item": "제16조 ① 양수 보장", "status": "삭제", "issue_ids": ["I-9"]},
                                    {"type": "구조", "item": "보증금", "status": "있음", "issue_ids": []}]}
        g = D.structure_gaps(out, [])
        self.assertEqual(["FR01", "FR02"], [x["key"] for x in g])

    def test_promised_article_without_rewrite(self):
        text = "제14조 (해지) ...\n제15조 (손해) ...\n제16조 (양도) ② 제18조에서 정한"
        out = {"issues": [{"id": "I-5", "risk": "MEDIUM", "action_type": "권장수정", "title": "번호 정정",
                           "action": "제16조 ②와 제14조의 인용을 정정한다.",
                           "rewrite": {"target_text": "② 제18조에서 정한", "replacement_text": "② 제17조에서 정한"}}]}
        g = D.promised_edit_gaps(out, text)
        self.assertEqual(1, len(g))
        self.assertIn("제14조", g[0]["label"])


class DirectionTest(unittest.TestCase):
    def test_consent_to_mutual_agreement_is_weakening_and_dropped_without_basis(self):
        out = {**OUT, "issues": [{"id": "I-3", "rewrite": {"target_text": "4. 단, 전대인의 동의 하에 익월 10일에 지급한다.",
                                                         "replacement_text": "4. 단, 전대인과 전차인이 합의하는 경우 익월 10일에 지급한다."}}]}
        self.assertEqual("I-3", O.weakening(out, SUBLEASE)[0]["id"])
        kept, dropped = O.drop_unfounded(out, SUBLEASE)
        self.assertEqual([], kept["issues"])
        self.assertEqual("I-3", dropped[0]["id"])

    def test_irrelevant_consent_phrase_is_not_a_right(self):
        out = {**OUT, "issues": [{"id": "R-5", "rewrite": {"target_text": "전대인의 승낙 유무와 무관하게 부속물을 모두 철거한다",
                                                         "replacement_text": "부속물을 철거하되 전대인이 서면으로 존치를 승인한 부분은 제외한다"}}]}
        self.assertEqual([], O.weakening(out, SUBLEASE))

    def test_cap_on_money_we_receive(self):
        out = {**OUT, "issues": [{"id": "I-1", "compliance_basis": "대리점법 제9조", "rewrite": {
            "target_text": "협의가 이루어지지 않는 경우 전대료는 3% 인상된 것으로 본다.",
            "replacement_text": "협의가 이루어지지 않는 경우 전대료는 3% 또는 원임대차 증액률 중 낮은 비율로 인상된 것으로 본다."}}]}
        f = O.weakening(out, SUBLEASE)
        self.assertEqual("우리가 받을 금액·비율에 상한을 새로 씌움", f[0]["kind"])
        self.assertIn("원문 문장을 `target_text` 로 그대로 복사", O.direction_focus(f))
        kept, dropped = O.drop_unfounded(out, SUBLEASE)   # 근거가 있으면 걷어 내지 않는다(재검토가 판단)
        self.assertEqual(1, len(kept["issues"]))

    def test_supersede_replaces_flagged_rewrite(self):
        out = {"issues": [{"id": "I-1", "rewrite": {"target_text": "A 문장이다", "replacement_text": "약화"}}]}
        extra = {"issues": [{"id": "X", "compliance_basis": "", "action": "새 조치", "rewrite": {
            "target_text": "A 문장이다", "replacement_text": "우리 권리 유지 문구"}}, {"id": "Y", "rewrite": {}}]}
        out2, rest, done = O.supersede(out, extra, {"I-1"})
        self.assertEqual("우리 권리 유지 문구", out2["issues"][0]["rewrite"]["replacement_text"])
        self.assertEqual(["Y"], [i["id"] for i in rest["issues"]])
        self.assertEqual(["I-1"], done)

    def test_supersede_revert(self):
        out = {"issues": [{"id": "I-1", "rewrite": {"target_text": "A 문장이다", "replacement_text": "약화"}}]}
        extra = {"issues": [{"id": "X", "action_type": "현행 유지", "rewrite": {"target_text": "A 문장이다",
                                                                              "replacement_text": "A 문장이다"}}]}
        self.assertEqual([], O.supersede(out, extra, {"I-1"})[0]["issues"])


class AccuracyTest(unittest.TestCase):
    def test_item_number_kept(self):
        self.assertEqual("⑤ 기타 중대한 위반", O.keep_item_number("⑤ 기타 위반", "③ 기타 중대한 위반"))
        self.assertEqual("② 가 ③ 나", O.keep_item_number("② 가", "② 가 ③ 나"))
        self.assertEqual("① 새 ② 둘", O.keep_item_number("⑤ 기타", "① 새 ② 둘"))   # 여러 호를 다시 쓴 경우는 그대로

    def test_noop_after_number_restore_dropped(self):
        out = {"issues": [{"id": "R-4", "risk": "LOW", "action_type": "권장수정",
                           "rewrite": {"target_text": "④ 파산", "replacement_text": "④ 파산"}}]}
        self.assertEqual([], O.drop_noop(out)["issues"])

    def test_process_words_removed(self):
        s = "2개월 기준은 무효가 될 수 있다 1차 검토는 ⑤호만 다루고 ①호는 고치지 않았다 (회사 기준: 해지)."
        self.assertEqual("2개월 기준은 무효가 될 수 있다 (회사 기준: 해지).", O.strip_process_words(s))
        self.assertEqual("문제 없다.", O.strip_process_words("문제 없다."))

    def test_rrn_masked_and_high(self):
        out = O.mask_rrn({"issues": []}, SUBLEASE)
        it = out["issues"][0]
        self.assertEqual("HIGH", it["risk"])
        self.assertIn("590101-1******", it["rewrite"]["replacement_text"])
        self.assertIn(it["rewrite"]["target_text"], SUBLEASE)
        # 엔진이 낮음으로 다룬 경우 — 등급만 올린다
        low = {"issues": [{"id": "I-7", "risk": "LOW", "action_type": "권장수정", "rewrite": {
            "target_text": "대표 홍길동 (590101-1234567)", "replacement_text": "대표 홍길동 (사업자등록번호: [ ])"}}]}
        self.assertEqual("HIGH", O.mask_rrn(low, SUBLEASE)["issues"][0]["risk"])

    def test_dedupe_keeps_wider_rewrite_on_higher_risk_issue(self):
        out = {"issues": [
            {"id": "I-5", "risk": "MEDIUM", "rewrite": {"target_text": "② 전대인이 제18조 임대차를 연장할 경우 우선권을",
                                                       "replacement_text": "② 전대인이 제17조 임대차를 연장할 경우 우선권을"}},
            {"id": "OP2", "risk": "HIGH", "rewrite": {
                "target_text": "② 전대인이 제18조 임대차를 연장할 경우 우선권을 부여한다.",
                "replacement_text": "② 전대인이 제17조 임대차를 연장할 경우 전차인과 우선 협의할 수 있다."}}]}
        res = O.dedupe_rewrites(out)["issues"]
        self.assertEqual(["OP2"], [i["id"] for i in res])
        self.assertIn("우선 협의", res[0]["rewrite"]["replacement_text"])


class GlossTest(unittest.TestCase):
    def test_sublessor_gloss_is_a_person(self):
        from runtime.review import business_brief as B

        concl = ["전대인은 즉시 해지할 수 있다. 전대 범위는 넓다."]
        B._gloss_apply(concl)
        self.assertIn("전대인(빌린 공간을 다시 빌려주는 사람)", concl[0])
        self.assertNotIn("전대인(빌린 공간을 다시 남에게 빌려주는 것)", concl[0])


if __name__ == "__main__":
    unittest.main()


class BanTermTest(unittest.TestCase):
    def test_ban_without_termination(self):
        text = SUBLEASE + "제12조(양도 금지) 전차인은 전대인의 승인 없이 전차권을 제3자에게 양도하거나 전전대 할 수 없다.\n제13조(해지) ① 전차인이 전대료를 3기 연체한 경우 해지할 수 있다.\n"
        self.assertIn("BAN-TERM", [g["key"] for g in D.operations_gaps(dict(OUT), text)])
        covered = text.replace("3기 연체한 경우", "3기 연체하거나 제12조를 위반한 경우")
        self.assertNotIn("BAN-TERM", [g["key"] for g in D.operations_gaps(dict(OUT), covered)])

    def test_gloss_not_inside_compound(self):
        from runtime.review import business_brief as B

        concl = ["전대료를 연체하면 해지한다. 전대 범위는 넓다."]
        B._gloss_apply(concl)
        self.assertNotIn("전대(", concl[0].split(".")[0])
        self.assertIn("전대(빌린 공간을 다시 남에게 빌려주는 것) 범위", concl[0])


class GlossSecondUseTest(unittest.TestCase):
    def test_short_term_not_glossed_inside_longer_term_later(self):
        from runtime.review import business_brief as B

        concl = ["전대인은 해지한다.", "전대인이 해지할 수 있다."]
        B._gloss_apply(concl)
        self.assertNotIn("전대(", concl[1])


class LabelAndNumberingTest(unittest.TestCase):
    BUILD = ("도급계약서\n발주자 갑 수급인 을\n제12조 ① 을은 갑의 승인 없이 이 공사를 제3자에게 하도급할 수 없다.\n"
             "② 갑이 하도급대금을 직접 지급한 경우에는 갑의 을에 대한 대금지급채무는 소멸한다.\n제35조(해지) 을은 해지할 수 있다.\n")
    OUT = {"our_party": {"label": "을(수급인)", "role": "수급인"}, "money_flows": [{"payer": "갑", "payee": "을"}], "issues": []}

    def test_our_own_ban_and_word_inside_payment_are_not_counterparty_ban(self):
        self.assertNotIn("BAN-TERM", [g["key"] for g in D.operations_gaps(dict(self.OUT), self.BUILD)])

    def test_cap_on_our_liability_is_not_weakening(self):
        out = {**self.OUT, "issues": [{"id": "I-4", "rewrite": {
            "target_text": "을은 지체일수에 지체상금율을 곱한 금액을 지체상금으로 갑에게 납부하여야 한다.",
            "replacement_text": "을은 지체일수에 지체상금율을 곱한 금액을 지체상금으로 갑에게 납부하되, 계약금액의 10%를 초과하지 아니한다."}}]}
        self.assertEqual([], O.weakening(out, self.BUILD))

    def test_duplicate_inserted_item_numbers_renumbered(self):
        out = {"issues": [
            {"id": "A", "rewrite": {"target_text": "", "location": "제5조 ④ 뒤에 ⑧ 신설", "replacement_text": "⑧ 가"}},
            {"id": "B", "rewrite": {"target_text": "", "location": "제5조 ⑦ 뒤에 ⑧ 신설", "replacement_text": "⑧ 나"}}]}
        res = O.renumber_inserts(out)["issues"]
        self.assertEqual("⑨ 나", res[1]["rewrite"]["replacement_text"])
        self.assertIn("⑨", res[1]["rewrite"]["location"])


class AffiliateTest(unittest.TestCase):
    def test_affiliate_cap(self):
        issues = [{"id": f"I-{n:02d}", "risk": "MEDIUM", "action_type": "권장수정", "title": f"정리 {n}"} for n in range(1, 10)]
        issues.append({"id": "I-20", "risk": "MEDIUM", "action_type": "수용 가능한 위험", "title": "보증금 없음 — 채권 확보"})
        res = D.prioritize({"issues": issues}, affiliate=True)
        self.assertEqual(5, len([i for i in res["issues"] if i["risk"] == "MEDIUM" and i["action_type"] == "권장수정"]))
        self.assertNotIn("I-20", [i["id"] for i in res["issues"]])
        self.assertTrue(D.is_affiliate_deal("계열사에 전대하는 계약"))
        self.assertFalse(D.is_affiliate_deal("대리점 전대차"))
