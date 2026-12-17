"""원본 PDF 양식 그대로의 변경추적 표시본 (2026-12-09 지시).

PDF 로 받은 계약서는 Word 변경추적본을 텍스트에서 다시 만든 DOCX(변환본) 위에 만들기 때문에 글꼴·줄바꿈·쪽 나눔이
원본과 다르다. 사업팀·상대방은 "받은 계약서 그대로" 에 수정 표시가 된 문서를 원한다.

여기서는 원본 PDF 쪽을 1:1 로 그대로 두고 오른쪽에 메모 칸을 덧붙여, Word 의 '변경 내용 표시' 인쇄처럼
  - 지운 글자: 원본 글자 위에 빨간 취소선
  - 넣은 글자: 넣을 자리에 빨간 삽입 표시(^) + 메모 칸에 "추가: …"
  - 메모(검토 의견): 메모 칸 말풍선
을 그린다. 무엇을 표시할지는 Word 변경추적본(redline DOCX)의 삽입·삭제·메모를 그대로 읽어 정한다 — 두 파일이
서로 다른 수정을 보여 줄 일이 없다.
"""
from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

_FONT_FILES = [r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\NotoSansKR-VF.ttf",
               "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"]
RED = (0.82, 0.08, 0.08)
BALLOON_FILL = (1.0, 0.96, 0.96)
SYSTEM_COMMENT = re.compile(r"^\s*\[안내\]")


# ── Word 변경추적본 읽기 ─────────────────────────────────────────────────────────

@dataclass
class ParaChange:
    segs: list[tuple[str, str]]                  # ("=", 유지) / ("-", 삭제) / ("+", 추가)
    comments: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return any(k != "=" and t.strip() for k, t in self.segs)

    @property
    def original(self) -> str:
        return "".join(t for k, t in self.segs if k != "+")


def read_redline(docx_bytes: bytes) -> list[ParaChange]:
    """문서 순서대로 단락별 (유지·삭제·추가) 조각과 그 단락에서 시작하는 메모."""
    z = zipfile.ZipFile(io.BytesIO(docx_bytes))
    root = ET.fromstring(z.read("word/document.xml"))
    notes: dict[str, str] = {}
    if "word/comments.xml" in z.namelist():
        for c in ET.fromstring(z.read("word/comments.xml")).iter(f"{W}comment"):
            body = "\n".join("".join(t.text or "" for t in p.iter(f"{W}t")) for p in c.iter(f"{W}p")).strip()
            notes[c.get(f"{W}id") or ""] = body
    out: list[ParaChange] = []
    for p in root.iter(f"{W}p"):
        segs: list[tuple[str, str]] = []
        cids: list[str] = []

        def walk(el: ET.Element, mode: str) -> None:
            for ch in el:
                tag = ch.tag
                if tag == f"{W}ins":
                    walk(ch, "+")
                elif tag == f"{W}del":
                    walk(ch, "-")
                elif tag == f"{W}commentRangeStart":
                    cids.append(ch.get(f"{W}id") or "")
                elif tag == f"{W}r":
                    txt = "".join((t.text or "") if t.tag in (f"{W}t", f"{W}delText") else ("\t" if t.tag == f"{W}tab" else "")
                                  for t in ch)
                    if txt:
                        if segs and segs[-1][0] == mode:
                            segs[-1] = (mode, segs[-1][1] + txt)
                        else:
                            segs.append((mode, txt))
                elif tag in (f"{W}hyperlink", f"{W}smartTag", f"{W}sdt", f"{W}sdtContent", f"{W}fldSimple"):
                    walk(ch, mode)

        walk(p, "=")
        com = [notes[c] for c in cids if c in notes and notes[c] and not SYSTEM_COMMENT.match(notes[c])]
        out.append(ParaChange(segs=segs, comments=com))
    return out


# ── PDF 글자 위치 ───────────────────────────────────────────────────────────────

