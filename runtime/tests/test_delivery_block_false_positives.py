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
