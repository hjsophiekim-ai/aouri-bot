"""여러 문서 계약 검토(추가 기능) 테스트 — 가상의 기본 계약서 + 과업내역서."""
from __future__ import annotations

import io
import unittest
import zipfile

from docx import Document

from multidoc import bundle as B
from multidoc import route as R
from multidoc.server import parse_multipart

MAIN = ["용역 계약서", "제1조 (목적) 본 계약은 “가나”가 “다라”에게 홍보 영상 제작 용역을 맡기는 조건을 정한다.",
        "제2조 (과업) “다라”는 별첨 과업내역서에 따라 용역을 수행한다.",
        "제3조 (대금) “가나”는 검수 완료 후 30일 이내에 대금을 지급한다.",
        "제4조 (해지) 당사자는 상대방이 계약을 위반하면 14일 시정 기간을 두고 해지할 수 있다."]
SOW = ["과업내역서", "1. 과업 개요: 브랜드 홍보 영상 1편 제작", "2. 납품물: 본편 60초 1편, 숏폼 15초 2편",
       "3. 일정: 계약 체결 후 60일 이내 최종 납품", "4. 검수: “가나”가 납품일부터 7일 이내 검수한다."]


def _docx(lines: list[str]) -> bytes:
    d = Document()
    for ln in lines:
        d.add_paragraph(ln)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def _text(docx: bytes) -> str:
    import re

    xml = zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode("utf-8")
    return "\n".join("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", para)) for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S))


def _cr(cid: str, target: str, repl: str, loc: str, risk: str = "HIGH") -> dict:
    return {"clause_id": cid, "display_path": loc, "original_text": target, "risk_tier": risk, "has_rewrite_change": True,
            "is_prototype": True,
            "redline_instruction": {"edit_type": "replace" if target else "insert_after", "target_text": target,
                                    "replacement_text": repl, "edit_location": loc}}


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.parts, self.failed = B.read_files([("용역계약서.docx", _docx(MAIN)), ("과업내역서_영상.docx", _docx(SOW))])
        self.combined = B.combine(self.parts)

    def test_roles_and_offsets(self):
        self.assertEqual([], self.failed)
        self.assertEqual(["기본 계약서", "과업내역서"], [p.role for p in self.parts])
        for p in self.parts:
            self.assertEqual(p.text.strip(), self.combined[p.start:p.end])
        self.assertIn("【문서 2/2 · 과업내역서 — 과업내역서_영상.docx】", self.combined)

    def test_role_from_head_when_name_is_plain(self):
        self.assertEqual("과업내역서", B.guess_role("첨부2.docx", "과업내역서\n1. 과업 개요", 2))
        self.assertEqual(B.MAIN_ROLE, B.guess_role("계약.docx", "용역 계약서", 1))

    def test_review_request_mentions_cross_check(self):
        req = B.review_request(self.parts)
        self.assertIn("우선", req)
        self.assertIn("과업내역서", req)

    def test_routing(self):
        p = self.parts
        a = _cr("I-01", "계약 체결 후 60일 이내 최종 납품", "계약 체결 후 60일 이내(“가나” 귀책 지연 기간 제외) 최종 납품", "3. 일정")
        b = _cr("I-02", "", "5. 하자 보수: 납품 후 6개월간 무상 보수한다.", "과업내역서 4. 뒤에 5. 신설")
        c = _cr("I-03", "검수 완료 후 30일 이내에 대금을 지급한다", "검수 완료 후 30일 이내에 대금을 지급하며, 지연 시 지연이자를 가산한다", "제3조")
        d = _cr("I-04", "", "[별지] 확약서", "계약서 끝(서명란 뒤) [별지] 신설")
        self.assertEqual([2, 2, 1, 1], [R.doc_of(x, p, self.combined) for x in (a, b, c, d)])
        lab = R.label_review({"clause_results": [a, b, c, d]}, p, self.combined)
        paths = [x["display_path"] for x in lab["clause_results"]]
        self.assertEqual("[과업내역서] 3. 일정", paths[0])
        self.assertTrue(paths[1].startswith("[과업내역서] 4."))
        self.assertEqual("제3조", paths[2])
        p2 = self.parts[1]
        self.assertEqual("제6조 및 과업내역서 7.", R._tag("제6조 및 과업내역서 7.", p2))
        self.assertEqual("[과업내역서] 7. 대금", R._tag("과업내역서 7. 대금", p2))
        self.assertEqual("[과업내역서] 2. 납품물", R._tag("2. 납품물", p2))
        self.assertEqual(R.label_review(lab, p, self.combined)["clause_results"][0]["display_path"], paths[0])

    def test_per_document_files_hold_only_their_edits(self):
        from multidoc.outputs import build_one, build_zip

        a = _cr("I-01", "계약 체결 후 60일 이내 최종 납품", "계약 체결 후 45일 이내 최종 납품", "3. 일정")
        c = _cr("I-03", "검수 완료 후 30일 이내에 대금을 지급한다", "검수 완료 후 20일 이내에 대금을 지급한다", "제3조")
        rr = R.label_review({"clause_results": [a, c], "clause_meta": {}}, self.parts, self.combined)
        session = {"session_id": "t", "text": self.combined}
        _n1, clean1, _c, _i = build_one(session, rr, self.parts, 1, "clean")
        _n2, clean2, _c, _i = build_one(session, rr, self.parts, 2, "clean")
        t1, t2 = _text(clean1), _text(clean2)
        self.assertIn("20일 이내에 대금", t1)
        self.assertNotIn("45일", t1)
        self.assertIn("45일 이내 최종 납품", t2)
        self.assertNotIn("20일 이내에 대금", t2)
        data, infos = build_zip(session, rr, self.parts, "redline")
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertEqual(2, len(names))
        self.assertTrue(names[1].startswith("redline_02_과업내역서"))


