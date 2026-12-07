"""출력 직전 품질 게이트(2026-12-02) — 여섯 가지 위반 각각이 전달본을 보류시키고, 정상 전달본은 통과하는지.

판정 규칙은 계약 유형·회사명과 무관해야 한다 — 시험 계약도 가상의 일반 문구로 만든다.
"""
from __future__ import annotations

import unittest

from runtime.review.business_brief import AppendixEdit, BriefItem, BusinessBrief, RequestAnswer
from runtime.review.delivery_docs import brief_delivery
from runtime.review.output_quality_gate import REQUEST_HOLD_ANSWER, apply_gate, contract_articles, is_genuine_blank, run_gate

CONTRACT = """용역 계약서

[가나 프로젝트]

주식회사 갑(이하 "갑")과 주식회사 을(이하 "을")은 다음과 같이 계약을 체결한다.

제1조 (목적) 이 계약은 갑이 을에게 위탁하는 용역의 조건을 정한다.
제2조 (대금) ① 갑은 을에게 용역대금 [      ]원을 지급한다.
② 대금은 검수 완료 후 30일 이내에 지급한다.
제 5 조의 2 (개인정보) 을은 위탁받은 개인정보를 안전하게 관리하여야 한다.
제6조 (해지) 갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다.
"""


def _item(no: str = "쟁점 1", **kw) -> BriefItem:
    base = dict(no=no, kind="수정", level="권장", title="대금 지급 시기", clauses=["제2조 제2항"],
                current="검수 완료 후 30일 이내 지급.", problem="지급이 늦어질 수 있다.", action="지급 기한을 줄입니다.")
    base.update(kw)
    return BriefItem(**base)


def _brief(**kw) -> BusinessBrief:
    base = dict(title="t", verdict="진행 가능", conclusion=["진행할 수 있습니다."], requests=[], revisions=[], checks=[],
                general_checks=[], decisions=[], appendix=[], pending=[], cards=[_item()])
    base.update(kw)
    return BusinessBrief(**base)


def _gate(b: BusinessBrief, **kw):
    return run_gate(b, contract_text=CONTRACT, ours=["갑"], theirs=["을"], **kw)


class CleanBriefTest(unittest.TestCase):
    def test_clean_brief_passes(self) -> None:
        e = AppendixEdit(no="쟁점 1 수정 문구", item_no="쟁점 1", location="제2조 제2항", mode="문장 교체",
                         current_text="대금은 검수 완료 후 30일 이내에 지급한다.",
                         new_text="대금은 검수 완료 후 30일 이내에 지급한다. 다만, 을은 검수 결과에 따라 재작업한다.")
        b = _brief(appendix=[e], requests=[RequestAnswer(index="1", request="대금 지급 조건이 적정한지",
                                                        answer="지급 시기는 통상 범위이나 검수 기준이 없어 보완이 필요합니다.")])
        res = _gate(b)
        self.assertTrue(res.passed, res.to_dict())
        self.assertIn("수정 방향 위반", res.checked)
        self.assertIn("조항 참조 오류", res.checked)


class RequestAnswerTest(unittest.TestCase):
    def test_law_name_only_answer_is_unanswered(self) -> None:
        b = _brief(requests=[RequestAnswer(index="1", request="표시광고법상 문제되는지 검토", answer="표시광고법.")])
        self.assertEqual(_gate(b).counts()["질문 미답변"], 1)

    def test_echo_and_empty_and_not_reflected(self) -> None:
        b = _brief(requests=[
            RequestAnswer(index="1", request="개인정보 처리위탁 여부 검토", answer="개인정보 처리위탁 여부."),
            RequestAnswer(index="2", request="해지 조항 검토", answer=""),
            RequestAnswer(index="3", request="위약금 검토", answer="위약금은 적정합니다.", status="미반영"),
        ])
        self.assertEqual(_gate(b).counts()["질문 미답변"], 3)

    def test_answer_linked_to_items_is_answered(self) -> None:
        b = _brief(requests=[RequestAnswer(index="1", request="표시광고법상 문제되는지", answer="", items=["쟁점 1"])])
        self.assertEqual(_gate(b).counts()["질문 미답변"], 0)


