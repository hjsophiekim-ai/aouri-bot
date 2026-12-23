"""검토 결과(쟁점·수정안)를 문서별로 나눈다.

한 쟁점이 어느 문서의 것인지는 다음 순서로 정한다.
1. 고칠 문장(target_text·원문)이 들어 있는 문서 — 가장 확실하다.
2. 수정 위치·조항 표시에 문서 이름(과업내역서·특수조건 …)이 적힌 문서 — 원문 인용이 없는 신설 항.
3. 원문이 묶음 텍스트의 어느 문서 구간에 있는지.
4. 그 밖(별지 서식·문서 전체에 걸친 쟁점)은 기본 계약서.
"""
from __future__ import annotations

import copy
import re
from typing import Any

from multidoc.bundle import MAIN_ROLE, DocPart


def _norm(s: str) -> str:
    return re.sub(r"[\s\u00a0\u3000“”\"'‘’]+", "", str(s or ""))


def _ri(cr: dict[str, Any]) -> dict[str, Any]:
    ri = cr.get("redline_instruction")
    return ri if isinstance(ri, dict) else {}


def _names(p: DocPart) -> list[str]:
    stem = p.filename.rsplit(".", 1)[0] if "." in p.filename else p.filename
    out = [p.label, p.role]
    if len(stem) >= 3:
        out.append(stem)
    return [n for n in dict.fromkeys(out) if n]


def doc_of(cr: dict[str, Any], parts: list[DocPart], combined: str = "") -> int:
    """쟁점이 속한 문서 번호(1부터)."""
    if len(parts) < 2:
        return 1
    ri = _ri(cr)
    texts = [_norm(p.text) for p in parts]
    for probe in (ri.get("target_text"), cr.get("original_text")):
        k = _norm(probe)
        if len(k) >= 8:
            k = k[:80]
            hits = [p.index for p, t in zip(parts, texts) if k in t]
            if len(hits) == 1:
                return hits[0]
            if hits:
                # 같은 문장이 두 문서에 다 있으면 위치 표시로 가른다
                where = " ".join(str(x or "") for x in (ri.get("edit_location"), cr.get("display_path")))
                for p in parts:
                    if p.index in hits and p.role != MAIN_ROLE and any(n in where for n in _names(p)):
                        return p.index
                return hits[0]
    loc = str(ri.get("edit_location") or "")
    # 대상 문장 없이 조를 새로 넣는 수정("제20조 뒤에 제21조 신설")은 위치 표시의 조가 있는 문서로 — 제목에 '견적서' 가 들어 있다고
    # 견적서로 보내면 그 문서에는 제20조가 없어 보류된다(2026-12-21 실측: 문서 우선순위 조가 빠짐)
    if not _norm(ri.get("target_text")) and (ri.get("new_article") or re.search(r"신설|뒤에|다음에", loc)):
        named = [p.index for p in sorted((p for p in parts if p.role != MAIN_ROLE), key=lambda p: -len(p.label))
                 if any(n in loc for n in _names(p))]
        if named:
            return named[0]
        m = re.search(r"제\s*(\d+)\s*조", loc)
        if m:
            rx = re.compile(rf"(?m)^[\s.．·•]*제\s*{m.group(1)}\s*조")
            has = [p for p in parts if rx.search(p.text)]
            main = [p.index for p in has if p.role == MAIN_ROLE]
            if main or has:
                return (main or [has[0].index])[0]
        return next((p.index for p in parts if p.role == MAIN_ROLE), 1)
    where = " ".join(str(x or "") for x in (ri.get("edit_location"), cr.get("display_path"), cr.get("clause_title")))
    if re.search(r"별\s*지", str(ri.get("edit_location") or "")):
        return next((p.index for p in parts if p.role == MAIN_ROLE), 1)
    for p in sorted((p for p in parts if p.role != MAIN_ROLE), key=lambda p: -len(p.label)):
        if any(n in where for n in _names(p)):
            return p.index
    if combined:
        k = str(cr.get("original_text") or "").strip()[:60]
        pos = combined.find(k) if len(k) >= 8 else -1
        if pos >= 0:
            for p in parts:
                if p.start <= pos < max(p.end, p.start + 1):
                    return p.index
    return next((p.index for p in parts if p.role == MAIN_ROLE), 1)