class AnnexTest(unittest.TestCase):
    """따로 올린 별첨을 "붙어 있지 않음" 으로 잘못 지적하지 않는다(2026-12-21 실측)."""

    MAIN = ("설계 용역계약서\n제3조(범위) 범위는 [별첨1]의 “과업내용서”를 기준으로 한다.\n"
            "제4조(대가) 내역은 [별첨2] 견적서로 갈음한다.\n")

    def _parts(self, *docs):
        parts = [B.DocPart(index=i + 1, filename=n, role=B.guess_role(n, t, i + 1), kind="txt", text=t)
                 for i, (n, t) in enumerate(docs)]
        B._assign_labels(parts)
        return parts

    def test_role_uses_documents_own_name(self):
        self.assertEqual(B.guess_role("가나_과업내용서_최종.pdf", "", 2), "과업내용서")
        self.assertEqual(B.guess_role("가나_과업내역서.docx", "", 2), "과업내역서")

    def test_uploaded_annex_is_not_reported_missing(self):
        from runtime.review.checklists.attachments import attachment_issues
        parts = self._parts(("계약서.docx", self.MAIN), ("과업내용서.pdf", "디자인 과업내용서\n1. 과업 범위"))
        combined = B.combine(parts)
        self.assertEqual(parts[1].extra.get("annex_ref"), "별첨1")
        self.assertIn("[별첨1] 과업내용서", combined)
        titles = " ".join(i["title"] for i in attachment_issues({"issues": []}, combined))
        self.assertNotIn("별첨1", titles)
        self.assertIn("별첨2", titles)  # 안 올린 견적서는 계속 지적한다
        # 본문 위치는 머리글 뒤 — 문서별 분리에 영향이 없다
        self.assertTrue(combined[parts[1].start:parts[1].end].startswith("디자인 과업내용서"))

    def test_single_leftover_pairs_by_elimination(self):
        main = "계약서\n상세는 별첨 1 에 따른다.\n"
        parts = self._parts(("계약서.docx", main), ("붙임자료.pdf", "업체 일정표"))
        B.combine(parts)
        self.assertEqual(parts[1].extra.get("annex_ref"), "별첨 1")


