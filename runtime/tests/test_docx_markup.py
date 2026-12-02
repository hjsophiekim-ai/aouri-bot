import zipfile

from runtime.evaluation.docx_markup import parse

_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _docx(tmp_path, body: str, comments: str = ""):
    p = tmp_path / "t.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f'<w:document {_NS}><w:body>{body}</w:body></w:document>')
        if comments:
            z.writestr("word/comments.xml", f'<w:comments {_NS}>{comments}</w:comments>')
    return p


def test_reverts_only_legal_changes_and_lists_edits(tmp_path):
    body = (
        '<w:p><w:r><w:t>제3조 (대금)</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>을은 </w:t></w:r>'
        '<w:del w:author="법무A"><w:r><w:delText>7일</w:delText></w:r></w:del>'
        '<w:ins w:author="법무A"><w:r><w:t>30일</w:t></w:r></w:ins>'
        '<w:r><w:t> 이내 지급한다.</w:t></w:r>'
        '<w:ins w:author="상대방"><w:r><w:t> 지연 시 이자를 붙인다.</w:t></w:r></w:ins></w:p>'
        '<w:p><w:commentRangeStart w:id="1"/><w:r><w:t>갑은 손해를 배상한다.</w:t></w:r>'
        '<w:commentRangeEnd w:id="1"/><w:r><w:commentReference w:id="1"/></w:r></w:p>')
    comments = ('<w:comment w:id="1" w:author="법무A"><w:p><w:r><w:t>배상 상한을 두세요.</w:t></w:r></w:p></w:comment>'
                '<w:comment w:id="2" w:author="상대방"><w:p><w:r><w:t>무시</w:t></w:r></w:p></w:comment>')
    m = parse(_docx(tmp_path, body, comments), lambda a: a == "법무A")
    assert "을은 7일 이내 지급한다. 지연 시 이자를 붙인다." in m.original
    assert "30일" not in m.original
    assert len(m.edits) == 1 and m.edits[0].heading.startswith("제3조")
    assert m.edits[0].before.endswith("지급한다. 지연 시 이자를 붙인다.") and "30일" in m.edits[0].after
    assert len(m.comments) == 1 and m.comments[0].anchor == "갑은 손해를 배상한다." and "상한" in m.comments[0].text
