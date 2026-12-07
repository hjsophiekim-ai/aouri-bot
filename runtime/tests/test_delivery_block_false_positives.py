"""사업팀 전달본(검토의견서) 다운로드가 잘못 막히던 원인 4가지(2026-12-04 실측 — 일룸 온라인 광고대행 계약).

1. 사내변호사 엔진 결과에 조 번호(article_number)가 없어, 기존 조 안에 넣는 문장의 "제1항" 이 '참조 불명확' 으로 보류됐다.
2. LOW(정리 사항) 수정 문구는 설계상 변경추적본에 넣지 않는데, 검토의견서가 이를 '파일 미반영' 으로 보고 전달본을 막았다.
3. 원문 인용이 없는 신설(계약에 없는 조항) 수정안이 변경추적본 생성 대상에서 통째로 빠졌다.
4. 우리가 지키는 지급 '기한' 이 빠지는 교체를 '우리 보호 축소' 로 보고 보류했다.
"""
from __future__ import annotations

import unittest

from runtime.review.clause_index import build_clause_index
from runtime.review.revision_set_check import _protective_loss, check_revision_set
from runtime.review.verification_gate import live_edits

CONTRACT = """제5조(광고비 지급)
① ‘광고주’는 광고비를 선금으로 지급한다.
② ‘광고주’는 위 지급방식(기한)에 따라 마크업을 ‘대행사’에게 현금 지급한다.
제12조(계약 해지)
① 다음 각 호의 사유가 발생하면 ‘광고주’는 계약을 해지할 수 있다.
1. ‘대행사’가 파산한 경우
② 해지는 서면으로 통지한다.
"""


def _insert_cr(**kw):
    ri = {"edit_type": "insert_after", "target_text": "", "edit_location": "제12조 제1항 뒤 신설 항",
          "replacement_text": "‘대행사’에게 제1항 각 호의 사유가 발생한 경우 ‘광고주’는 선금 잔액의 반환을 청구할 수 있다."}
    cr = {"clause_id": "I-01", "display_path": "제12조 제1항", "risk_tier": "HIGH", "original_text": "",
          "has_rewrite_change": True, "redline_instruction": ri}
    cr.update(kw)
    return cr


class DeliveryBlockFalsePositiveTest(unittest.TestCase):
    def test_bare_paragraph_ref_in_existing_article_is_not_unclear(self):
        cr = _insert_cr()   # article_number 없음 — 위치 표기에서 제12조를 읽어야 한다
        rep = check_revision_set([cr], clause_index=build_clause_index(CONTRACT, None), contract_text=CONTRACT)
        self.assertFalse(cr["redline_instruction"].get("held"), rep.get("held"))
        self.assertFalse(rep.get("reference_errors"))

    def test_counsel_result_carries_article_number(self):
        from runtime.prototype.review import _article_of

        self.assertEqual(_article_of("제12조 제1항"), "12")
        self.assertIsNone(_article_of("서명란 우리 회사"))

    def test_insert_without_quote_is_a_live_edit(self):
        # 원문 인용이 없는 신설도 변경추적본·검증 대상이다
        self.assertEqual(len(live_edits([_insert_cr()])), 1)
        # 교체인데 원문이 없으면 여전히 대상이 아니다
        repl = _insert_cr()
        repl["redline_instruction"] = {"edit_type": "replace", "target_text": "", "replacement_text": "x" * 20}
        self.assertEqual(live_edits([repl]), [])

    def test_our_own_deadline_is_not_our_protection(self):
        target = "‘광고주’는 위 지급방식(기한)에 따라 마크업을 ‘대행사’에게 현금 지급하며"
        new = "마크업은 광고비에 포함하여 지급하고, ‘광고주’는 별도로 마크업을 중복하여 지급하지 아니하며"
        self.assertEqual(_protective_loss(target, new, ["광고주(㈜일룸)"]), [])
        # 상대방이 지키는 기한은 여전히 우리 보호다
        theirs = "‘대행사’는 정산서를 매월 5일 이내에 제출하며 기한을 넘기면 지체상금을 낸다"
        self.assertIn("기한", _protective_loss(theirs, "‘대행사’는 정산서를 제출한다", ["광고주"]))


if __name__ == "__main__":
    unittest.main()