def _tag(v: str, p: DocPart) -> str:
    """조항 표시에 문서 이름 붙이기 — 이름으로 시작하면 [이름] 으로 바꾸고, 중간에 이미 적혀 있으면("제6조 및 과업내역서 7.")
    그대로 둔다(이름만 지우면 "제6조 및  7." 처럼 깨진다)."""
    v = str(v or "").strip()
    if v.startswith(f"[{p.label}]"):
        return v
    for n in sorted(_names(p), key=len, reverse=True):
        if v.startswith(n):
            rest = re.sub(r"^[\s·:\-–—,]+", "", v[len(n):]).strip()
            return f"[{p.label}] {rest}".strip()
    if any(n in v for n in _names(p)):
        return v
    return f"[{p.label}] {v}".strip()


def label_review(review_result: dict[str, Any], parts: list[DocPart], combined: str = "") -> dict[str, Any]:
    """각 쟁점에 문서 번호·이름을 달고, 첨부 문서 쟁점의 조항 표시 앞에 [문서 이름] 을 붙인 사본."""
    rr = copy.deepcopy(review_result)
    if len(parts) < 2:
        return rr
    by = {p.index: p for p in parts}
    idmap: dict[str, DocPart] = {}
    for cr in rr.get("clause_results") or []:
        if not isinstance(cr, dict):
            continue
        p = by[doc_of(cr, parts, combined)]
        cr["multidoc_index"] = p.index
        cr["multidoc_label"] = p.label
        idmap[str(cr.get("clause_id") or "")] = p
        if p.role == MAIN_ROLE:
            continue
        path = str(cr.get("display_path") or "")
        if path.startswith(f"[{p.label}]"):
            continue
        loc = str(_ri(cr).get("edit_location") or "")
        # 엔진 조항 표시는 묶음 텍스트 기준이라 첨부 문서 항이 앞 문서 마지막 조로 읽힐 수 있다 — 문서 이름이 적힌 수정 위치를 우선한다
        src = loc if loc and any(loc.startswith(n) for n in _names(p)) else path
        cr["display_path"] = _tag(src, p)
    # 최종 지적 목록(검토서·전달본이 읽는 목록)의 조항 표시도 같이 맞춘다
    meta = rr.get("clause_meta") if isinstance(rr.get("clause_meta"), dict) else {}
    ff = meta.get("final_findings") if isinstance(meta.get("final_findings"), dict) else {}
    for key, items in ff.items():
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            p = idmap.get(str(it.get("clause_id") or it.get("finding_id") or ""))
            if p is None or p.role == MAIN_ROLE:
                continue
            for f in ("display_path", "clause_path", "location"):
                v = it.get(f)
                if isinstance(v, str) and v:
                    it[f] = _tag(v, p)
    rr.setdefault("clause_meta", meta)
    rr["multidoc"] = {"documents": [{"index": p.index, "label": p.label, "filename": p.filename, "role": p.role}
                                    for p in parts]}
    return rr


def split_for(review_result: dict[str, Any], parts: list[DocPart], index: int, combined: str = "") -> dict[str, Any]:
    """그 문서의 쟁점·수정안만 남긴 검토 결과(변경추적본·클린본용)."""
    rr = copy.deepcopy(review_result)
    keep = []
    for cr in rr.get("clause_results") or []:
        if not isinstance(cr, dict):
            continue
        k = cr.get("multidoc_index") or doc_of(cr, parts, combined)
        if int(k) == int(index):
            keep.append(cr)
    rr["clause_results"] = keep
    return rr


def counts(review_result: dict[str, Any]) -> dict[int, dict[str, int]]:
    """문서별 위험도 건수(중복 숨김·현행 유지 제외)."""
    out: dict[int, dict[str, int]] = {}
    for cr in review_result.get("clause_results") or []:
        if not isinstance(cr, dict) or cr.get("dedup_suppressed") or cr.get("keep_as_is"):
            continue
        k = int(cr.get("multidoc_index") or 1)
        t = str(cr.get("risk_tier") or "").upper() or "LOW"
        out.setdefault(k, {"HIGH": 0, "MEDIUM": 0, "LOW": 0})
        if t in out[k]:
            out[k][t] += 1
    return out


__all__ = ["counts", "doc_of", "label_review", "split_for"]
