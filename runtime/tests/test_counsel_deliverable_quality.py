"""사내변호사 수준 전달물 회귀 — 2026-12-09 광고계약 비교 검토에서 드러난 결함.

1. 수정 문구에 작업 지시("※ 제2항 2문장은 다음과 같이 바꾼다: …")가 섞여 계약서에 그대로 들어감 → 나눠서 제자리에, 못 찾으면 넣지 않음
2. 새 조(제19조)가 서명란 뒤에 들어감 → 맺음말·날짜·서명란 앞
3. PDF 변환본에서 ①②가 "1", "2" 로 찍힘 → 왼쪽 여백 번호만 조마다 차례로 복원(표 행 번호는 그대로)
4. 상대방 절차 기한 제안값(24시간·3영업일)까지 [ ] 로 비워 요약("24시간")과 문구("[ ]영업일")가 어긋남
5. 실익·수용 가능성 표지를 나눠 검토의견서에 싣는다
6. 미확정 조건 이름에 따옴표 조각("광고주”는 [ ]영업일"), 요청 문장 중간 절단("팝업 →")
7. 엔진이 고른 유형(광고)을 문서 머리 계약유형으로 — 기존 분류기의 "라이선스" 대신
"""
from __future__ import annotations

import io
import re
import unittest
import zipfile

CONTRACT = (
    "광고 계약서\n"
    "제17조 (법규 준수)\n"
    "① 갑은 본 계약에 따른 콘텐츠 제작 및 광고 집행에 적용되는 표시·광고 관련 법규를 준수한다.\n"
    "제18조 (판매 수수료 및 정산)\n"
    "① 을은 전용 쿠폰으로 집계된 판매 실적에 대해 갑에 판매 수수료를 지급한다.\n"
    "② 수수료율은 5%로 한다. 수수료 산정 대상은 2026년 12월 7일부터 2027년 1월 7일까지 전용 쿠폰을 사용하여 "
    "주문(결제)이 완료된 상품(단, 2027년 2월 15일까지 취소·반품·환불되지 않은 건에 한함)으로 한다\n"
    "③ 판매 수수료는 기준 매출액의 5%로 계산한다. 취소·반품·환불된 주문은 정산 대상에서 제외한다.\n"
    "본 계약의 체결을 증명하기 위하여 본 계약서를 2부 작성하여 갑과 을이 각각 기명 날인 후 각 1부씩 보관한다.\n"
    "2026년 11월 18일\n"
    "“갑” “을”\n"
    "사업자등록번호: 000 사업자등록번호: 000\n"
)


def _issue(**kw):
    base = {"id": "I-05", "clause_path": "제18조 ③", "clause_title": "판매 수수료 및 정산", "quote": "취소·반품·환불된 주문은 정산 대상에서 제외한다.",
            "missing_clause": False, "title": "수수료 정산 기준 정리", "risk": "MEDIUM", "action_type": "필수수정",
            "current": "", "problem": "", "action": "기준을 정리한다.", "compliance_basis": "", "outside_actions": [],
            "rewrite": {"location": "제18조 ③ 마지막 문장", "target_text": "취소·반품·환불된 주문은 정산 대상에서 제외한다.",
                        "replacement_text": "정산 내역 확인 완료 시점까지 취소·반품·환불된 주문은 정산 대상에서 제외한다."}}
    base.update(kw)
    return base


def _out(issues):
    return {"our_party": {"label": "을", "role": "광고주", "basis_quote": ""}, "counterparty_label": "갑", "deal_summary": "",
            "money_flows": [], "regulatory": [], "answers": [], "issues": issues, "clause_sweep": [], "confirm_questions": [],
            "checklist": [], "criteria_check": []}


