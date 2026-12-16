"""유통 입점(매입거래) 계약 비교 검토 회귀 — 2026-12-09.

1. PDF 로 받은 계약서: 원본 PDF 쪽을 그대로 두고 삭제(취소선)·추가(^)·메모(말풍선)를 표시한 PDF 를 만든다
2. PDF 변환 DOCX 를 원본 모양(가운데 제목·굵은 조 제목·내어쓰기·쪽 크기)에 맞춘다, "제1조 [목적]" 대괄호 제목도 분리
3. PDF 줄바꿈이 낱말 안에 남긴 공백("소 유권")때문에 핵심 수정 문장을 못 찾아 보류되던 문제 → 공백 무시 대조, 원문 띄어쓰기 유지
4. 자동연장 삭제(확정 기간) 수정이 '기존 보호 문구(해지)가 사라짐' 으로 보류되던 문제
5. 메모 머리 조항 표시가 실제 고친 자리와 다르던 문제("제8조의2 ⑤ / 제8조의3 ① / 제9조 ③")
6. 검토의견서 잡음: '□ 수정 불필요', '[유형별 필수 조항] 정의·예외', '기재 사항(서명란)', 낮음 항목이 필수 확정 사항에,
   쟁점 제목과 다른 조의 위험 문장
7. 유형 체크리스트에 대형 유통업체 납품·입점(거래 형태 판정 — 직매입/특약매입)
"""
from __future__ import annotations

import io
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
FONT = Path(r"C:\Windows\Fonts\malgun.ttf")


def _para(text: str) -> ET.Element:
    return ET.fromstring(f'<w:p xmlns:w="{W_NS}"><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')


def _para_text(p: ET.Element) -> tuple[str, str]:
    """(변경 전, 변경 후) 글자."""
    keep, new = [], []

    def walk(el: ET.Element, inserted: bool) -> None:
        for ch in el:
            if ch.tag == f"{W}ins":
                walk(ch, True)
            elif ch.tag == f"{W}t":
                new.append(ch.text or "")
                if not inserted:
                    keep.append(ch.text or "")
            elif ch.tag == f"{W}delText":
                keep.append(ch.text or "")
            else:
                walk(ch, inserted)

    walk(p, False)
    return "".join(keep), "".join(new)