class MultipartTest(unittest.TestCase):
    def test_binary_content_kept_exactly(self):
        blob = b"PK\x03\x04data\r\n"
        body = (b"--XyZ\r\nContent-Disposition: form-data; name=\"entity\"\r\n\r\n\xea\xb0\x80\xeb\x82\x98\r\n"
                b"--XyZ\r\nContent-Disposition: form-data; name=\"files\"; filename=\"a.docx\"\r\n"
                b"Content-Type: application/octet-stream\r\n\r\n" + blob + b"\r\n"
                b"--XyZ\r\nContent-Disposition: form-data; name=\"files\"; filename=\"b.docx\"\r\n\r\nB\r\n--XyZ--\r\n")
        fields, files = parse_multipart("multipart/form-data; boundary=XyZ", body)
        self.assertEqual("가나", fields["entity"])
        self.assertEqual([("a.docx", blob), ("b.docx", b"B")], files)


class UiTest(unittest.TestCase):
    def test_page_builds_with_multi_input(self):
        from multidoc.ui import MULTI_DEMO_HTML

        self.assertIn('type="file" multiple', MULTI_DEMO_HTML)
        self.assertIn("/multi/api/upload", MULTI_DEMO_HTML)
        self.assertIn("mdRenderDocs", MULTI_DEMO_HTML)


if __name__ == "__main__":
    unittest.main()


class CrossCheckTest(unittest.TestCase):
    """견적서를 끌어들이는 계약 — 지급조건·'별도' 항목·금액을 직접 대조한다(2026-12-21 실측)."""

    def _parts(self):
        from multidoc.bundle import MAIN_ROLE as MAIN, DocPart
        main = DocPart(index=1, filename="a.pdf", role=B.MAIN_ROLE, kind="pdf",
                       text="제4조(대금 지급) 선금 40% 계약 시 지급, 중도금 50% 승인 시 지급, 잔금 10% 준공 시 지급\n"
                            "계약금액 ₩100,000,000\n- 관계법령에 따른 인허가 업무 진행\n- 주요 공정 4회 현장 감리 포함")
        quote = DocPart(index=2, filename="b.pdf", role="견적서", kind="pdf",
                        text="지불조건: 계약 시 40%, 디자인 승인 시 40%, 납품 시 20%\n• 시공·인허가·현장 감리 별도\n"
                             "TOTAL ₩110,000,000\nGRAND TOTAL\n₩100,000,000")
        return [main, quote]

    def test_conflicts_and_amount(self):
        from multidoc.crosscheck import cross_check
        notes = cross_check(self._parts())
        joined = "\n".join(notes)
        self.assertIn("40/40/20", joined)
        self.assertIn("'인허가'", joined)
        self.assertIn("'현장 감리'", joined)
        self.assertNotIn("'시공'", joined)
        self.assertIn("100,000,000원)은 계약금액과 같습니다", joined)


class InsertRoutingTest(unittest.TestCase):
    def test_new_article_goes_to_document_with_anchor_article(self):
        from multidoc.bundle import MAIN_ROLE as MAIN, DocPart
        from multidoc.route import doc_of
        P = [DocPart(index=1, filename="a.txt", role=MAIN, kind="txt", text="제20조(기타) 내용\n"),
             DocPart(index=2, filename="b.txt", role="견적서", kind="txt", text="견적 금액 1,000원\n")]
        cr = {"clause_title": "문서 간 우선순위·견적서 원용 한정", "original_text": "",
              "redline_instruction": {"edit_type": "insert_after", "target_text": "", "edit_location": "제20조 뒤에 제21조 신설",
                                      "new_article": "21"}}
        self.assertEqual(doc_of(cr, P), 1)