class InstructionLeakTest(unittest.TestCase):
    def test_instruction_split_into_its_own_edit(self) -> None:
        from runtime.prototype.review import to_review

        repl = ("정산 내역 확인 완료 시점까지 취소·반품·환불된 주문은 정산 대상에서 제외한다. ※ 제2항 2문장은 다음과 같이 바꾼다: "
                "수수료 산정 대상은 2026년 12월 7일부터 2027년 1월 7일까지 전용 쿠폰을 사용하여 주문(결제)이 완료된 상품 중 "
                "2027년 2월 15일까지 납품·설치·배송이 완료된 건으로 한다.")
        it = _issue()
        it["rewrite"] = {**it["rewrite"], "replacement_text": repl}
        pr = to_review(_out([it]), contract_text=CONTRACT)
        texts = [c["redline_instruction"]["replacement_text"] for c in pr.clause_results if c.get("redline_instruction")]
        self.assertEqual(len(texts), 2, pr.dropped)
        self.assertFalse(any("※" in t or "다음과 같이" in t for t in texts), texts)
        second = next(c for c in pr.clause_results if c["finding_id"] == "I-05b")
        self.assertIn("수수료 산정 대상은 2026년 12월 7일부터", second["redline_instruction"]["target_text"])
        self.assertIn("제18조", second["display_path"])
        self.assertIn("제2항", second["display_path"])

    def test_unplaceable_instruction_is_not_inserted(self) -> None:
        from runtime.prototype.review import to_review

        it = _issue()
        it["rewrite"] = {**it["rewrite"], "replacement_text": it["rewrite"]["replacement_text"]
                         + " ※ 별첨 3은 다음과 같이 바꾼다: 전혀 다른 내용의 별첨 표를 새로 만든다."}
        pr = to_review(_out([it]), contract_text=CONTRACT)
        for c in pr.clause_results:
            ri = c.get("redline_instruction") or {}
            self.assertNotIn("※", ri.get("replacement_text", ""))
        self.assertTrue(any("작업 지시" in d["why"] for d in pr.dropped), pr.dropped)

    def test_leftover_meta_marker_drops_wording_keeps_issue(self) -> None:
        from runtime.prototype.review import to_review

        it = _issue()
        it["rewrite"] = {**it["rewrite"], "replacement_text": "[수정] 취소 주문은 제외한다 → 정산 확인 시점 기준"}
        pr = to_review(_out([it]), contract_text=CONTRACT)
        self.assertEqual(len(pr.clause_results), 1)
        self.assertFalse(pr.clause_results[0]["has_rewrite_change"])


class NumberBlankingTest(unittest.TestCase):
    def test_procedural_deadlines_kept_commercial_terms_blanked(self) -> None:
        from runtime.prototype.review import blank_new_terms

        t, n = blank_new_terms("갑은 24시간 이내에 삭제하고, 을은 3영업일 이내에 회신하며, 갑은 14일 이내에 반환한다. "
                               "채권최고액은 보증금의 120%로 하고 2027년 2월 22일까지 취소된 건은 제외하며 이용기간은 6개월로 한다.",
                               CONTRACT)
        for kept in ("24시간", "3영업일", "14일"):
            self.assertIn(kept, t)
        for gone in ("120%", "22일", "6개월"):
            self.assertNotIn(gone, t)
        self.assertEqual(n, 3)

    def test_values_from_answers_or_memos_are_not_invented(self) -> None:
        from runtime.prototype.review import blank_new_terms

        t, n = blank_new_terms("리포트는 발행 후 2주를 기준으로 제공한다.", CONTRACT, allowed_text="메모: 2주 뒤 모든 수치 리포트")
        self.assertIn("2주", t)
        self.assertEqual(n, 0)

    def test_brief_action_uses_same_blanking_as_wording(self) -> None:
        from runtime.prototype.review import to_review

        it = _issue(action="채권최고액 130%로 정한다. 실익: 회수 보장. 수용 가능성: 보통 — 관행.")
        pr = to_review(_out([it]), contract_text=CONTRACT)
        self.assertNotIn("130%", pr.clause_results[0]["brief_action"])
        self.assertIn("회수 보장", pr.clause_results[0]["benefit"])
        self.assertTrue(pr.clause_results[0]["acceptance"].startswith("보통"))


class NewArticlePlacementTest(unittest.TestCase):
    def test_closing_and_signature_are_separate_paragraphs(self) -> None:
        from runtime.review.source_docx import _paragraphs

        paras = _paragraphs(CONTRACT)
        self.assertTrue(any(p.startswith("본 계약의 체결을 증명") for p in paras), paras)
        self.assertTrue(any(p.startswith("2026년 11월 18일") for p in paras), paras)
        third = next(p for p in paras if p.startswith("③"))
        self.assertNotIn("체결을 증명", third)

    def test_new_article_goes_before_closing(self) -> None:
        from runtime.review.docx_redline import build_redline_docx, docx_paragraph_texts
        from runtime.review.source_docx import build_docx_from_text

        src = build_docx_from_text(CONTRACT)
        cr = {"clause_id": "N1", "finding_id": "N1", "display_path": "제19조", "article_number": "18", "risk_tier": "MEDIUM",
              "original_text": "", "has_rewrite_change": True, "has_addition": True,
              "suggested_rewrite": "불가항력으로 광고 일부가 집행되지 못하면 미집행분 광고비를 반환한다.",
              "addition_text": "불가항력으로 광고 일부가 집행되지 못하면 미집행분 광고비를 반환한다.",
              "redline_instruction": {"edit_type": "new_clause", "edit_location": "제18조 뒤에 제19조 신설", "target_text": "",
                                      "replacement_text": "불가항력으로 광고 일부가 집행되지 못하면 미집행분 광고비를 반환한다."}}
        rep: list[dict] = []
        red, _clean = build_redline_docx(docx_bytes=src, original_clauses=[], clause_results=[cr], author="법무",
                                         date="2026-12-09T00:00:00Z", report=rep)
        acc = docx_paragraph_texts(red, mode="accept")
        i_new = next(i for i, p in enumerate(acc) if "미집행분 광고비를 반환" in p)
        i_close = next(i for i, p in enumerate(acc) if p.startswith("본 계약의 체결을 증명"))
        i_18_3 = next(i for i, p in enumerate(acc) if p.startswith("③ 판매 수수료"))
        self.assertLess(i_18_3, i_new)
        self.assertLess(i_new, i_close, acc)