def _redline_docx(paras_xml: str, comments: dict[str, str]) -> bytes:
    doc = (f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W_NS}"><w:body>{paras_xml}</w:body></w:document>')
    com = "".join(f'<w:comment w:id="{i}" w:author="법무"><w:p><w:r><w:t>{t}</w:t></w:r></w:p></w:comment>' for i, t in comments.items())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", doc)
        z.writestr("word/comments.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:comments xmlns:w="{W_NS}">{com}</w:comments>')
    return buf.getvalue()


def _pdf(lines: list[tuple[float, float, str, float]]) -> bytes:
    import fitz

    d = fitz.open()
    pg = d.new_page(width=595, height=842)
    pg.insert_font(fontname="k", fontfile=str(FONT))
    for x, y, t, size in lines:
        pg.insert_text((x, y), t, fontname="k", fontsize=size)
    return d.tobytes()


class SpaceInsensitiveMatchTest(unittest.TestCase):
    def test_mid_word_line_break_space_is_found(self):
        from runtime.review.docx_splice import find_in_paragraph

        p = _para("다만, 상품정보 등의 저작권 및 소 유권은 상대방에 이전되지 않는다.")
        hits = find_in_paragraph(p, "저작권 및 소유권은 상대방에 이전되지 않는다.")
        self.assertEqual(len(hits), 1)

    def test_respace_keeps_original_spacing_for_unchanged_words(self):
        from runtime.review.docx_splice import respace

        out = respace("저작권 및 소 유권은 이전되지 않는다.", "저작권 및 소유권은 어떠한 경우에도 이전되지 않는다.")
        self.assertEqual(out, "저작권 및 소 유권은 어떠한 경우에도 이전되지 않는다.")

    def test_splice_marks_only_the_real_change(self):
        from runtime.review.docx_splice import find_in_paragraph, splice_tracked

        p = _para("입점사는 이미지 실추 등 유 무형의 손해를 배상하여야 한다.")
        (s, e), = find_in_paragraph(p, "이미지 실추 등 유무형의 손해를 배상하여야 한다.")
        ids = iter(range(1, 100))
        splice_tracked(p, s, e, "입증된 실제 손해를 배상하여야 한다.", next_id=lambda: next(ids), author="법무", date="2026-12-09T00:00:00Z")
        before, after = _para_text(p)
        self.assertEqual(before, "입점사는 이미지 실추 등 유 무형의 손해를 배상하여야 한다.")
        self.assertEqual(after, "입점사는 입증된 실제 손해를 배상하여야 한다.")
        dels = "".join(t.text or "" for t in p.iter(f"{W}delText"))
        self.assertNotIn("배상하여야", dels)   # 바뀌지 않은 끝말은 지우지 않는다

    def test_final_check_ignores_pdf_spacing(self):
        from runtime.review.final_docx_check import check_docx

        original = ["제10조 [권리]", "② 상품정보 등의 저작권 및 소 유권은 상대방에 이전되지 않는다."]
        accepted = ["제10조 [권리]", "② 상품정보 등의 저작권 및 소 유권은 어떠한 경우에도 상대방에 이전되지 않는다."]
        cr = {"clause_id": "I-07", "display_path": "제10조 ②", "risk_tier": "MEDIUM", "has_rewrite_change": True,
              "suggested_rewrite": "상품정보 등의 저작권 및 소유권은 어떠한 경우에도 상대방에 이전되지 않는다.",
              "redline_instruction": {"target_text": "상품정보 등의 저작권 및 소유권은 상대방에 이전되지 않는다.",
                                      "replacement_text": "상품정보 등의 저작권 및 소유권은 어떠한 경우에도 상대방에 이전되지 않는다."}}
        probs = check_docx(accepted, original, labels=["갑", "을"], live=[cr])
        self.assertEqual([p for p in probs if p["code"] == "NOT_IN_DOCX"], [])


class RenewalRewriteTest(unittest.TestCase):
    TARGET = ("계약기간은 시행일로부터 위 시행일이 속한 반기의 말일까지로 정하며, 계약기간만료 30일 전까지 어느 일방의 해지 통보가 "
              "없는 경우 동일한 조건으로 다음 반기의 말일까지 반복하여 자동 연장된다.")
    REPL = "계약기간은 시행일로부터 2026. 12. 27.까지로 하며, 본 계약은 자동 연장되지 아니한다."

    def test_fixed_term_rewrite_is_not_protection_loss(self):
        from runtime.review.revision_set_check import _protective_loss, _renewal_rewrite

        self.assertTrue(_renewal_rewrite(self.TARGET, self.REPL))
        self.assertEqual(_protective_loss(self.TARGET, self.REPL), [])

    def test_other_termination_loss_still_held(self):
        from runtime.review.revision_set_check import _protective_loss, _renewal_rewrite

        t = "을은 갑이 대금을 연체하면 본 계약을 해지할 수 있다."
        r = "을은 갑이 대금을 2회 이상 연체하면 협의한다."
        self.assertFalse(_renewal_rewrite(t, r))
        self.assertIn("해지", _protective_loss(t, r))


class MemoPathTest(unittest.TestCase):
    def test_bundled_display_uses_edit_location(self):
        from runtime.review.docx_redline import memo_path

        cr = {"display_path": "제8조의2 ⑤ / 제8조의3 ① / 제9조 ③", "redline_instruction": {"edit_location": "제8조의2 ⑤"}}
        self.assertEqual(memo_path(cr), "제8조의2 ⑤")
        cr = {"display_path": "제18조 ② / 제7조 ⑤", "redline_instruction": {"edit_location": "제18조 ② (기존 문장 교체)"}}
        self.assertEqual(memo_path(cr), "제18조 ②")

    def test_single_display_kept(self):
        from runtime.review.docx_redline import memo_path

        cr = {"display_path": "제15조 ① 8호", "redline_instruction": {"edit_location": "제15조 전문"}}
        self.assertEqual(memo_path(cr), "제15조 ① 8호")


@unittest.skipUnless(FONT.exists(), "한글 TTF 필요")
class PdfRedlineTest(unittest.TestCase):
    def setUp(self):
        self.pdf = _pdf([
            (230, 80, "물품 매입거래 계약서", 16),
            (70, 120, "제1조 [목적]", 10),
            (70, 140, "본 계약은 갑과 을 사이의 상품 매입거래에 관한 기본 사항을 정한다.", 10),
            (70, 170, "제2조 [손해배상]", 10),
            (70, 190, "① 을은 이미지 실추 등 갑에게 발생한 유무형의 손해를 배상하여야 한다.", 10),
            (70, 210, "② 갑의 과실로 손망실이 발생하면 소비자 판매가격의 50%로 배상한다.", 10),
        ])
        body = (
            '<w:p><w:r><w:t>물품 매입거래 계약서</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>제2조 [손해배상]</w:t></w:r></w:p>'
            '<w:p><w:commentRangeStart w:id="0"/><w:r><w:t xml:space="preserve">① 을은 </w:t></w:r>'
            '<w:del w:id="1" w:author="a"><w:r><w:delText>이미지 실추 등 갑에게 발생한 유무형의</w:delText></w:r></w:del>'
            '<w:ins w:id="2" w:author="a"><w:r><w:t>갑에게 발생한 입증된 실제</w:t></w:r></w:ins>'
            '<w:r><w:t xml:space="preserve"> 손해를 배상하여야 한다.</w:t></w:r><w:commentRangeEnd w:id="0"/></w:p>'
            '<w:p><w:r><w:t xml:space="preserve">② 갑의 과실로 손망실이 발생하면 소비자 판매가격의 </w:t></w:r>'
            '<w:del w:id="3" w:author="a"><w:r><w:delText>50%</w:delText></w:r></w:del>'
            '<w:ins w:id="4" w:author="a"><w:r><w:t>전액</w:t></w:r></w:ins>'
            '<w:r><w:t>로 배상한다.</w:t></w:r></w:p>'
            '<w:p><w:ins w:id="5" w:author="a"><w:r><w:t>③ 운송 중 손망실도 같다.</w:t></w:r></w:ins></w:p>'
        )
        self.red = _redline_docx(body, {"0": "[수정 요청] 제2조 ①\n사유: 배상 범위를 실제 손해로 한정합니다.",
                                        "9": "[안내] 시스템 메모"})

    def test_reads_tracked_changes_and_comments(self):
        from runtime.review.pdf_redline import read_redline

        paras = read_redline(self.red)
        changed = [p for p in paras if p.changed]
        self.assertEqual(len(changed), 3)
        self.assertIn("배상 범위를 실제 손해로", changed[0].comments[0])
        self.assertTrue(all(not c.startswith("[안내]") for p in paras for c in p.comments))

    def test_marks_on_original_pages(self):
        import fitz
        from runtime.review.pdf_redline import build_pdf_redline

        out, rep = build_pdf_redline(self.pdf, self.red)
        self.assertEqual(rep["unplaced"], [])
        self.assertEqual(rep["placed"], 3)
        self.assertGreaterEqual(rep["strikes"], 2)
        doc = fitz.open(stream=out, filetype="pdf")
        self.assertEqual(len(doc), 1)                       # 원본 쪽 수 그대로
        self.assertGreater(doc[0].rect.width, 595)          # 오른쪽 메모 칸
        text = doc[0].get_text()
        self.assertIn("이미지 실추 등", text)               # 원본 글자는 그대로(지우지 않고 취소선만)
        self.assertIn("수정 문구", text)
        self.assertIn("갑에게 발생한 입증된 실제", text)
        self.assertIn("배상 범위를 실제 손해로", text)      # 메모
        self.assertIn("신설", text)                         # 새 항

    def test_layout_hints_follow_original(self):
        from runtime.review.pdf_redline import pdf_layout
        from runtime.review.source_docx import _paragraphs

        paras = _paragraphs("물품 매입거래 계약서\n제1조 [목적]\n본 계약은 갑과 을 사이의 상품 매입거래에 관한 기본 사항을 정한다.\n"
                            "제2조 [손해배상]\n① 을은 이미지 실추 등 갑에게 발생한 유무형의 손해를 배상하여야 한다.\n"
                            "② 갑의 과실로 손망실이 발생하면 소비자 판매가격의 50%로 배상한다.")
        self.assertEqual(paras[1], "제1조 [목적]")         # 대괄호 조 제목도 따로 한 단락
        lay = pdf_layout(self.pdf, paras)
        self.assertTrue(lay["paras"][0]["center"])
        self.assertAlmostEqual(lay["paras"][0]["size"], 16, delta=0.6)
        self.assertEqual(round(lay["page"]["w"]), 595)
        self.assertTrue(all(lay["paras"]))

    def test_converted_docx_uses_page_size_and_title_style(self):
        from runtime.review.source_docx import build_docx_from_text

        data = build_docx_from_text("물품 매입거래 계약서\n제1조 [목적]\n본 계약은 갑과 을 사이의 상품 매입거래에 관한 기본 사항을 정한다.",
                                    pdf_bytes=self.pdf)
        xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
        self.assertIn('w:pgSz w:w="11900"', xml)
        self.assertIn('<w:jc w:val="center"/>', xml)
        self.assertIn('w:sz w:val="32"', xml)


class BriefNoiseTest(unittest.TestCase):
    def test_empty_checks(self):
        from runtime.review.business_brief import _empty_check

        for t in ("수정 불필요", "변경 불필요", "특이사항 없음", "없음"):
            self.assertTrue(_empty_check(t), t)
        self.assertFalse(_empty_check("제조물책임보험(PL) 가입 여부와 한도 확인"))

    def test_signature_date_blank_label(self):
        from runtime.review.cross_border.blanks import _execution_item

        self.assertEqual(_execution_item("", "202[*]. [*]. [*]."), "체결일")
        self.assertEqual(_execution_item("", "상호:"), "서명란 공란")

    def test_risk_sentence_follows_title(self):
        from runtime.review.business_brief import _on_topic

        out = _on_topic("관할은 우리 소재지와 다를 수 있으나 수용 가능한 수준이다. 일방이 바꿀 수 있는 정책서가 계약 내용이 되면 "
                        "읽지 못한 조건에 구속된다.", "웹사이트 정책서의 계약 편입")
        self.assertTrue(out.startswith("일방이 바꿀 수 있는 정책서"))

    def test_low_decision_is_not_must_confirm(self):
        from runtime.review.business_brief import BriefItem, _is_must_confirm

        low = BriefItem(no="쟁점 12", kind="decision", level="결정", title="하자보증 범위 불명확", clauses=["제12조 ③"],
                        current="", problem="", action="남는 위험을 감수할지 정합니다.", risk="LOW", action_type="사업부 결정")
        self.assertFalse(_is_must_confirm(low))
        blank = BriefItem(no="쟁점 13", kind="check", level="확인", title="체결일", clauses=["서명란"],
                          current="", problem="", action="체결일을 정합니다.", risk="LOW", action_type="체결 전 확인")
        self.assertTrue(_is_must_confirm(blank))
        med = BriefItem(no="쟁점 5", kind="check", level="확인", title="정책서 편입", clauses=["제21조 ①"],
                        current="", problem="", action="최신본 확인", risk="MEDIUM", action_type="체결 전 확인")
        self.assertTrue(_is_must_confirm(med))


class RetailChecklistTest(unittest.TestCase):
    def test_retail_type_and_transaction_form_rule(self):
        from runtime.review.counsel_engine import _checklist_titles

        titles = _checklist_titles()
        self.assertIn("L", titles)
        self.assertIn("대형 유통업체", titles["L"])
        text = (Path(__file__).resolve().parents[1] / "prototype" / "type_checklists.md").read_text(encoding="utf-8")
        self.assertIn("특약매입", text)
        self.assertIn("매입하지 않은", text)
        proc = (Path(__file__).resolve().parents[1] / "prototype" / "procedure.md").read_text(encoding="utf-8")
        self.assertIn("거래 형태는 계약 명칭이 아니라 실질로", proc)
        self.assertIn("고칠 문장마다 쟁점을 나눈다", proc)


if __name__ == "__main__":
    unittest.main()


class PartyAliasAndCostNarrowingTest(unittest.TestCase):
    def test_counterparty_alias_in_parentheses_is_recognised(self):
        from runtime.review import revision_set_check as r

        rx = dict(r._PROTECTION_MARKERS)["손해배상"]
        s = "“가나(GN)”는 “입점사”에게 손해배상책임을 지울 수 있다."
        self.assertEqual(r._holder(s, rx, ["입점사"], ["가나(GN)"]), "theirs")

    def test_narrowing_our_cost_is_not_new_burden(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["입점사"], theirs=["가나"])
        o = {"제9조의2 ④": "④ “가나”는 매입하지 않은 상품을 “입점사”에게 반환할 수 있으며, 반환과 발생하여 비용 부담의 주체는 “입점사”로 한다."}
        r = {"제9조의2 ④": "④ “가나”는 매입하지 않은 상품을 “입점사”에게 반환할 수 있다. “가나”의 사정으로 반환하는 경우 그 비용은 “가나”가 "
                            "부담하고, “입점사”의 요청에 따른 반환 비용은 “입점사”가 부담한다."}
        _rows, cands = effect_rows(o, r, p)
        self.assertNotIn("OUR_PAYMENT_UP", [c["code"] for c in cands])

    def test_genuine_new_cost_still_flagged(self):
        from runtime.review.deal_scenarios import Parties
        from runtime.review.verification_gate import effect_rows

        p = Parties(ours=["을"], theirs=["갑"])
        _rows, cands = effect_rows({"제5조 ②": "② 갑은 을에게 매월 대금을 지급한다."},
                                   {"제5조 ②": "② 갑은 을에게 매월 대금을 지급한다. 을은 물류 비용을 부담한다."}, p)
        self.assertIn("OUR_PAYMENT_UP", [c["code"] for c in cands])


class DraftBannerWordingTest(unittest.TestCase):
    def test_banner_does_not_say_failed_verification(self):
        src = (Path(__file__).resolve().parents[1] / "review" / "delivery_docs.py").read_text(encoding="utf-8")
        from runtime.review.delivery_docs import DRAFT_REVIEW_MARK

        self.assertNotIn("필수 검증을 통과하지 못했습니다", src)
        self.assertNotIn("미통과", DRAFT_REVIEW_MARK)
        self.assertIn("법무팀의 추가 검토가 필요할 수 있습니다", src)


class FinalCheckQuoteTest(unittest.TestCase):
    def test_straight_quotes_in_pdf_match_curly_quotes_in_proposal(self):
        from runtime.review.final_docx_check import check_docx

        original = ["제18조 [손해배상]", '3. "가나(GN)"가 "입점사"에게 지급하는 손해배상 가액은 소비자 판매 가격의 50%로 한다.']
        accepted = ["제18조 [손해배상]", '3. "가나(GN)"가 "입점사"에게 지급하는 손해배상 가액은 소비자 판매 가격의 [ ]로 한다.']
        cr = {"clause_id": "I-06b", "display_path": "제18조 ③ 3호", "risk_tier": "MEDIUM", "has_rewrite_change": True,
              "suggested_rewrite": "“가나(GN)”가 “입점사”에게 지급하는 손해배상 가액은 소비자 판매 가격의 [ ]로 한다.",
              "redline_instruction": {"target_text": "“가나(GN)”가 “입점사”에게 지급하는 손해배상 가액은 소비자 판매 가격의 50%로 한다.",
                                      "replacement_text": "“가나(GN)”가 “입점사”에게 지급하는 손해배상 가액은 소비자 판매 가격의 [ ]로 한다."}}
        probs = check_docx(accepted, original, labels=["가나", "입점사"], live=[cr])
        self.assertEqual([p for p in probs if p["code"] == "NOT_IN_DOCX"], [])


class DanglingQuoteTest(unittest.TestCase):
    def test_trailing_unmatched_quote_removed(self):
        from runtime.prototype.review import _strip_dangling_quote

        self.assertEqual(_strip_dangling_quote("“가”는 공제하지 아니한다.”"), "“가”는 공제하지 아니한다.")
        self.assertEqual(_strip_dangling_quote("“가”는 “나”에게 지급한다."), "“가”는 “나”에게 지급한다.")
        self.assertEqual(_strip_dangling_quote("이하 “상품”"), "이하 “상품”")