_CANON = str.maketrans({"“": '"', "”": '"', "„": '"', "＂": '"', "‘": "'", "’": "'", "＇": "'", "ㆍ": "·", "・": "·",
                        "•": "·", "∙": "·", "‧": "·", "－": "-", "–": "-", "—": "-", "（": "(", "）": ")", "［": "[",
                        "］": "]", "，": ",", "．": ".", "：": ":", "；": ";", "￦": "₩", "\\": "₩"})


_LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
_INVISIBLE = frozenset("\u200b\u200c\u200d\u2060\ufeff\u00ad\u180e")


def _canon_chars(text: str) -> list[tuple[str, int]]:
    """공백을 빼고 표기 차이를 맞춘 글자 목록 [(글자, 원래 위치)] — 원문자 ①~⑳ 은 숫자로 편다(PDF 가 숫자로 돌려주는 경우)."""
    out: list[tuple[str, int]] = []
    for i, ch in enumerate(text):
        # 보이지 않는 글자(zero-width space 등)는 isspace() 가 False 라 따로 뺀다 — 원본 PDF 의 "5.3.\u200b" 같은
        # 조항 번호 뒤 숨은 글자 때문에 수정 위치를 못 찾던 문제(2026-12-17 실측)
        if ch.isspace() or ch in _INVISIBLE:
            continue
        if ch in _LIGATURES:  # PDF 합자(ﬁ·ﬀ·ﬂ …)는 낱자로 편다 — Word 쪽은 낱자라 일치하지 않았다
            for d in _LIGATURES[ch]:
                out.append((d, i))
            continue
        if "①" <= ch <= "⑳":
            for d in str(ord(ch) - ord("①") + 1):
                out.append((d, i))
            continue
        out.append((ch.translate(_CANON), i))
    return out


@dataclass
class Glyph:
    ch: str
    page: int
    bbox: tuple[float, float, float, float]
    size: float = 10.0
    bold: bool = False


def _glyphs(doc: Any) -> list[Glyph]:
    gs: list[Glyph] = []
    for pno, page in enumerate(doc):
        raw = page.get_text("rawdict")
        for b in raw.get("blocks", []):
            for ln in b.get("lines", []):
                for sp in ln.get("spans", []):
                    bold = bool(int(sp.get("flags") or 0) & 16) or "bold" in str(sp.get("font") or "").lower()
                    for c in sp.get("chars", []):
                        ch = c.get("c") or ""
                        if not ch or ch.isspace():
                            continue
                        for cc, _ in _canon_chars(ch):
                            gs.append(Glyph(cc, pno, tuple(c["bbox"]), float(sp.get("size") or 10.0), bold))
    return gs


# ── 그리기 ──────────────────────────────────────────────────────────────────────

@dataclass
class Mark:
    page: int
    y: float                       # 말풍선을 이을 높이
    x: float
    text: str                      # 말풍선 내용


def _font() -> tuple[str | None, Any]:
    import fitz

    for f in _FONT_FILES:
        if Path(f).exists():
            try:
                return f, fitz.Font(fontfile=f)
            except Exception:  # noqa: BLE001
                continue
    return None, fitz.Font("korea")


def _wrap(font: Any, text: str, size: float, width: float) -> list[str]:
    lines: list[str] = []
    for raw in text.split("\n"):
        cur = ""
        for ch in raw:
            if font.text_length(cur + ch, fontsize=size) > width and cur:
                lines.append(cur)
                cur = ch.lstrip()
            else:
                cur += ch
        lines.append(cur)
    return lines


def _clip(s: str, n: int = 220) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"


def _line_groups(boxes: list[Glyph]) -> list[tuple[int, float, float, float, float]]:
    """같은 줄의 글자 상자를 하나로 — (쪽, x0, y0, x1, y1)."""
    out: list[list[float]] = []
    for g in boxes:
        x0, y0, x1, y1 = g.bbox
        if out and out[-1][0] == g.page and abs((out[-1][2] + out[-1][4]) / 2 - (y0 + y1) / 2) < (y1 - y0) * 0.6 \
                and x0 >= out[-1][1] - 1:
            out[-1][3] = max(out[-1][3], x1)
            out[-1][2] = min(out[-1][2], y0)
            out[-1][4] = max(out[-1][4], y1)
        else:
            out.append([g.page, x0, y0, x1, y1])
    return [(int(a), b, c, d, e) for a, b, c, d, e in out]