class LocationLabelMismatchTest(unittest.TestCase):
    """2026-12-07 매거진C 협업 계약: 위치 표기 "제2조 일정표 / 제6조 ②" 의 첫 조(제2조)만 보고, 고칠 문장이 실제로 있는
    제6조 제2항과 다르다며 전달본을 막았다. 고칠 문장을 원문에서 찾았으면 그 조항으로 바로잡고 막지 않는다."""

    def _brief(self, location: str):
        from runtime.review.business_brief import STATUS_PENDING, build_business_brief

        clauses = [{"display_path": "제2조", "article_number": "2", "text": "제2조(일정) 시안은 별도로 합의한다."},
                   {"display_path": "제6조 제2항", "article_number": "6", "paragraph_number": "2",
                    "text": "② 제작비는 A가 청구하면 B는 14일 이내에 지급한다."}]
        cr = {"clause_id": "I-7", "finding_id": "I-7", "display_path": location, "risk_tier": "MEDIUM",
              "issue_title": "제작비 청구 시점이 정해지지 않음", "has_rewrite_change": True,
              "original_text": "제작비는 A가 청구하면 B는 14일 이내에 지급한다.",
              "redline_instruction": {"edit_type": "replace", "edit_location": location,
                                      "target_text": "제작비는 A가 청구하면 B는 14일 이내에 지급한다.",
                                      "replacement_text": "제작비는 A가 최종 지면을 확정한 뒤 청구하면 B는 14일 이내에 지급한다."}}
        brief = build_business_brief(clause_results=[cr], high_issues=[], medium_issues=[cr], clauses=clauses,
                                     contract_text="\n".join(c["text"] for c in clauses))
        return brief, STATUS_PENDING

    def test_multi_article_label_is_not_a_block(self):
        brief, pending = self._brief("제2조 일정표 / 제6조 ②")
        self.assertFalse([it for it in brief.revisions + brief.checks if it.status == pending])
        self.assertFalse(brief.delivery_blocked, brief.delivery_block_reasons)
        self.assertTrue(any(e.location.startswith("제6조") for e in brief.appendix))

    def test_wrong_article_label_is_relocated_not_blocked(self):
        brief, pending = self._brief("제2조")
        self.assertFalse(brief.delivery_blocked, brief.delivery_block_reasons)
        self.assertTrue(any(e.location == "제6조 제2항" for e in brief.appendix))


class GlossInsideQuoteTest(unittest.TestCase):
    """2026-12-07 리뷰 매체 광고 계약: 쟁점 현재 문구의 원문 인용('전대로') 안에 법률용어 설명 괄호가 끼어들어
    "[출력 품질 게이트] 원문에 없는 인용 — 쟁점 10: … '전대(빌린 공간을 다시 남에게 빌려주는 것)로'" 로 전달본이 보류됐다."""

    CONTRACT = "제8조 ② 단 콘텐츠 게재를 전대로 광고주가 허락한 자료의 경우에는 예외로 한다."

    def _item(self, current: str):
        from runtime.review.business_brief import BriefItem

        return BriefItem(no="쟁점 10", kind="revision", title="오탈자 정리", level="권장", clauses=["제8조 제2항"], current=current,
                         problem="표기 오류", action="정리한다")

    def test_gloss_not_inserted_inside_quote(self):
        from runtime.review.business_brief import _gloss_apply

        it = self._item("제8조 제2항은 '단 콘텐츠 게재를 전대로 광고주가 허락한' 이라고 적고 있다.")
        _gloss_apply([], [it])
        self.assertIn("'단 콘텐츠 게재를 전대로 광고주가 허락한'", it.current)

    def test_gloss_outside_quote_still_added(self):
        from runtime.review.business_brief import _gloss_apply

        it = self._item("임차인은 전대할 수 없다.")
        _gloss_apply([], [it])
        self.assertIn("전대(빌린 공간을 다시 남에게 빌려주는 것)", it.current)

    def test_gate_ignores_gloss_inside_quote(self):
        from types import SimpleNamespace

        from runtime.review.output_quality_gate import check_quotes

        brief = SimpleNamespace(appendix=[], cards=[self._item(
            "제8조 제2항의 ‘전대(빌린 공간을 다시 남에게 빌려주는 것)로’ 는 ‘전제로’ 의 오기다.")])
        self.assertEqual(check_quotes(brief, self.CONTRACT), [])


