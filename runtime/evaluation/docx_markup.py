"""docx 변경추적·메모 추출(평가 세트 구축용, 2026-12-02).

법무 최종본에서
  · 원문 복원: 지정한 작성자(법무)의 변경을 되돌린 본문(삽입은 빼고 삭제는 살린다). 다른 작성자의 변경은 받은 그대로 둔다.
  · 법무 수정 항목: 문단 단위 '전 → 후'와 작성자, 그 문단이 속한 조 제목
  · 법무 메모: 메모 본문과 메모가 걸린 원문 범위
를 뽑는다. 낱말 조합으로 옮기지 않고 원문 그대로 둔다(추정이 끼지 않게).
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_q = lambda t: f"{{{W}}}{t}"  # noqa: E731
_HEAD = re.compile(r"^\s*(제\s*\d+\s*조(?:의\s*\d+)?(?:\s*[\(（【\[][^\)）】\]]{1,40}[\)）】\]])?|Article\s+\d+[^\n]{0,60}|\d{1,2}\.\s+[^\n]{1,40})")


@dataclass
class Edit:
    no: int
    heading: str
    before: str
    after: str
    authors: list[str]


@dataclass
class Comment:
    no: int
    heading: str
    anchor: str
    text: str
    author: str


@dataclass
class Markup:
    original: str                       # 법무 변경을 되돌린 본문
    final: str                          # 모든 변경을 받은 본문
    edits: list[Edit] = field(default_factory=list)
    comments: list[Comment] = field(default_factory=list)
    authors: list[str] = field(default_factory=list)


def _run_text(el, *, deleted: bool) -> str:
    out = []
    for n in el.iter():
        tag = etree.QName(n).localname if isinstance(n.tag, str) else ""
        if tag == "t" or (deleted and tag == "delText"):
            out.append(n.text or "")
        elif tag == "tab":
            out.append("\t")
        elif tag in ("br", "cr"):
            out.append("\n")
    return "".join(out)


def parse(path: Path, is_legal: Callable[[str], bool]) -> Markup:
    with zipfile.ZipFile(path) as z:
        doc = etree.fromstring(z.read("word/document.xml"))
        cmap: dict[str, tuple[str, str]] = {}
        if "word/comments.xml" in z.namelist():
            cx = etree.fromstring(z.read("word/comments.xml"))
            for c in cx.iter(_q("comment")):
                txt = "\n".join("".join(t.text or "" for t in p.iter(_q("t"))) for p in c.iter(_q("p"))).strip()
                cmap[c.get(_q("id"))] = (c.get(_q("author")) or "", txt)
    body = doc.find(_q("body"))
    orig_paras, final_paras = [], []
    edits: list[Edit] = []
    open_c: dict[str, list[str]] = {}
    anchors: dict[str, list[str]] = {}
    c_head: dict[str, str] = {}
    authors: set[str] = set()
    heading = ""
    for p in body.iter(_q("p")):
        o, f, legal_authors = [], [], set()
        changed = False
        for el in p.iter():
            if not isinstance(el.tag, str):
                continue
            tag = etree.QName(el).localname
            if tag == "commentRangeStart":
                open_c[el.get(_q("id"))] = []
                c_head.setdefault(el.get(_q("id")), heading)
            elif tag == "commentRangeEnd":
                cid = el.get(_q("id"))
                anchors[cid] = open_c.pop(cid, [])
            elif tag == "commentReference":
                anchors.setdefault(el.get(_q("id")), [])
                c_head.setdefault(el.get(_q("id")), heading)
            if tag != "r" or next(el.iterancestors(_q("p")), None) is not p:   # 글상자 속 문단은 따로 센다
                continue
            parent = el.getparent()
            ptag = etree.QName(parent).localname if parent is not None else ""
            author = parent.get(_q("author")) or "" if ptag in ("ins", "del", "moveTo", "moveFrom") else ""
            if author:
                authors.add(author)
            if ptag in ("ins", "moveTo"):
                txt = _run_text(el, deleted=False)
                f.append(txt)
                if is_legal(author):
                    changed = changed or bool(txt.strip())
                    legal_authors.add(author)
                else:
                    o.append(txt)
            elif ptag in ("del", "moveFrom"):
                txt = _run_text(el, deleted=True)
                if is_legal(author):
                    o.append(txt)
                    changed = changed or bool(txt.strip())
                    legal_authors.add(author)
            else:
                txt = _run_text(el, deleted=False)
                o.append(txt)
                f.append(txt)
            for buf in open_c.values():
                buf.append(_run_text(el, deleted=ptag in ("del", "moveFrom")))
        ot, ft = "".join(o), "".join(f)
        if ot.strip() or ft.strip():
            m = _HEAD.match(ft) or _HEAD.match(ot)
            if m:
                heading = m.group(1).strip()[:60]
        if changed and ot.strip() != ft.strip():
            edits.append(Edit(no=len(edits) + 1, heading=heading, before=ot.strip(), after=ft.strip(),
                              authors=sorted(legal_authors)))
        orig_paras.append(ot)
        final_paras.append(ft)
        for buf in open_c.values():
            buf.append("\n")
    comments = []
    for cid, (author, txt) in cmap.items():
        if not is_legal(author) or not txt:
            continue
        comments.append(Comment(no=len(comments) + 1, heading=c_head.get(cid, ""),
                                anchor=re.sub(r"\s+", " ", "".join(anchors.get(cid, []))).strip()[:400], text=txt, author=author))
    return Markup(original="\n".join(orig_paras).strip(), final="\n".join(final_paras).strip(), edits=edits,
                  comments=comments, authors=sorted(authors | {a for a, _ in cmap.values()}))


__all__ = ["Comment", "Edit", "Markup", "parse"]
