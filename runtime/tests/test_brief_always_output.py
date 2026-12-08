"""검토의견서는 검증 통과 여부와 관계없이 항상 출력한다(2026-12-08 지시).

실측: 임대차계약 검토가 끝났는데 '검증 미통과' 로 검토의견서를 받지 못했다. 보류 상태(delivery_blocked)여도
검토의견서는 '법무 확인 전 초안' 안내를 붙여 내보내고, 서버 다운로드 경로도 409 로 막지 않는다.
"""
from __future__ import annotations

import io
import re
import unittest
import zipfile
from pathlib import Path

from runtime.review.business_brief import BriefItem, BusinessBrief
from runtime.review.delivery_docs import BRIEF_UNVERIFIED_NOTICE, brief_bytes


def _brief(blocked: bool) -> BusinessBrief:
    it = BriefItem(no="쟁점 1", kind="revision", title="임대인 면책 범위", level="필수", clauses=["제20조 제4항"],
                   current="임대인은 귀책사유 없음을 이유로 책임을 지지 않는다.", problem="면책이 넓다", action="범위를 줄인다")
    return BusinessBrief(title="계약 검토 결과 (사업팀 전달본)", verdict="조건부 진행 가능", conclusion=["결론."],
                         requests=[], revisions=[it], checks=[], general_checks=[], decisions=[], appendix=[],
                         pending=[], cards=[it], delivery_blocked=blocked,
                         delivery_block_reasons=["[내부] 제안만 있음·파일 미반영 S-3"] if blocked else [])


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return re.sub(r"<[^>]+>", "", z.read("word/document.xml").decode("utf-8"))


class BriefAlwaysOutputTest(unittest.TestCase):
    def test_blocked_brief_is_still_produced_with_notice(self) -> None:
        text = _docx_text(brief_bytes(_brief(True)))
        self.assertIn(BRIEF_UNVERIFIED_NOTICE, text)
        self.assertIn("임대인 면책 범위", text)
        # 내부 보류 사유는 사업팀 전달본에 싣지 않는다
        self.assertNotIn("파일 미반영", text)

    def test_unblocked_brief_has_no_notice(self) -> None:
        self.assertNotIn(BRIEF_UNVERIFIED_NOTICE, _docx_text(brief_bytes(_brief(False))))

    def test_blocked_brief_pdf_is_produced(self) -> None:
        self.assertTrue(brief_bytes(_brief(True), pdf=True).startswith(b"%PDF"))

    def test_server_has_no_brief_409(self) -> None:
        src = (Path(__file__).resolve().parents[1] / "api" / "server.py").read_text(encoding="utf-8")
        start = src.index('if _view == "brief":')
        end = src.index("doc_bytes = _builder(", start)
        self.assertNotIn("HTTPStatus.CONFLICT", src[start:end])
        self.assertIn('_meta_status.startswith("REVIEW_FAILED") and _view != "brief"', src)


class BriefShowsQuestionsAndAnswersTest(unittest.TestCase):
    """법무가 최종 검토할 때 아우리봇이 무엇을 물었고 사업부가 무엇을 답했는지 검토의견서에서 본다(2026-12-08)."""

    QUESTIONS = [
        {"question_id": "Q-1", "title": "임차 목적물을 누가 운영합니까?", "options": []},
        {"question_id": "Q-2", "title": "건물 등기부상 선순위 근저당을 확인하셨습니까?",
         "options": [{"value": "opt_1", "label": "확인함(선순위 없음)"}, {"value": "opt_2", "label": "아직 확인 전"}]},
        {"question_id": "Q-3", "title": "답하지 않은 질문", "options": []},
    ]
    ANSWERS = {"Q-1": "위탁업체가 운영합니다.", "Q-2": "opt_1", "free": "보증금은 3억 5천입니다."}

    def test_qa_record_in_order_with_option_labels(self) -> None:
        from runtime.review.business_brief import qa_record

        rec = qa_record(self.QUESTIONS, self.ANSWERS)
        self.assertEqual([r["question_id"] for r in rec], ["Q-1", "Q-2", "Q-3", "free"])
        self.assertEqual(rec[1]["answer"], "확인함(선순위 없음)")
        self.assertEqual(rec[2]["answer"], "")

    def test_brief_docx_shows_questions_and_answers(self) -> None:
        from runtime.review.business_brief import qa_record

        b = _brief(False)
        b.qa_record = qa_record(self.QUESTIONS, self.ANSWERS)
        text = _docx_text(brief_bytes(b))
        self.assertIn("사전 질문과 사업부 답변", text)
        self.assertIn("임차 목적물을 누가 운영합니까?", text)
        self.assertIn("위탁업체가 운영합니다.", text)
        self.assertIn("확인함(선순위 없음)", text)
        self.assertIn("(답변 없음)", text)
        self.assertIn("보증금은 3억 5천입니다.", text)
        # 보류된 전달본에도 그대로 실린다
        b.delivery_blocked = True
        self.assertIn("위탁업체가 운영합니다.", _docx_text(brief_bytes(b)))


if __name__ == "__main__":
    unittest.main()