def _reading_order(gl: list[Glyph]) -> list[Glyph]:
    """쪽 → 줄(세로 위치) → 왼쪽부터."""
    out: list[Glyph] = []
    for pg in sorted({g.page for g in gl}):
        gs = sorted((g for g in gl if g.page == pg), key=lambda g: ((g.bbox[1] + g.bbox[3]) / 2, g.bbox[0]))
        line: list[Glyph] = []
        for g in gs:
            if line:
                h = max(line[0].bbox[3] - line[0].bbox[1], 1.0)
                if abs((g.bbox[1] + g.bbox[3]) / 2 - (line[0].bbox[1] + line[0].bbox[3]) / 2) > h * 0.5:
                    out.extend(sorted(line, key=lambda x: x.bbox[0]))
                    line = []
            line.append(g)
        out.extend(sorted(line, key=lambda x: x.bbox[0]))
    return out


def _change_lines(segs: list[tuple[str, str]], *, new_para: bool) -> list[str]:
    """말풍선 문구 — 조각 나열 대신 '바뀐 구간의 수정 후 문구' 한 줄(사람이 읽는 Word 변경내용 표시와 같은 정보)."""
    if new_para:
        txt = "".join(t for k, t in segs if k != "-")
        return [f"신설: «{_clip(txt, 600)}»"] if txt.strip() else []
    idx = [i for i, (k, t) in enumerate(segs) if k != "=" and t.strip()]
    if not idx:
        return []
    a, b = idx[0], idx[-1]
    # 문장 처음부터 끝까지 보이게 — 바뀐 구간 앞뒤의 유지 글자를 문장 경계까지 붙인다
    pre = segs[a - 1][1] if a > 0 and segs[a - 1][0] == "=" else ""
    post = segs[b + 1][1] if b + 1 < len(segs) and segs[b + 1][0] == "=" else ""
    pre = re.split(r"(?<=[.。])\s+", pre)[-1][-120:] if pre else ""
    m = re.search(r"[.。]", post)
    post = (post[:m.end()] if m else post)[:120]
    ins = pre + "".join(t for k, t in segs[a:b + 1] if k != "-") + post
    dels = "".join(t for k, t in segs[a:b + 1] if k != "+")
    core = "".join(t for k, t in segs[a:b + 1] if k == "+")
    if not core.strip():
        return [f"삭제: «{_clip(dels, 300)}»"]
    if all(k != "-" for k, _ in segs[a:b + 1]) and len(idx) == 1:
        return [f"추가: «{_clip(core, 600)}»"]
    return [f"수정 문구: «{_clip(ins, 600)}»"]


