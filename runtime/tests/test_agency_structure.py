"""대행 구조 안전장치·신설 항 번호·요청 조 보호·전달본 문장(2026-12-18) — 마케팅 대행사를 통한 아티스트 협업 계약 실측을
계약 일반 규칙으로. 이름은 가명(가나·다라)."""
import unittest

from runtime.review import business_brief as B
from runtime.review.checklists import deal_operations as D
from runtime.review.checklists import our_side as O

AGENCY = """가나 × 다라 브랜디드 콘텐츠 제작 계약서
주식회사 가나(이하 “가나”)와 주식회사 다라(이하 “다라”)는 아티스트 협업에 관하여 다음과 같이 계약한다.
제2조 (정의)
1. “아티스트 계약”이란 용역 수행을 위하여 “다라”가 아티스트 측과 체결하는 출연·가창·공연에 관한 계약을 말한다.
제5조 (계약금액)
① 계약금액은 금 일억원정으로 한다. 계약금액에는 아티스트에게 지급하는 대가 일체가 포함된다.
제6조 (대금의 지급)
① “가나”는 선금 3천만원을 본 계약 체결 후 세금계산서를 받은 날부터 [ ]일 이내에 지급한다.
② 대금은 “다라” 명의의 계좌로 지급한다.
제7조 (아티스트 계약)
① 아티스트 계약은 “다라”가 자기 책임으로 체결한다.
② “다라”는 아티스트 계약 체결 후 사본을 “가나”에 제출한다.
제13조 (해지)
① 각 당사자는 상대방이 위반하면 해지할 수 있다.
② 해지된 경우 “다라”는 받은 대금에서 검수 마친 부분을 뺀 금액을 반환한다.
"""
OUT = {"our_party": {"label": "가나", "role": "광고주 — 대금을 내고 콘텐츠를 받는다"},
       "money_flows": [{"payer": "가나", "payee": "다라"}], "issues": [], "checklist": []}


class AgencyGapsTest(unittest.TestCase):
    def test_agency_structure_asks_three_safeguards(self):
        keys = [g["key"] for g in D.operations_gaps(dict(OUT), AGENCY)]
        for k in ("AG-UNDERTAKE", "AG-PRECOND", "AG-PAYDOWN"):
            self.assertIn(k, keys)

    def test_one_line_undertaking_is_not_enough_but_annex_form_is(self):
        thin = {**OUT, "issues": [{"id": "I-1", "rewrite": {"target_text": "", "location": "제7조 ② 뒤에 ③ 신설",
                                                             "replacement_text": "③ “다라”는 아티스트 본인이 서명한 확약서를 제출한다."}}]}
        self.assertIn("AG-UNDERTAKE", [g["key"] for g in D.operations_gaps(dict(thin), AGENCY)])
        full = {**OUT, "issues": [{"id": "I-1", "rewrite": {"target_text": "", "location": "계약서 끝(서명란 뒤) [별지] 신설",
                                                             "replacement_text": "[별지] 아티스트 확약서\n확약인은 “가나”에 직접 의무를 지며 "
                                                                                 "“다라”와 연대하여 배상한다."}}]}
        o = dict(full)
        self.assertNotIn("AG-UNDERTAKE", [g["key"] for g in D.operations_gaps(o, AGENCY)])
        self.assertIn("I-1", o.get("frame_handled") or [])

    def test_advance_conditioned_on_documents_counts(self):
        out = {**OUT, "issues": [{"id": "I-2", "rewrite": {
            "target_text": "본 계약 체결 후 세금계산서를 받은 날부터 [ ]일 이내에 지급한다.",
            "replacement_text": "제7조의 아티스트 계약 사본, 확약서 및 보증증권을 모두 제출받고 세금계산서를 받은 날부터 [ ]일 이내에 지급한다."}}]}
        self.assertNotIn("AG-PRECOND", [g["key"] for g in D.operations_gaps(dict(out), AGENCY)])

    def test_plain_service_contract_is_not_agency(self):
        plain = "용역 계약서\n제1조 (목적) 갑은 을에게 소프트웨어 개발을 맡긴다.\n제2조 (대금) 갑은 선금을 지급한다.\n"
        self.assertFalse(D.is_agency_structure(plain))


