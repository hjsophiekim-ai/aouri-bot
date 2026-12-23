"""문서별 변경추적본·클린본·변경 표시 PDF 와 묶음(zip) 파일.

각 문서는 자기 원본(docx 면 원본 양식, pdf·hwp 면 기본 프로그램의 검증된 DOCX 변환본) 위에 자기 수정안만 반영한다.
파일 생성은 기본 프로그램의 build_tracked_docs·PDF 생성기를 그대로 부른다.
"""
from __future__ import annotations

import base64
import io
import re
import zipfile
from typing import Any

from multidoc.bundle import DocPart
from multidoc.route import split_for

DOCX_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "문서"


def _own_clauses(clauses: list[Any], p: DocPart) -> list[Any]:
    """그 문서에 실제로 있는 조항만 — 묶음 전체 조항으로 변환본을 대조하면 과업내용서 변환본에 "제1조~제10조를 확인하지
    못했다" 는 잘못된 안내가 붙었다(2026-12-21 실측). 묶음 머리표에서 생긴 조항("[별첨1] 과업내용서")도 여기서 빠진다."""
    def canon(s: Any) -> str:
        return re.sub(r"[^0-9A-Za-z가-힣]", "", str(s or ""))
    body = canon(p.text)
    out = []
    for c in clauses or []:
        t = canon(c.get("text") if isinstance(c, dict) else getattr(c, "text", ""))
        if len(t) >= 15 and t[:120] in body:
            out.append(c)
    return out


def _doc_session(session: dict[str, Any], p: DocPart, rr: dict[str, Any]) -> dict[str, Any]:
    clauses = _own_clauses(rr.get("original_clauses") or session.get("original_clauses") or [], p)
    rr = {**rr, "original_clauses": clauses}
    return {
        "session_id": session.get("session_id"),
        "input": {"filename": p.filename},
        "text": p.text,
        "original_docx_b64": p.docx_b64 or None,
        "original_pdf_b64": p.pdf_b64 or None,
        "original_clauses": clauses,
        "review_result": rr,
    }


def build_one(session: dict[str, Any], review_result: dict[str, Any], parts: list[DocPart], index: int,
              kind: str, *, author: str | None = None) -> tuple[str, bytes, str, dict[str, Any]]:
    """(파일 이름, 내용, 형식, 정보). kind: redline / clean / pdf."""
    from runtime.review.delivery_docs import DEFAULT_AUTHOR, build_tracked_docs

    p = next(x for x in parts if x.index == index)
    rr = split_for(review_result, parts, index, str(session.get("text") or ""))
    # 변환본 대조는 그 문서의 조항만으로 — 두 번째 인자(review_result)가 세션 안의 것을 덮어쓰므로 같은 rr 을 넘긴다
    rr = {**rr, "original_clauses": _own_clauses(rr.get("original_clauses") or session.get("original_clauses") or [], p)}
    docs = build_tracked_docs(_doc_session(session, p, rr), rr, author=author or DEFAULT_AUTHOR)
    if docs is None:
        raise ValueError(f"{p.label}: 변경추적 기준 문서를 만들 수 없습니다")
    stem = p.filename.rsplit(".", 1)[0] if "." in p.filename else p.filename
    tag = f"{p.index:02d}_{_safe(p.label)}_{_safe(stem)}"
    if docs["source"].converted:
        tag += "_DOCX변환본"
    info = {"index": p.index, "label": p.label, "edits": len(rr.get("clause_results") or []),
            "final_blocked": bool(docs.get("final_blocked"))}
    if kind == "clean":
        if docs.get("final_blocked"):
            raise PermissionError(f"{p.label}: 검토서의 수정 문구가 Word 수정본에 반영되지 않아 클린본을 내보내지 않습니다")
        return f"clean_{tag}.docx", docs["clean"], DOCX_CT, info
    if kind == "pdf":
        out = b""
        if p.pdf_b64:
            try:
                from runtime.review.pdf_redline import build_pdf_redline

                out, _ = build_pdf_redline(base64.b64decode(p.pdf_b64), docs["redline"], author="법무팀", title=p.filename)
            except Exception:  # noqa: BLE001 - 아래 변경추적본 PDF 로 대신한다
                out = b""
        if not out:
            from runtime.review.docx_redline_pdf import build_docx_redline_pdf

            out = build_docx_redline_pdf(docs["redline"], title=f"변경추적본 — {p.label} ({p.filename})")
        return f"redline_{tag}.pdf", out, "application/pdf", info
    return f"redline_{tag}.docx", docs["redline"], DOCX_CT, info


def build_zip(session: dict[str, Any], review_result: dict[str, Any], parts: list[DocPart], kind: str,
              extra: list[tuple[str, bytes]] | None = None) -> tuple[bytes, list[dict[str, Any]]]:
    """모든 문서의 같은 종류 파일을 묶은 zip. 한 문서가 실패해도 나머지는 넣고 실패 사유를 안내 파일로 남긴다."""
    buf = io.BytesIO()
    infos: list[dict[str, Any]] = []
    notes: list[str] = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in parts:
            try:
                name, data, _ct, info = build_one(session, review_result, parts, p.index, kind)
                z.writestr(name, data)
                infos.append(info)
            except Exception as exc:  # noqa: BLE001 - 문서 하나 때문에 묶음 전체를 막지 않는다
                notes.append(f"- {p.label}({p.filename}): {exc}")
                infos.append({"index": p.index, "label": p.label, "error": str(exc)})
        for name, data in extra or []:
            z.writestr(name, data)
        if notes:
            z.writestr("00_안내.txt", "다음 문서는 파일을 만들지 못했습니다.\n" + "\n".join(notes) + "\n")
    return buf.getvalue(), infos


__all__ = ["build_one", "build_zip"]
