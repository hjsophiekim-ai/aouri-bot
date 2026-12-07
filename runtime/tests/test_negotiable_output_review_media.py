"""광고 콘텐츠 계약(리뷰 매체 유형) 출력 결함 회귀 — 2026-12-07.

팀원 검토와 비교해 드러난 결함:
  1. 같은 조 뒤에 새 조를 여럿 세우면 변경추적본에 제5조의4·3·2 처럼 거꾸로 들어갔다.
  2. 같은 쟁점에 쌓인 예전 검토 결과의 값("연 6% 지연손해금", "10영업일")이 최종 문구에 없는데도
     "미확정 조건(합의 전): 6퍼센트" 로 실렸다.
  3. 변경추적본 메모(상대방에게 가는 파일)에 등급·"우리 회사 위험"·의뢰인이 답한 말이 그대로 실렸다.
  4. 전달본 3절의 쟁점 번호가 건너뛰고(2절로 옮긴 쟁점의 번호가 안 보임), 같은 확인 사항이 말만 바꿔 두세 번 실렸다.
네트워크·AI 없이 결정적으로 본다.
"""
from __future__ import annotations

import unittest

from runtime.review.business_brief import grounded_undecided, _near_dup, _bigrams
from runtime.review.docx_redline import _strip_internal, build_redline_docx, comment_text, docx_paragraph_texts
from runtime.tests.test_change_set_tracked_compare import _docx, _p


class GroundedUndecidedTest(unittest.TestCase):
    def test_drops_values_not_in_shown_text(self):
        shown = "제1조의 콘텐츠 업로드가 완료된 후 지급한다. 미이행 부분에 해당하는 금액을 [ ]일 이내 반환한다."
        self.assertEqual(grounded_undecided(["6퍼센트", "10영업일", "금액을 [ ]일"], shown), ["금액을 [ ]일"])

    def test_keeps_value_that_is_in_text(self):
        self.assertEqual(grounded_undecided(["연 6%"], "연 6%의 지연손해금을 가산한다"), ["연 6%"])
        self.assertEqual(grounded_undecided(["6퍼센트"], "연 6%의 지연손해금"), ["6퍼센트"])

    def test_keeps_named_blank_label(self):
        self.assertEqual(grounded_undecided(["지정 선적항"], "FOB [지정 선적항], Incoterms 2020"), ["지정 선적항"])

    def test_drops_blank_label_when_text_has_no_blank(self):
        self.assertEqual(grounded_undecided(["노출 기간"], "게시를 유지하여야 한다."), [])


class InsertOrderTest(unittest.TestCase):
    def _new(self, cid: str, sub: int, body: str) -> dict:
        return {"clause_id": cid, "display_path": f"신설(제5조의{sub})", "original_text": "", "risk_tier": "MEDIUM",
                "review_category": "권장수정", "has_rewrite_change": True, "issue_title": "t",
                "brief_action": "a", "brief_risk": "r",
                "redline_instruction": {"edit_type": "insert_after", "target_text": "",
                                        "replacement_text": f"제5조의{sub} ({body}) 내용", "edit_location": f"제5조 다음(제5조의{sub} 신설)"}}

    def test_new_articles_follow_number_order_regardless_of_processing_order(self):
        src = _docx([_p(("제5조 (의무)", True)), _p(("① 성실히 수행한다.", False)),
                     _p(("제6조 (광고주의 의무)", True)), _p(("① 협조한다.", False))])
        crs = [self._new("c4", 4, "권리 비침해 보증"), self._new("c2", 2, "표시광고 준수"), self._new("c3", 3, "시정 및 삭제")]
        red, _ = build_redline_docx(docx_bytes=src, original_clauses=[], clause_results=crs, date="2026-12-07T00:00:00Z")
        texts = [t for t in docx_paragraph_texts(red) if t.strip()]
        order = [n for t in texts for n in ("제5조의2", "제5조의3", "제5조의4", "제6조") if t.startswith(n)]
        self.assertEqual(order, ["제5조의2", "제5조의3", "제5조의4", "제6조"], texts)