class RenumberTest(unittest.TestCase):
    def test_added_wording_and_existing_marks(self):
        # 한쪽은 "추가"(신설이란 말 없음)로 ③·④, 다른 쪽은 ③ 신설 — 두 번째를 ⑤ 로, 위치의 작업 설명은 걷는다
        out = {"issues": [
            {"id": "A", "risk": "MEDIUM", "rewrite": {"target_text": "", "location": "제13조 ② 뒤에 ③·④ 추가",
                                                      "replacement_text": "③ 가\n④ 나"}},
            {"id": "B", "risk": "MEDIUM", "rewrite": {"target_text": "", "replacement_text": "③ 다",
                                                      "location": "제13조 ① 뒤에 항 신설 (기존 ②의 번호는 변경하지 아니하고 ② 뒤에 ③으로 신설)"}}]}
        res = O.renumber_inserts(out, AGENCY)["issues"]
        self.assertEqual("⑤ 다", res[1]["rewrite"]["replacement_text"])
        self.assertEqual("제13조 ④ 뒤에 ⑤ 신설", res[1]["rewrite"]["location"])

    def test_low_inserts_do_not_reserve_numbers(self):
        out = {"issues": [
            {"id": "A", "risk": "LOW", "rewrite": {"target_text": "", "location": "제13조 ② 뒤에 ③ 추가", "replacement_text": "③ 가"}},
            {"id": "B", "risk": "MEDIUM", "rewrite": {"target_text": "", "location": "제13조 ② 뒤에 ③ 신설", "replacement_text": "③ 나"}}]}
        res = O.renumber_inserts(out, AGENCY)["issues"]
        self.assertEqual("③ 나", res[1]["rewrite"]["replacement_text"])

    def test_insert_colliding_with_existing_paragraph(self):
        out = {"issues": [{"id": "A", "risk": "HIGH", "rewrite": {"target_text": "", "location": "제6조 ① 뒤에 ② 신설",
                                                                 "replacement_text": "② 가"}}]}
        res = O.renumber_inserts(out, AGENCY)["issues"]
        self.assertEqual("③ 가", res[0]["rewrite"]["replacement_text"])


class RequestedArticleTest(unittest.TestCase):
    def test_request_naming_articles_protects_its_issues(self):
        issues = [{"id": f"I-{n:02d}", "risk": "MEDIUM", "action_type": "권장수정", "title": f"정리 {n}",
                   "clause_path": f"제{n}조"} for n in range(1, 16)]
        out = {"issues": issues, "answers": [{"question": "요청 1: 아티스트 계약 구조(제7조·제12조)에서 보호 장치가 충분한가",
                                              "issue_ids": ["I-03", "I-04", "I-07", "I-12", "I-13"]}]}
        res = {i["id"]: i["risk"] for i in D.prioritize(out)["issues"]}
        self.assertEqual("MEDIUM", res["I-07"])
        self.assertEqual("MEDIUM", res["I-12"])


class BriefSentenceTest(unittest.TestCase):
    def test_reordered_sentences_keep_periods(self):
        t = B._on_topic("다라는 대행사다. 미체결 시 돌려받을 근거가 없다. 경쟁 브랜드 출연 제한도 없다.", "경쟁 브랜드 출연 제한")
        self.assertIn("없다. 다라는", t)
        self.assertEqual("경쟁 브랜드 출연 제한도 없다.", B._two(t, 1))

    def test_undecided_label_has_no_open_paren(self):
        terms = B.undecided_terms("선급금 반환 보증보험증권(보증금액 [ ], 피보험자 “가나”)을 제출한다.", contract_text="", answers_text="")
        self.assertTrue(terms)
        self.assertNotIn("(", terms[0])