def build_pdf_redline(pdf_bytes: bytes, redline_docx: bytes, *, author: str = "법무팀", title: str = "",
                      banner: str = "") -> tuple[bytes, dict[str, Any]]:
    """원본 PDF + Word 변경추적본 → (표시본 PDF, 보고). 보고: {'placed': n, 'unplaced': [문구…]}."""
    import fitz

    src = fitz.open(stream=pdf_bytes, filetype="pdf")
    gl_native = _glyphs(src)
    # 내용 순서가 읽는 순서와 다른 PDF(덧씌운 글자·나중에 그린 표 등) — 쪽·줄·왼쪽부터 다시 세운 글자열로도 찾는다
    gl_sorted = _reading_order(gl_native)
    # 쪽 위·아래 여백의 머리글·쪽 번호를 뺀 글자열 — 쪽을 넘어가는 조항은 중간에 "7" 같은 쪽 번호가 끼어 일치하지 않았다
    heights = [pg.rect.height for pg in src]
    gl_body = [g for g in gl_native if 0.06 * heights[g.page] < (g.bbox[1] + g.bbox[3]) / 2 < 0.94 * heights[g.page]]
    streams = [(gl_native, "".join(g.ch for g in gl_native)), (gl_sorted, "".join(g.ch for g in gl_sorted)),
               (gl_body, "".join(g.ch for g in gl_body))]
    cursors = [0] * len(streams)
    gl = gl_native
    paras = read_redline(redline_docx)
    marks: list[Mark] = []
    strikes: list[tuple[int, float, float, float, float]] = []
    carets: list[tuple[int, float, float, float]] = []
    unplaced: list[str] = []
    cursor = 0
    last_end: Glyph | None = None
    seen_comments: set[str] = set()

    for pc in paras:
        orig = pc.original
        co = _canon_chars(orig)
        key = "".join(c for c, _ in co)
        start = -1
        if key and len(key) >= 4:
            for si, (g_, st_) in enumerate(streams):
                start = st_.find(key, cursors[si])
                if start < 0:
                    start = st_.find(key)
                if start >= 0:
                    gl = g_
                    cursors[si] = start + len(key)
                    break
        if start >= 0:
            last_end = gl[start + len(key) - 1]
        if not (pc.changed or [c for c in pc.comments if c not in seen_comments]):
            continue
        # 단락 안 위치(원문 기준 canon 오프셋)별 조각
        lines_txt: list[str] = []
        anchor: Glyph | None = None
        if start < 0 and key:
            # 원문 위치를 찾지 못한 단락 — 바뀐 내용을 빠뜨리지 않고 앞 단락 옆 메모 칸에 싣는다
            unplaced.append(_clip(orig, 80))
            if last_end is None:
                continue
            lines_txt.append(f"(위치 표시 불가 — 원문: «{_clip(orig, 60)}»)")
            lines_txt.extend(_change_lines(pc.segs, new_para=False))
            lines_txt.extend(f"메모({author}): {c.strip()}" for c in pc.comments if c not in seen_comments)
            seen_comments.update(pc.comments)
            marks.append(Mark(last_end.page, (last_end.bbox[1] + last_end.bbox[3]) / 2, last_end.bbox[2], "\n".join(lines_txt)))
            continue
        off = 0
        for k, t in pc.segs:
            n = len(_canon_chars(t)) if k != "+" else 0
            if k == "-" and n:
                boxes = gl[start + off:start + off + n]
                strikes.extend(_line_groups(boxes))
                anchor = anchor or (boxes[0] if boxes else None)
            elif k == "+" and t.strip():
                if start >= 0 and key:
                    g = gl[start + off] if off < len(key) else gl[start + len(key) - 1]
                    x = g.bbox[0] if off < len(key) else g.bbox[2]
                    carets.append((g.page, x, g.bbox[1], g.bbox[3]))
                    anchor = anchor or g
                elif last_end is not None:
                    carets.append((last_end.page, last_end.bbox[2], last_end.bbox[1], last_end.bbox[3]))
                    anchor = anchor or last_end
            off += n
        lines_txt.extend(_change_lines(pc.segs, new_para=not key))
        for c in pc.comments:
            if c in seen_comments:
                continue
            seen_comments.add(c)
            lines_txt.append(f"메모({author}): {c.strip()}")
        if anchor is None:
            anchor = gl[start] if start >= 0 and start < len(gl) else last_end
        if anchor is None or not lines_txt:
            if lines_txt:
                unplaced.append(_clip(" ".join(lines_txt), 80))
            continue
        marks.append(Mark(anchor.page, (anchor.bbox[1] + anchor.bbox[3]) / 2, anchor.bbox[0], "\n".join(lines_txt)))

    out, report = _render(src, strikes, carets, marks, title=title, banner=banner)
    report["unplaced"] = unplaced
    return out, report