class CounterpartySafeCommentTest(unittest.TestCase):
    def test_counterparty_note_replaces_internal_memo(self):
        cr = {"display_path": "제4조 제2항 나목", "risk_tier": "MEDIUM", "review_category": "권장수정",
              "brief_action": "잔금 조건을 바꾼다. 사용자도 반환조건이 없다고 했다.", "brief_risk": "우리 회사가 돈을 날린다.",
              "counterparty_note": "게시 확인 후 잔금을 지급하는 것이 통상적이어서 지급 시점을 명확히 하고자 합니다.",
              "suggested_rewrite": "금액을 [ ]일 이내 반환한다.", "undecided_terms": ["금액을 [ ]일", "6퍼센트"]}
        t = comment_text(cr)
        self.assertIn("게시 확인 후 잔금", t)
        for bad in ("MEDIUM", "우리 회사", "사용자", "법무 승인", "6퍼센트"):
            self.assertNotIn(bad, t)

    def test_client_statement_removed_from_internal_memo(self):
        self.assertEqual(_strip_internal("반환 근거가 약하다. 사용자도 반환조건이 없다고 했다."), "반환 근거가 약하다.")
        self.assertEqual(_strip_internal("사용자 진술상 책임은 시디즈에 있다. 계약서에는 없다."), "계약서에는 없다.")
        # 말한 것을 옮긴 문장이 아니면 그대로 둔다
        self.assertEqual(_strip_internal("사용자가 접속한 기록을 보관한다."), "사용자가 접속한 기록을 보관한다.")


class ChecklistDedupeTest(unittest.TestCase):
    def test_rephrased_duplicate_is_detected(self):
        kept = [_bigrams("출연자A는 리뷰미디어 소속인가요, 별도 출연자인가요? 출연 계약과 초상·영상 이용 범위는 어떻게 되어 있나요?")]
        self.assertTrue(_near_dup("출연자A와 리뷰미디어의 출연 계약과 초상 이용 범위 확인", kept))

    def test_different_check_is_kept(self):
        kept = [_bigrams("결과물 수령 시 검수 담당자와 일정 지정")]
        self.assertFalse(_near_dup("민원 접수 시 광고 교체 담당자와 연락 체계 지정", kept))


class ProcedureRulesTest(unittest.TestCase):
    """절차 지침에 협상 가능성 원칙이 들어 있다 — 지침에서 빠지면 같은 과잉·비대칭 요구가 되살아난다."""

    def test_principle_10_present(self):
        from runtime.prototype.review import SCHEMA, procedure_text

        t = procedure_text()
        for k in ("협상 가능한 의견", "비례", "이미 협의한 판", "상대방이 받아들일 형태", "기존 조항에 붙인다", "양보안", "상대방용 사유",
                  "우리 책임 무제한"):
            self.assertIn(k, t)
        # 스키마에 칸을 더하면 엄격 출력 문법이 한도를 넘어 API 400(2026-12-07 실측) — 칸 수를 고정한다
        issue_props = set(SCHEMA["properties"]["issues"]["items"]["properties"])
        self.assertEqual(issue_props, {"id", "clause_path", "clause_title", "quote", "missing_clause", "title", "risk",
                                       "action_type", "current", "problem", "action", "rewrite", "compliance_basis",
                                       "outside_actions"})
        self.assertEqual(set(SCHEMA["properties"]), {"our_party", "counterparty_label", "deal_summary", "money_flows",
                                                     "regulatory", "answers", "issues", "clause_sweep",
                                                     "confirm_questions", "checklist", "criteria_check"})

    def test_action_tags_split(self):
        from runtime.prototype.review import split_action

        main, fb, note = split_action("이용권을 계약 금액에 포함해 받는다. 양보안: 어려우면 6개월·자사 SNS 한정. "
                                      "상대방 사유: 이용 범위를 명확히 하고자 합니다.")
        self.assertEqual(main, "이용권을 계약 금액에 포함해 받는다.")
        self.assertEqual(fb, "어려우면 6개월·자사 SNS 한정.")
        self.assertEqual(note, "이용 범위를 명확히 하고자 합니다.")
        self.assertEqual(split_action("표지 없는 조치."), ("표지 없는 조치.", "", ""))


if __name__ == "__main__":
    unittest.main()