class QuoteTest(unittest.TestCase):
    def test_current_text_not_in_contract(self) -> None:
        e = AppendixEdit(no="n", item_no="쟁점 1", location="제2조 제2항", mode="문장 교체",
                         current_text="대금은 납품 즉시 전액 지급한다.", new_text="대금은 검수 후 지급한다.")
        self.assertEqual(_gate(_brief(appendix=[e])).counts()["원문에 없는 인용"], 1)

    def test_whitespace_and_ellipsis_tolerated(self) -> None:
        e = AppendixEdit(no="n", item_no="쟁점 1", location="제2조 제2항", mode="문장 교체",
                         current_text="대금은  검수 완료 후 …  30일 이내에 지급한다", new_text="대금은 검수 완료 후 20일 이내에 지급한다.")
        self.assertEqual(_gate(_brief(appendix=[e])).counts()["원문에 없는 인용"], 0)

    def test_quoted_span_in_current(self) -> None:
        b = _brief(cards=[_item(current="원문은 “을은 모든 손해를 무제한 배상한다”고 정한다.")])
        self.assertEqual(_gate(b).counts()["원문에 없는 인용"], 1)

    def test_condensed_quote_of_contract_words_ok(self) -> None:
        b = _brief(cards=[_item(current="원문은 “갑은 을이 위반한 경우 해지”할 수 있게 정한다.")])
        self.assertEqual(_gate(b).counts()["원문에 없는 인용"], 0)

    def test_page_marks_ignored(self) -> None:
        text = CONTRACT.replace("② 대금은 검수 완료 후", "② 대금은 검수\n페이지 2 / 5\n\n[페이지 3]\n완료 후")
        e = AppendixEdit(no="n", item_no="쟁점 1", location="제2조 제2항", mode="문장 교체",
                         current_text="대금은 검수 완료 후 30일 이내에 지급한다.", new_text="대금은 검수 완료 후 20일 이내에 지급한다.")
        res = run_gate(_brief(appendix=[e]), contract_text=text, ours=["갑"], theirs=["을"])
        self.assertEqual(res.counts()["원문에 없는 인용"], 0)


class BlankTest(unittest.TestCase):
    def test_genuine_blank_rules(self) -> None:
        for t in ("[      ]", "[ ]", "____", "[금액]", "[ 일자 ]", "[○○]", "[000]", "[대표자 성명]", "(     )",
                  "[대표자 성명 입력]", "[DATE (to be inserted by the Buyer)]", "[Alpha Project]"):
            self.assertTrue(is_genuine_blank(t), t)
        # 글자로 채워진 국문 괄호 — 제목·명칭·서식 참조·삭제 표시는 공란이 아니다
        for t in ("[가나 프로젝트]", "[신제품 출시 캠페인]", "[별지 제1호 서식]", "[전부삭제함]"):
            self.assertFalse(is_genuine_blank(t), t)

    def test_title_bracket_called_blank_is_flagged(self) -> None:
        d = _item(no="", kind="결정", level="결정", title="기재 사항", clauses=["전문"],
                  action="기재 사항(전문 공란 '[가나 프로젝트]')을 상대방과 확정합니다 — 아직 정해지지 않았습니다.")
        b = _brief(decisions=[d])
        self.assertEqual(_gate(b).counts()["가짜 공란"], 1)

    def test_real_blank_not_flagged(self) -> None:
        d = _item(no="", kind="결정", level="결정", title="용역대금", clauses=["제2조 제1항"],
                  action="용역대금(제2조 제1항 공란 '[      ]')을 상대방과 확정합니다.")
        self.assertEqual(_gate(_brief(decisions=[d])).counts()["가짜 공란"], 0)

    def test_filled_bracket_never_becomes_blank_decision(self) -> None:
        # 브랜드·제품명이 든 대괄호는 공란 탐지에서도, 이미 저장된 결과로 전달본을 만들 때도 공란이 아니다(2026-12-02)
        from runtime.review.business_brief import build_business_brief
        from runtime.review.output_quality_gate import is_blank_or_choice
        from runtime.review.redline_integrity import blank_terms

        for filled in ("[가나브랜드]", "[다라 프로젝트]"):
            self.assertFalse(is_blank_or_choice(filled))
        for blank in ("[  ]", "[제품명]", "[계약금액]", "[독점/비독점]", "[대표자 성명 입력]", "[Company Name]"):
            self.assertTrue(is_blank_or_choice(blank), blank)
        text = "제1조 (목적) 본 계약은 [가나브랜드] 매장 운영에 관한 것이다.\n제2조 (대금) 대금은 금 [      ]원으로 한다."
        self.assertEqual([r["blank"] for r in blank_terms(text) if "가나브랜드" in r.get("blank", "")], [])
        stale = [{"label": "기재 사항", "path": "제1조", "blank": "[가나브랜드]"},
                 {"label": "대금", "path": "제2조", "blank": "[      ]"}]
        b = build_business_brief(clause_results=[], high_issues=[], medium_issues=[], clauses=[], contract_text=text,
                                 commercial_terms=stale)
        self.assertEqual(_gate(b).counts()["가짜 공란"], 0)
        self.assertTrue(any("[      ]" in d.action for d in b.decisions))