def _render(src: Any, strikes: list, carets: list, marks: list[Mark], *, title: str, banner: str) -> tuple[bytes, dict[str, Any]]:
    import fitz

    fontfile, font = _font()
    fname = "krf"
    out = fitz.open()
    overflow: list[tuple[int, str]] = []
    size = 7.2
    for pno in range(len(src)):
        sp = src[pno]
        Wd, H = sp.rect.width, sp.rect.height
        ext = Wd * 0.48
        page = out.new_page(width=Wd + ext, height=H)
        page.show_pdf_page(fitz.Rect(0, 0, Wd, H), src, pno)
        if fontfile:
            page.insert_font(fontname=fname, fontfile=fontfile)
        else:
            fname = "korea"
        # 메모 칸 바탕·머리
        page.draw_rect(fitz.Rect(Wd, 0, Wd + ext, H), color=None, fill=(0.97, 0.97, 0.97))
        page.draw_line((Wd, 0), (Wd, H), color=(0.8, 0.8, 0.8), width=0.5)
        head = banner or "변경 내용 표시본 — 원본 위에 표시(빨간 취소선 = 삭제, ^ = 추가)"
        page.insert_text((Wd + 8, 16), head, fontname=fname, fontsize=6.8, color=(0.35, 0.35, 0.35))
        for (pg, x0, y0, x1, y1) in strikes:
            if pg == pno:
                ym = (y0 + y1) / 2
                page.draw_line((x0, ym), (x1, ym), color=RED, width=0.9)
        for (pg, x, y0, y1) in carets:
            if pg == pno:
                page.draw_polyline([(x - 2.4, y1 + 2.2), (x, y1 - 1.2), (x + 2.4, y1 + 2.2)], color=RED, width=0.9)
        bx0, bx1 = Wd + 8, Wd + ext - 8
        inner = bx1 - bx0 - 8
        y_next = 24.0
        for m in sorted([m for m in marks if m.page == pno], key=lambda m: m.y):
            lines = _wrap(font, m.text, size, inner)
            h = len(lines) * size * 1.35 + 7
            top = max(m.y - 6, y_next)
            if top + h > H - 8:
                overflow.append((pno + 1, m.text))
                page.draw_line((m.x, m.y), (Wd, m.y), color=RED, width=0.4, dashes="[2] 0")
                page.insert_text((Wd + 8, min(H - 10, max(y_next + 8, m.y))), f"→ 마지막 쪽 '이어지는 메모' 참고",
                                 fontname=fname, fontsize=6.2, color=RED)
                y_next = min(H - 10, max(y_next + 8, m.y)) + 4
                continue
            rect = fitz.Rect(bx0, top, bx1, top + h)
            page.draw_rect(rect, color=RED, fill=BALLOON_FILL, width=0.6)
            page.draw_polyline([(m.x, m.y), (Wd, m.y), (bx0, top + 6)], color=RED, width=0.4, dashes="[2] 0")
            yy = top + 4 + size
            for ln in lines:
                page.insert_text((bx0 + 4, yy), ln, fontname=fname, fontsize=size, color=(0.15, 0.15, 0.15))
                yy += size * 1.35
            y_next = top + h + 4
    if overflow:
        sp = src[0]
        Wd, H = sp.rect.width + sp.rect.width * 0.48, sp.rect.height
        page = out.new_page(width=Wd, height=H)
        if fontfile:
            page.insert_font(fontname=fname, fontfile=fontfile)
        y = 30.0
        page.insert_text((30, y), "이어지는 메모", fontname=fname, fontsize=11)
        y += 18
        for pg, text in overflow:
            for ln in _wrap(font, f"[{pg}쪽] {text}", 8, Wd - 60):
                if y > H - 30:
                    page = out.new_page(width=Wd, height=H)
                    if fontfile:
                        page.insert_font(fontname=fname, fontfile=fontfile)
                    y = 30.0
                page.insert_text((30, y), ln, fontname=fname, fontsize=8)
                y += 11
            y += 6
    if title:
        out.set_metadata({"title": title, "creator": "aouribot"})
    try:
        out.subset_fonts()   # 쪽마다 넣은 한글 글꼴(수 MB)을 쓴 글자만 남긴다 — 18쪽 표시본이 15MB 가 되던 문제
    except Exception:  # noqa: BLE001
        pass
    buf = out.tobytes(garbage=4, deflate=True, deflate_fonts=True)
    return buf, {"placed": len(marks), "strikes": len(strikes), "inserts": len(carets), "overflow": len(overflow)}


