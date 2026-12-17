"""DOCX 변경추적본 → 변경 표시 PDF (2026-12-17: DOCX 계약서도 변경추적본 PDF 를 받는다)."""
import io
import unittest
import zipfile

from runtime.review.docx_redline_pdf import build_docx_redline_pdf, docx_to_html

_DOC = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:r><w:t>제1조 (목적) 가나는 다라에게 </w:t></w:r><w:del w:id="1" w:author="a"><w:r><w:delText>모든 손해를</w:delText></w:r></w:del>
<w:ins w:id="2" w:author="a"><w:r><w:t>통상손해를</w:t></w:r></w:ins><w:commentRangeStart w:id="0"/><w:r><w:t> 배상한다.</w:t></w:r>
<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r></w:p>
<w:tbl><w:tblGrid><w:gridCol w:w="1000"/><w:gridCol w:w="4000"/></w:tblGrid>
<w:tr><w:tc><w:p><w:r><w:t>계약명</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>서비스 계약</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
</w:body></w:document>"""
_COM = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:comment w:id="0" w:author="a"><w:p><w:r><w:t>[수정 요청] 배상 범위</w:t></w:r></w:p></w:comment></w:comments>"""


def _docx() -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", _DOC)
        z.writestr("word/comments.xml", _COM)
    return b.getvalue()


class DocxRedlinePdfTest(unittest.TestCase):
    def test_html_marks_changes_and_memos(self):
        html, _ = docx_to_html(_docx(), title="t")
        self.assertIn("<del>모든 손해를</del>", html)
        self.assertIn("<ins>통상손해를</ins>", html)
        self.assertIn("[수정 요청] 배상 범위", html)
        self.assertIn("계약명", html)

    def test_pdf_contains_text(self):
        import fitz
        pdf = build_docx_redline_pdf(_docx(), title="변경추적본")
        text = "".join(p.get_text() for p in fitz.open(stream=pdf, filetype="pdf"))
        for w in ("모든 손해를", "통상손해를", "배상 범위", "서비스 계약"):
            self.assertIn(w, text)


if __name__ == "__main__":
    unittest.main()