class RevisionReferenceTest(unittest.TestCase):
    CONTRACT = "제5조(지급)\n① 갑은 선금을 지급한다.\n② 대금은 을 계좌로 지급한다.\n제12조(해지)\n① 갑은 해지할 수 있다.\n"

    def _cr(self, cid, art, loc, repl, target=""):
        ri = {"edit_type": "insert_after" if not target else "replace", "target_text": target,
              "edit_location": loc, "replacement_text": repl}
        return {"clause_id": cid, "display_path": f"제{art}조", "article_number": art, "risk_tier": "HIGH",
                "original_text": target, "has_rewrite_change": True, "redline_instruction": ri}

    def test_reference_to_paragraph_another_edit_inserts(self):
        from runtime.review.clause_index import build_clause_index
        from runtime.review.revision_set_check import check_revision_set

        a = self._cr("I-01", "5", "제5조 ① 선금 문장", "갑은 제3항의 보증증권을 받은 뒤 선금을 지급한다.", target="갑은 선금을 지급한다.")
        b = self._cr("I-02", "5", "제5조 ② 뒤에 ③ 신설", "③ 을은 선금 전액의 보증증권을 낸다.")
        c = self._cr("I-03", "12", "제12조 ① 뒤에 ② 신설", "② 을이 제5조 제3항의 증권을 내지 않으면 갑은 해지할 수 있다.")
        rep = check_revision_set([a, b, c], clause_index=build_clause_index(self.CONTRACT, None), contract_text=self.CONTRACT)
        self.assertFalse(rep.get("reference_errors"), rep.get("reference_errors"))

    def test_annex_form_items_are_not_article_paragraphs(self):
        from runtime.review.clause_index import build_clause_index
        from runtime.review.revision_set_check import check_revision_set
        from runtime.review.docx_redline import _is_annex

        d = self._cr("I-04", "", "계약서 끝(서명란 뒤) [별지] 신설",
                     "[별지] 확약서\n1. (진술) 확약인은 보장한다.\n2. (책임) 제1항의 진술이 다르면 배상한다.")
        rep = check_revision_set([d], clause_index=build_clause_index(self.CONTRACT, None), contract_text=self.CONTRACT)
        self.assertFalse(d["redline_instruction"].get("held"), rep.get("held"))
        self.assertNotIn("제13조", str(d["redline_instruction"].get("edit_location")))
        self.assertTrue(_is_annex(d["redline_instruction"]["edit_location"], ""))


class OutputShapeTest(unittest.TestCase):
    def test_annex_form_split_into_paragraphs(self):
        from runtime.review.docx_redline import _annex_lines

        t = ("[별지] 아티스트 확약서. 아티스트 [ ]는 다음과 같이 확약한다. 1. 이용 동의: 범위. 2. 통지: 위 3.의 사유가 생기면 알린다. "
             "2027년 [ ]월 [ ]일 아티스트 [ ](서명) 소속사 [ ] 대표 [ ](서명)")
        lines = _annex_lines(t)
        self.assertEqual("[별지] 아티스트 확약서", lines[0])
        self.assertIn("2. 통지: 위 3.의 사유가 생기면 알린다.", lines)
        self.assertEqual("소속사 [ ] 대표 [ ](서명)", lines[-1])

    def test_cell_citing_article_is_not_heading(self):
        from runtime.review.final_docx_check import _RX_ART_HEAD

        self.assertFalse(_RX_ART_HEAD.match("제7조 ③에 따른 아티스트 계약 사본"))
        self.assertFalse(_RX_ART_HEAD.match("제7조 제5항의 확약서"))
        self.assertTrue(_RX_ART_HEAD.match("제7조 (아티스트 계약)"))
        self.assertTrue(_RX_ART_HEAD.match("제7조 아티스트 계약"))

    def test_lead_mark_not_doubled(self):
        self.assertEqual("아티스트가 입건된 경우", O.keep_item_number("아티스트가 범죄", "① 아티스트가 입건된 경우"))

    def test_strengthening_rewrite_not_held(self):
        from runtime.review.revision_set_check import _strengthens

        cr = {"our_effect": "강화."}
        t = "이용허락은 “가나”가 직접 계약으로 정한다. “다라”는 자료 제공에 협조한다."
        r = "이용허락은 “다라”가 자기 책임으로 받아 제출한다. “다라”가 받지 못하면 대금을 반환한다."
        self.assertTrue(_strengthens(cr, t, r, ["다라"]))
        self.assertFalse(_strengthens({"our_effect": "중립"}, t, r, ["다라"]))