def pdf_layout(pdf_bytes: bytes, paragraphs: list[str]) -> dict[str, Any]:
    """변환 DOCX 를 원본 PDF 모양에 맞추기 위한 단락별 배치 — 들여쓰기·내어쓰기·글자 크기·굵게·가운데 정렬, 쪽 여백.

    반환: {"page": {w, h, left, right, top, bottom}(pt), "paras": [{left, hanging, first, size, bold, center} | None …]}.
    """
    import fitz

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    gl = _glyphs(doc)
    if not gl:
        return {"page": None, "paras": [None] * len(paragraphs)}
    stream = "".join(g.ch for g in gl)
    pw, ph = doc[0].rect.width, doc[0].rect.height
    left = min(g.bbox[0] for g in gl)
    right = pw - max(g.bbox[2] for g in gl)
    top = min(g.bbox[1] for g in gl)
    bottom = ph - max(g.bbox[3] for g in gl)
    out: list[dict[str, Any] | None] = []
    cursor = 0
    for para in paragraphs:
        key = "".join(c for c, _ in _canon_chars(para))
        st = stream.find(key, cursor) if len(key) >= 2 else -1
        if st < 0:
            out.append(None)
            continue
        cursor = st + len(key)
        gs = gl[st:cursor]
        first = gs[0]
        lh = max(first.bbox[3] - first.bbox[1], 1.0)
        mid = (first.bbox[1] + first.bbox[3]) / 2
        nxt = next((g for g in gs[1:] if g.page != first.page or (g.bbox[1] + g.bbox[3]) / 2 > mid + lh * 0.6), None)
        line1 = [g for g in gs if g.page == first.page and abs((g.bbox[1] + g.bbox[3]) / 2 - mid) < lh * 0.6]
        x_first = first.bbox[0] - left
        x_rest = (nxt.bbox[0] - left) if nxt is not None else x_first
        lw = (line1[-1].bbox[2] - line1[0].bbox[0]) if line1 else 0
        lc = (line1[0].bbox[0] + line1[-1].bbox[2]) / 2 if line1 else 0
        center = nxt is None and lw < (pw - left - right) * 0.7 and abs(lc - pw / 2) < 12 and x_first > 30
        size = sorted(g.size for g in gs)[len(gs) // 2]
        out.append({
            "left": 0.0 if center else max(0.0, x_rest),
            "hanging": 0.0 if center else max(0.0, x_rest - x_first),
            "first": 0.0 if center else max(0.0, x_first - x_rest),
            "size": size,
            "bold": sum(1 for g in gs if g.bold) > len(gs) * 0.6,
            "center": center,
            "_x0": x_first, "_multi": nxt is not None,
        })
    # 한 줄짜리 목록 항목은 내어쓰기 폭을 알 수 없다 — 시작 위치가 같은 여러 줄 단락의 값을 빌린다.
    for i, lay in enumerate(out):
        if not lay or lay["_multi"] or lay["center"]:
            continue
        near = sorted((j for j, o in enumerate(out) if o and o["_multi"] and abs(o["_x0"] - lay["_x0"]) < 1.5),
                      key=lambda j: abs(j - i))
        if near:
            src_ = out[near[0]]
            lay["left"], lay["hanging"], lay["first"] = src_["left"], src_["hanging"], src_["first"]
    for lay in out:
        if lay:
            lay.pop("_x0", None)
            lay.pop("_multi", None)
    return {"page": {"w": pw, "h": ph, "left": left, "right": right, "top": top, "bottom": bottom}, "paras": out}


__all__ = ["build_pdf_redline", "pdf_layout", "read_redline"]