class CircledNumberTest(unittest.TestCase):
    def test_margin_numbers_restored_per_article_table_rows_kept(self) -> None:
        from runtime.review.text_extract import _num_key, restore_circled_numbers

        text = ("제3조 (광고)\n1 “갑”은 콘텐츠를 제작·발행하고 브랜드관을 운영한다.\nNo 구 분 내 용\n"
                "1 광고주(브랜드) ㈜을회사\n2 광고 내용 브랜디드 콘텐츠\n2 “갑”은 제1항에 따라 아티클을 발행한다.\n"
                "제4조 (의무)\n1 “광고주”는 정보를 제공한다.\n2 부 작성하여 보관한다.")
        keys = {_num_key("“갑”은 콘텐츠를 제작·발행하고 브랜드관을 운영한다."), _num_key("“갑”은 제1항에 따라 아티클을 발행한다."),
                _num_key("“광고주”는 정보를 제공한다.")}
        out, n = restore_circled_numbers(text, keys)
        self.assertEqual(n, 3)
        self.assertIn("① “갑”은 콘텐츠", out)
        self.assertIn("② “갑”은 제1항에 따라", out)
        self.assertIn("1 광고주(브랜드)", out)
        self.assertIn("2 광고 내용", out)
        self.assertIn("① “광고주”는 정보", out)
        self.assertIn("2 부 작성하여", out)   # 키에 없는 줄(본문 줄바꿈)은 그대로


class BriefWordingTest(unittest.TestCase):
    def test_undecided_label_has_no_quote_fragments(self) -> None:
        from runtime.review.business_brief import undecided_terms

        labels = undecided_terms("“광고주”는 [ ]영업일 이내에 의견을 줄 수 있다.", contract_text="", answers_text="")
        self.assertTrue(labels)
        self.assertFalse(any(re.search(r"[“”\"]", x) for x in labels), labels)

    def test_request_clip_on_word_boundary(self) -> None:
        from runtime.review.business_brief import _clip

        s = "실무 협의로 반영 예정인 변경 사항(제5조 ⑦ 결과 리포트 시점, 제3조 ①·② 인스타그램 표기, 팝업 배너·GNB 메뉴 게시 기간)"
        c = _clip(s, 60)
        self.assertTrue(c.endswith("…"))
        self.assertLessEqual(len(c), 61)
        self.assertFalse(c.rstrip("…").endswith("→"))

    def test_value_line_rendered(self) -> None:
        from runtime.review.business_brief import BriefItem, _value_line

        rows: list = []
        _value_line(rows, BriefItem(no="쟁점 1", kind="수정", level="", title="t", clauses=[], current="", problem="",
                                    action="", benefit="광고비 반환 근거 확보.",
                                    acceptance="높음 — 구두 합의 내용."))
        self.assertEqual(rows[0][0], "m")
        self.assertIn("실익: 광고비 반환 근거 확보", rows[0][1])
        self.assertIn("수용 가능성: 높음", rows[0][1])


class BriefChecklistNoiseTest(unittest.TestCase):
    def test_procedural_deadline_and_week_equivalent_not_undecided(self) -> None:
        from runtime.review.business_brief import undecided_terms

        u = undecided_terms("발행 후 14일 이내에 리포트를 주고 3영업일 이내에 회신하며 총액은 500만원으로 한다. 2월 15일까지 정산한다.",
                            contract_text="2주 뒤 리포트", answers_text="")
        self.assertNotIn("14일", u)
        self.assertNotIn("3영업일", u)
        self.assertIn("500만원", u)

    def test_empty_and_meta_checks_dropped(self) -> None:
        from runtime.review.business_brief import _empty_check

        self.assertTrue(_empty_check("없음"))
        self.assertTrue(_empty_check("유형별 점검은 광고 게재·콘텐츠 제작 유형 기준으로 했다"))
        self.assertFalse(_empty_check("증정 제품 가액 확인"))