class AnnexKeptTest(unittest.TestCase):
    def test_referenced_annex_not_demoted(self):
        from runtime.review.checklists import deal_operations as D

        issues = [{"id": f"I-{n:02d}", "risk": "HIGH", "action_type": "필수수정", "title": f"쟁점{n}",
                   "rewrite": {"replacement_text": "“다라”는 별지 서식의 확약서를 제출한다." if n == 1 else f"문장 {n}"}}
                  for n in range(1, 16)]
        issues.append({"id": "I-99", "risk": "MEDIUM", "action_type": "필수수정", "title": "확약서 별지",
                       "rewrite": {"replacement_text": "[별지] 확약서. 1. 이용 동의"}})
        res = D.prioritize({"issues": issues})
        annex = next(it for it in res["issues"] if it["id"] == "I-99")
        self.assertEqual("MEDIUM", annex["risk"])


class InsertPlacementTest(unittest.TestCase):
    def test_titled_heading_preferred_over_table_cell(self):
        import xml.etree.ElementTree as ET
        from runtime.review import docx_redline as R

        W = R.W

        def p(t):
            e = ET.Element(f"{W}p"); r = ET.SubElement(e, f"{W}r"); x = ET.SubElement(r, f"{W}t"); x.text = t
            return e
        paras = [p("제2조 (목적)"), p("제10조"), p("음원 광고 활용"), p("제4조 (일정)"), p("① 일정"),
                 p("제10조 (공연)"), p("① 공연"), p("③ 비용"), p("제11조 (검수)")]
        idx = R._build_article_index(paras)
        self.assertEqual(7, R._article_end(paras, idx, "10"))

    def test_low_insert_numbered_after_higher_ones(self):
        out = {"issues": [
            {"id": "I-11", "risk": "LOW", "rewrite": {"target_text": "", "location": "제11조 ③ 뒤에 ④ 신설", "replacement_text": "④ 표시"}},
            {"id": "OP3", "risk": "MEDIUM", "rewrite": {"target_text": "", "location": "제11조 ③ 뒤에 ④ 신설", "replacement_text": "④ 지체상금"}},
        ]}
        res = O.renumber_inserts(out, "제11조 (검수)\n① 가\n② 나\n③ 다\n")
        by = {it["id"]: it["rewrite"] for it in res["issues"]}
        self.assertTrue(by["OP3"]["replacement_text"].startswith("④"))
        self.assertTrue(by["I-11"]["replacement_text"].startswith("⑤"))
        self.assertEqual(["I-11", "OP3"], [it["id"] for it in res["issues"]])

    def test_annex_date_inside_item_not_split(self):
        from runtime.review.docx_redline import _annex_lines

        lines = _annex_lines("[별지] 확약서. 1. 이행: 2027년 5월 20일 공연을 이행한다. 20[ ]년 [ ]월 [ ]일 서명란")
        self.assertIn("1. 이행: 2027년 5월 20일 공연을 이행한다.", lines)
        self.assertIn("20[ ]년 [ ]월 [ ]일 서명란", lines)


if __name__ == "__main__":
    unittest.main()