class PresentationIssuesNeverBlockTest(unittest.TestCase):
    """설명 문장의 표기 문제(원문과 다른 인용·내부 코드 문구)는 고쳐서 내보내고, 수정 문구 자체의 결함만 보류한다(2026-12-07)."""

    CONTRACT = "제8조 ② 단 콘텐츠 게재를 전대로 광고주가 허락한 자료의 경우에는 예외로 한다."

    def _brief(self, current: str, appendix=None):
        from runtime.review.business_brief import BriefItem

        it = BriefItem(no="쟁점 1", kind="revision", title="오탈자 정리", level="권장", clauses=["제8조 제2항"],
                       current=current, problem="표기 오류", action="정리한다")
        from runtime.review.business_brief import BusinessBrief

        return BusinessBrief(title="t", verdict="조건부 진행 가능", conclusion=["결론."], requests=[], revisions=[it],
                             checks=[], general_checks=[], decisions=[], appendix=appendix or [], pending=[], cards=[it])

    def test_misquote_in_explanation_is_unquoted_not_blocked(self):
        from runtime.review.output_quality_gate import apply_gate

        b = self._brief("원문은 ‘콘텐츠 게재를 지금 바로 전제 없이 허락한’ 이라고 적었다.")
        res = apply_gate(b, contract_text=self.CONTRACT)
        self.assertFalse(b.delivery_blocked, b.delivery_block_reasons)
        self.assertNotIn("‘", b.cards[0].current)
        self.assertTrue(res.repaired)

    def test_internal_code_is_stripped_not_blocked(self):
        from runtime.review.output_quality_gate import apply_gate

        b = self._brief("현재 문구를 그대로 둔다. REVIEW_FAILED_FAKE_QUOTE")
        apply_gate(b, contract_text=self.CONTRACT)
        self.assertFalse(b.delivery_blocked, b.delivery_block_reasons)
        from runtime.review.business_brief import brief_text

        self.assertNotIn("REVIEW_FAILED", brief_text(b))

    def test_bad_edit_holds_only_that_issue_not_whole_brief(self):
        """수정 문구 자체의 결함(고칠 문장이 원문에 없음)도 그 쟁점의 문구만 거두고 전달본은 내보낸다(2026-12-07)."""
        from runtime.review.business_brief import (HOLD_NOTE, AppendixEdit, BriefItem, BusinessBrief, STATUS_PENDING,
                                                   brief_text)
        from runtime.review.output_quality_gate import apply_gate

        contract = ("제8조 (게재) ② 단 콘텐츠 게재를 전대로 광고주가 허락한 자료의 경우에는 예외로 한다.\n"
                    "제9조 (대금) 대금은 월말에 지급한다.")
        bad = BriefItem(no="쟁점 1", kind="revision", title="예외 정리", level="권장", clauses=["제8조 제2항"],
                        current="설명.", problem="문제.", action="별첨 문구로 수정을 요청합니다.",
                        recommendation="예외 범위를 서면 허락한 자료로 좁혀 달라고 요청합니다.")
        good = BriefItem(no="쟁점 2", kind="revision", title="지급일", level="권장", clauses=["제9조"],
                         current="설명.", problem="문제.", action="지급일을 정합니다.")
        e1 = AppendixEdit(no="쟁점 1 수정 문구", item_no="쟁점 1", location="제8조 제2항", mode="문장 교체",
                          current_text="계약서 어디에도 없는 문장을 바꾼다고 한다", new_text="바뀐 문장이다.")
        e2 = AppendixEdit(no="쟁점 2 수정 문구", item_no="쟁점 2", location="제9조", mode="문장 교체",
                          current_text="대금은 월말에 지급한다", new_text="대금은 다음 달 10일까지 지급한다.")
        for e, it in ((e1, bad), (e2, good)):
            setattr(e, "_item", it)
            it.edits.append(e)
        b = BusinessBrief(title="t", verdict="조건부 진행 가능", conclusion=["결론."], requests=[], revisions=[bad, good],
                          checks=[], general_checks=[], decisions=[], appendix=[e1, e2], pending=[], cards=[bad, good])
        apply_gate(b, contract_text=contract)
        self.assertFalse(b.delivery_blocked, b.delivery_block_reasons)
        self.assertEqual(bad.status, STATUS_PENDING)
        self.assertEqual([e.no for e in b.appendix], ["쟁점 2 수정 문구"])   # 멀쩡한 쟁점의 문구는 그대로 나간다
        t = brief_text(b)
        self.assertIn(HOLD_NOTE, t)
        self.assertNotIn("바뀐 문장이다", t)
        self.assertIn("다음 달 10일", t)
        self.assertNotIn("별첨 문구로", bad.action)   # 거둔 문구를 가리키는 조치 문장도 바꾼다
        self.assertTrue(b.held_items and b.quality_gate["held"])

    def test_unanswered_request_holds_only_that_answer(self):
        from runtime.review.business_brief import RequestAnswer
        from runtime.review.output_quality_gate import REQUEST_HOLD_ANSWER, apply_gate

        b = self._brief("설명.")
        b.requests = [RequestAnswer(index="1", request="제8조 지정 검토", answer="")]
        apply_gate(b, contract_text=self.CONTRACT)
        self.assertFalse(b.delivery_blocked, b.delivery_block_reasons)
        self.assertEqual(b.requests[0].answer, REQUEST_HOLD_ANSWER)