class CounselTypeLabelTest(unittest.TestCase):
    def test_letter_without_dot_is_stripped(self) -> None:
        from runtime.review.counsel_engine import counsel_type_label

        self.assertEqual(counsel_type_label([{"type": "K 광고 게재·콘텐츠 제작 (우리가 광고주)"}]), "광고 게재·콘텐츠 제작")

    def test_engine_type_replaces_legacy_label(self) -> None:
        from runtime.review.counsel_engine import _use_counsel_type

        meta = {"canonical_state": {"contract_type_label": "지식재산권 실시허락(라이선스) 계약"}}
        rows = [{"type": "K. 광고 게재·콘텐츠 제작(리뷰·인플루언서·배너·매체 집행, 우리가 광고주)", "item": "x"}] * 3 + \
               [{"type": "공통", "item": "y"}]
        _use_counsel_type(meta, rows)
        self.assertEqual(meta["canonical_state"]["contract_type_label"], "광고 게재·콘텐츠 제작 계약")
        self.assertIn("라이선스", meta["canonical_state"]["legacy_contract_type_label"])


class NotesReachPromptTest(unittest.TestCase):
    def test_margin_notes_in_prompt_and_cache_key(self) -> None:
        from runtime.prototype.review import cache_key, load_config, user_text

        t = user_text(contract_text=CONTRACT, entity="", review_focus="", answers={}, notes=["메모 포함[1]: 2주 뒤 리포트"])
        self.assertIn("[계약서에 달린 메모", t)
        self.assertIn("2주 뒤 리포트", t)
        cfg = load_config("anthropic")
        k1 = cache_key(cfg, contract_text=CONTRACT, images=[], entity="", review_focus="", answers={})
        k2 = cache_key(cfg, contract_text=CONTRACT, images=[], entity="", review_focus="", answers={}, notes=["x"])
        self.assertNotEqual(k1, k2)

    def test_engine_passes_notes_to_model_call(self) -> None:
        from runtime.review import counsel_engine as ce

        seen = {}

        def fake_call(**kw):
            seen.update(kw)
            return {"output": _out([]), "usd": 0, "seconds": 0}

        with ce.stage("first"):
            ce.review(contract_text=CONTRACT, entity="", review_focus="", answers={}, call=fake_call, notes=["상대방 메모"])
        self.assertEqual(seen.get("notes"), ["상대방 메모"])


if __name__ == "__main__":
    unittest.main()


class ShortHeadingTest(unittest.TestCase):
    def test_heading_without_parentheses_is_own_paragraph(self) -> None:
        from runtime.review.source_docx import _paragraphs

        paras = _paragraphs("제4조 용역업무의 수행\n위탁자가 위탁하는 용역은 다음과 같다.\n제5조에 따라 검수한다.")
        self.assertEqual(paras[0], "제4조 용역업무의 수행")
        self.assertTrue(paras[1].startswith("위탁자가"))
        self.assertNotIn("용역업무의 수행", paras[1])


class BareTypeLetterTest(unittest.TestCase):
    def test_bare_letter_maps_to_checklist_title(self) -> None:
        from runtime.review.counsel_engine import counsel_type_label

        self.assertEqual(counsel_type_label([{"type": "F"}]), "IT 용역·시스템 구축/운영")


class RepeatedSignatureBlockTest(unittest.TestCase):
    def test_fixed_signature_date_is_not_duplicate_sentence(self) -> None:
        from runtime.review.final_docx_check import check_docx

        sig = "2025 년 10 월 14 일 도급인 수급인 갑 주식회사 을 주식회사"
        orig = ["표지", sig, "제1조 (총칙)", "본문이다.", sig.replace("2025", "2023")]
        acc = ["표지", sig, "제1조 (총칙)", "본문이다.", sig]
        probs = check_docx(acc, orig, labels=[], live=[])
        self.assertFalse([p for p in probs if p["code"] == "DUP_SENTENCE"], probs)
        dup = check_docx(["제1조 (총칙)", "갑은 검수 완료일부터 30일 이내에 대금을 지급한다.", "갑은 검수 완료일부터 30일 이내에 대금을 지급한다."], ["제1조 (총칙)", "갑은 검수 완료일부터 30일 이내에 대금을 지급한다."], labels=[], live=[])
        self.assertTrue([p for p in dup if p["code"] == "DUP_SENTENCE"])