class ReferenceTest(unittest.TestCase):
    def test_articles_read_from_text_including_sub_article(self) -> None:
        self.assertEqual(contract_articles(CONTRACT), {"1", "2", "5-2", "6"})

    def test_missing_article_flagged_law_citation_ignored(self) -> None:
        b = _brief(cards=[_item(clauses=["제5조"], problem="개인정보 보호법 제26조에 따라 수탁자 감독 의무가 있다.")])
        res = _gate(b)
        self.assertEqual(res.counts()["조항 참조 오류"], 1, res.to_dict())

    def test_sub_article_reference_ok(self) -> None:
        b = _brief(cards=[_item(clauses=["제5조의2"]), _item(no="쟁점 2", clauses=["제 5 조의 2"])])
        self.assertEqual(_gate(b).counts()["조항 참조 오류"], 0)

    def test_new_article_created_by_edit_ok(self) -> None:
        e = AppendixEdit(no="n", item_no="쟁점 1", location="제7조 신설", mode="항 신설", current_text="",
                         new_text="제7조 (비밀유지) 각 당사자는 상대방의 비밀을 유지한다.")
        b = _brief(appendix=[e], cards=[_item(clauses=["제7조"])])
        self.assertEqual(_gate(b).counts()["조항 참조 오류"], 0)


class DirectionTest(unittest.TestCase):
    def test_restricting_our_termination_right_flagged(self) -> None:
        e = AppendixEdit(no="n", item_no="쟁점 1", location="제6조", mode="문장 교체",
                         current_text="갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다.",
                         new_text="갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다. 다만 갑은 을의 사전 서면 동의가 있는 경우에 한하여 해지할 수 있다.")
        self.assertEqual(_gate(_brief(appendix=[e])).counts()["수정 방향 위반"], 1)

    def test_skipped_without_labels(self) -> None:
        res = run_gate(_brief(), contract_text=CONTRACT)
        self.assertNotIn("수정 방향 위반", res.checked)


class ToolMessageTest(unittest.TestCase):
    def test_internal_codes_flagged(self) -> None:
        # 렌더링(_clean)이 지우는 내부 코드는 본문에 남지 않는다 — 게이트는 그 정리를 빠져나간 도구 문구를 잡는다.
        b = _brief(cards=[_item(action="변경추적본에 자동으로 넣지 못한 문장은 Word 재생성 후 확인합니다.")])
        self.assertEqual(_gate(b).counts()["도구 메시지 노출"], 1)
        clean = _brief(cards=[_item(problem="REVIEW_FAILED_X 상태.")])
        self.assertEqual(_gate(clean).counts()["도구 메시지 노출"], 0)


class BlockingTest(unittest.TestCase):
    def test_violation_holds_only_that_request_and_reports_to_legal(self) -> None:
        # 2026-12-07: 답 못 한 요청 하나로 전달본 전체를 막지 않는다 — 그 요청만 '법무 확인 뒤 따로' 로 바꾸고 법무에게 알린다
        b = _brief(requests=[RequestAnswer(index="1", request="표시광고법상 문제되는지 검토", answer="표시광고법.")])
        apply_gate(b, contract_text=CONTRACT, ours=["갑"], theirs=["을"])
        self.assertFalse(b.delivery_blocked)
        self.assertEqual(b.requests[0].answer, REQUEST_HOLD_ANSWER)
        held = b.quality_gate["held"]
        self.assertTrue(any(v["category"] == "질문 미답변" for v in held))
        self.assertTrue(b.quality_gate["passed"])

    def test_clean_brief_not_blocked(self) -> None:
        b = _brief()
        apply_gate(b, contract_text=CONTRACT, ours=["갑"], theirs=["을"])
        self.assertFalse(b.delivery_blocked)
        self.assertTrue(b.quality_gate["passed"])


if __name__ == "__main__":
    unittest.main()


def test_reference_check_skips_absent_article_notes_and_law_carryover():
    """2026-12-04 실측: 정상 지적이 '조항 참조 오류'로 잡혀 사업팀 전달이 보류됐다."""
    from runtime.review.output_quality_gate import _refs

    # 조가 빠졌다는 지적은 없는 조를 가리킨 오류가 아니다
    assert _refs("계약 전반(제10조~제15조 누락)") == []
    assert _refs("제12조가 없어 해지 절차가 비어 있습니다") == []
    # 같은 문장의 법령 조문은 계약 조항 참조가 아니다
    assert _refs("대리점법 제9조 불이익 제공으로 볼 수 있고, 신고 뒤 행사하면 제12조 보복조치가 됩니다") == []
    # 그러나 계약 조항을 가리키면 여전히 검사한다
    assert [k for k, _ in _refs("대리점법 제9조 위반 소지가 있어 본 계약 제12조를 고칩니다")] == ["12"]
    assert [k for k, _ in _refs("제12조 제2항을 수정합니다.")] == ["12"]
    assert [k for k, _ in _refs("대리점법 제9조 위반입니다. 제12조를 고칩니다.")] == ["12"]
    # 빠진 조를 늘어놓은 목록
    assert _refs("누락 조항(제2조~제4조, 제6조~제9조, 제11조, 제13조~제14조)") == []
    # 목록이 닫힌 뒤의 참조는 검사한다
    assert [k for k, _ in _refs("누락 조항(제2조) 외에 제13조를 고칩니다")] == ["13"]
    # 국제협약 약칭 뒤 조문("CISG 제36조")도 법령 인용이다
    assert _refs("위험 이전 시 존재한 부적합만 매도인 책임이다(CISG 제36조).") == []
