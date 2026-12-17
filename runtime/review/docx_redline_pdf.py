"""Word 변경추적본(.docx) → 변경 표시 PDF.

DOCX 로 받은 계약서도 변경추적본을 PDF 로 받을 수 있게 한다(2026-12-17 지시 — 검토의견서는 docx·pdf 둘 다 나오는데
변경추적본은 docx 만 나왔다). Word·LibreOffice 없이 서버에서 바로 만든다: 문서 순서대로 단락·표·그림을 읽어
삭제는 빨간 취소선, 추가는 빨간 밑줄, 메모는 해당 단락 아래 노란 상자로 그린다.
"""
from __future__ import annotations

import html
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"

_FONTS = [
    (r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\malgunbd.ttf"),
    (r"C:\Windows\Fonts\NotoSansKR-VF.ttf", r"C:\Windows\Fonts\NotoSansKR-VF.ttf"),
    ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"),
]

_CSS = """
@font-face {font-family: KR; src: url(kr.ttf);}
@font-face {font-family: KR; src: url(krb.ttf); font-weight: bold;}
body {font-family: KR; font-size: 9.5pt; line-height: 1.45;}
p {margin: 0 0 3pt 0;}
.c {text-align: center;}
.r {text-align: right;}
del {color: #c00000; text-decoration: line-through;}
ins {color: #c00000; text-decoration: underline;}
.memo {background-color: #fff4c2; border: 0.5pt solid #d9b400; font-size: 8.5pt; color: #333333;
       margin: 1pt 0 5pt 12pt; padding: 2pt 4pt;}
.ref {color: #b07d00; font-size: 7.5pt; font-weight: bold;}
table {border-collapse: collapse; width: 100%; margin: 2pt 0 6pt 0;}
td {border: 0.5pt solid #888888; padding: 2pt 3pt; vertical-align: top;}
.head {font-size: 8.5pt; color: #444444; border-bottom: 0.5pt solid #999999; margin-bottom: 8pt; padding-bottom: 3pt;}
.title {font-size: 12pt; font-weight: bold; margin-bottom: 2pt;}
img {max-width: 100%;}
"""


def _font_pair() -> tuple[bytes, bytes]:
    for reg, bold in _FONTS:
        if Path(reg).exists():
            rb = Path(reg).read_bytes()
            return rb, (Path(bold).read_bytes() if Path(bold).exists() else rb)
    raise RuntimeError("한글을 지원하는 폰트를 찾을 수 없습니다(malgun.ttf, NanumGothic, Noto Sans CJK 등).")


def _esc(s: str) -> str:
    return html.escape(s, quote=False).replace("\t", "&#160;&#160;&#160;&#160;")


class _Doc:
    def __init__(self, docx: bytes) -> None:
        self.z = zipfile.ZipFile(io.BytesIO(docx))
        self.root = ET.fromstring(self.z.read("word/document.xml"))
        self.rels: dict[str, str] = {}
        if "word/_rels/document.xml.rels" in self.z.namelist():
            for r in ET.fromstring(self.z.read("word/_rels/document.xml.rels")).iter(f"{_PR}Relationship"):
                self.rels[r.get("Id") or ""] = r.get("Target") or ""
        self.notes: dict[str, str] = {}
        if "word/comments.xml" in self.z.namelist():
            for c in ET.fromstring(self.z.read("word/comments.xml")).iter(f"{W}comment"):
                body = "\n".join("".join(t.text or "" for t in p.iter(f"{W}t")) for p in c.iter(f"{W}p")).strip()
                self.notes[c.get(f"{W}id") or ""] = body
        self.images: dict[str, bytes] = {}
        self.memo_no: dict[str, int] = {}

    def image(self, rid: str) -> str:
        target = self.rels.get(rid, "")
        if not target:
            return ""
        path = "word/" + target.lstrip("/") if not target.startswith("word/") else target
        path = re.sub(r"word/\.\./", "", path)
        if path not in self.z.namelist():
            return ""
        name = f"img{len(self.images) + 1}{Path(path).suffix.lower() or '.png'}"
        self.images[name] = self.z.read(path)
        return name

    # ── 단락 ────────────────────────────────────────────────────────────
    def para(self, p: ET.Element) -> str:
        parts: list[str] = []
        cids: list[str] = []

        def run(r: ET.Element, mode: str) -> None:
            rpr = r.find(f"{W}rPr")
            bold = rpr is not None and rpr.find(f"{W}b") is not None \
                and (rpr.find(f"{W}b").get(f"{W}val") or "true") not in ("0", "false")
            buf = ""
            for t in r:
                if t.tag in (f"{W}t", f"{W}delText"):
                    buf += t.text or ""
                elif t.tag == f"{W}tab":
                    buf += "\t"
                elif t.tag in (f"{W}br", f"{W}cr"):
                    buf += "\n"
                elif t.tag == f"{W}drawing" or t.tag.endswith("}pict"):
                    for blip in t.iter(f"{A}blip"):
                        name = self.image(blip.get(f"{R}embed") or "")
                        if name:
                            parts.append(f'<img src="{name}"/>')
            if not buf:
                return
            s = _esc(buf).replace("\n", "<br/>")
            if bold:
                s = f"<b>{s}</b>"
            parts.append(f"<del>{s}</del>" if mode == "-" else f"<ins>{s}</ins>" if mode == "+" else s)

        def walk(el: ET.Element, mode: str) -> None:
            for ch in el:
                tag = ch.tag
                if tag == f"{W}ins":
                    walk(ch, "+")
                elif tag == f"{W}del":
                    walk(ch, "-")
                elif tag == f"{W}r":
                    run(ch, mode)
                elif tag in (f"{W}commentRangeStart", f"{W}commentReference"):
                    cid = ch.get(f"{W}id") or ""
                    if self.notes.get(cid, "").strip() and cid not in cids:
                        cids.append(cid)
                        n = self.memo_no.setdefault(cid, len(self.memo_no) + 1)
                        parts.append(f'<span class="ref">[메모{n}]</span>')
                elif tag in (f"{W}hyperlink", f"{W}smartTag", f"{W}sdt", f"{W}sdtContent", f"{W}fldSimple",
                             f"{W}moveTo", f"{W}moveFrom"):
                    walk(ch, "-" if tag == f"{W}moveFrom" else "+" if tag == f"{W}moveTo" else mode)

        walk(p, "")
        ppr = p.find(f"{W}pPr")
        jc = ppr.find(f"{W}jc").get(f"{W}val") if ppr is not None and ppr.find(f"{W}jc") is not None else ""
        cls = ' class="c"' if jc == "center" else ' class="r"' if jc in ("right", "end") else ""
        body = "".join(parts) or "&#160;"
        out = f"<p{cls}>{body}</p>"
        for cid in cids:
            note = _esc(self.notes.get(cid, "")).replace("\n", "<br/>")
            out += f'<div class="memo"><b>메모{self.memo_no[cid]}</b> {note}</div>'
        return out

    def table(self, tbl: ET.Element) -> str:
        # 원본 표의 열 너비(w:tblGrid) 비율을 따른다 — 없으면 좁은 열의 글자가 한 자씩 꺾였다
        grid = [int(g.get(f"{W}w") or 0) for g in tbl.findall(f"{W}tblGrid/{W}gridCol")]
        total = sum(grid) or 0
        rows = []
        for tr in tbl.findall(f"{W}tr"):
            cells = []
            col = 0
            for tc in tr.findall(f"{W}tc"):
                tcpr = tc.find(f"{W}tcPr")
                n = 1
                if tcpr is not None and tcpr.find(f"{W}gridSpan") is not None:
                    n = int(tcpr.find(f"{W}gridSpan").get(f"{W}val") or 1)
                span = f' colspan="{n}"' if n > 1 else ""
                if total and n == 1:
                    pt = max(12, round((470 - 8 * len(grid)) * sum(grid[col:col + n]) / total))
                    span += f' style="width: {pt}pt"'
                col += n
                if tcpr is not None and tcpr.find(f"{W}vMerge") is not None \
                        and (tcpr.find(f"{W}vMerge").get(f"{W}val") or "") != "restart":
                    cells.append(f"<td{span}>&#160;</td>")
                    continue
                cells.append(f"<td{span}>{self.blocks(tc)}</td>")
            rows.append("<tr>" + "".join(cells) + "</tr>")
        return "<table>" + "".join(rows) + "</table>"

    def blocks(self, el: ET.Element) -> str:
        out = []
        for ch in el:
            if ch.tag == f"{W}p":
                out.append(self.para(ch))
            elif ch.tag == f"{W}tbl":
                out.append(self.table(ch))
            elif ch.tag in (f"{W}sdt", f"{W}sdtContent", f"{W}customXml"):
                out.append(self.blocks(ch))
        return "".join(out)


def docx_to_html(docx: bytes, *, title: str = "") -> tuple[str, dict[str, bytes]]:
    d = _Doc(docx)
    body = d.root.find(f"{W}body")
    main = d.blocks(body) if body is not None else ""
    head = (f'<div class="head"><div class="title">{_esc(title or "계약서 변경추적본")}</div>'
            '변경 표시: <del>빨간 취소선</del> = 삭제, <ins>빨간 밑줄</ins> = 추가, '
            '<span class="memo" style="margin:0;padding:0 2pt">노란 상자</span> = 메모</div>')
    return f"<html><body>{head}{main}</body></html>", d.images


def build_docx_redline_pdf(redline_docx: bytes, *, title: str = "") -> bytes:
    """변경추적본 DOCX → 변경 표시 PDF(A4)."""
    import fitz

    page_html, images = docx_to_html(redline_docx, title=title)
    reg, bold = _font_pair()
    arch = fitz.Archive()
    arch.add(reg, "kr.ttf")
    arch.add(bold, "krb.ttf")
    for name, data in images.items():
        arch.add(data, name)
    story = fitz.Story(html=page_html, user_css=_CSS, archive=arch)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    media = fitz.paper_rect("a4")
    where = media + (50, 50, -50, -56)
    more = True
    while more:
        dev = writer.begin_page(media)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    doc = fitz.open(stream=buf.getvalue(), filetype="pdf")
    n = doc.page_count
    for i, pg in enumerate(doc):
        pg.insert_text((media.width / 2 - 14, media.height - 28), f"{i + 1} / {n}", fontsize=8, color=(0.4, 0.4, 0.4))
    try:
        doc.subset_fonts()   # 쓴 글자만 넣는다 — 한글 폰트 전체(약 13MB)가 들어가 파일이 15MB 가 되던 문제
    except Exception:  # noqa: BLE001 - 줄이지 못해도 PDF 는 낸다
        pass
    return doc.tobytes(garbage=3, deflate=True)
