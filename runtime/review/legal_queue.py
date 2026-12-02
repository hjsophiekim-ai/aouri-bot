"""법무 승인 대기열과 쟁점 피드백(2026-12-02).

출력 품질 게이트나 필수 검증에 걸려 사업팀 전달이 보류된 전달본은 여기 모인다. 법무가 화면에서 사유를 보고
문장을 고쳐 승인하면, 그 승인본이 사업팀 다운로드로 나간다. 반려하면 계속 막힌다.

  · 같은 검토를 다시 돌려 전달본이 바뀌면(지문이 달라지면) 이전 승인은 무효가 되고 다시 대기로 돌아간다.
  · 보류되지 않은 전달본은 대기열을 거치지 않는다(종전처럼 바로 내려받는다).
  · 쟁점 피드백(맞음/틀림)은 보류 여부와 무관하게 어느 검토에든 남길 수 있다.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from runtime.db.sqlite import connection

PENDING, APPROVED, REJECTED = "pending", "approved", "rejected"
STATUSES = (PENDING, APPROVED, REJECTED)
_ALLOWED_STYLES = {"h", "p", "k", "m", "d", "b", "a"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fingerprint(sections: Any) -> str:
    return hashlib.sha256(json.dumps(sections, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _ensure(db_path: Path | None) -> None:
    from runtime.db.migrations import apply_migrations

    with connection(db_path) as conn:
        apply_migrations(conn, _now())


def _row(r: Any) -> dict[str, Any]:
    d = dict(r)
    for k in ("reasons_json", "gate_json", "sections_json", "approved_sections_json"):
        if k in d:
            d[k[:-5]] = json.loads(d.pop(k) or "null")
    return d


def validate_sections(sections: Any) -> list[list[Any]]:
    """[[제목, [[스타일, 문장], ...]], ...] 형식인지 — 법무가 고친 판도 화면·DOCX·PDF 가 같은 줄로 그린다."""
    if not isinstance(sections, list) or not sections:
        raise ValueError("sections 는 비어 있지 않은 목록이어야 합니다")
    out: list[list[Any]] = []
    for sec in sections:
        if not (isinstance(sec, (list, tuple)) and len(sec) == 2 and isinstance(sec[0], str) and isinstance(sec[1], list)):
            raise ValueError("각 절은 [제목, 줄 목록] 이어야 합니다")
        rows = []
        for row in sec[1]:
            if not (isinstance(row, (list, tuple)) and len(row) == 2 and row[0] in _ALLOWED_STYLES and isinstance(row[1], str)):
                raise ValueError(f"줄 형식 오류: {row!r}"[:200])
            if row[0] == "d":
                json.loads(row[1] or "[]")
            rows.append([row[0], row[1]])
        out.append([sec[0], rows])
    return out


def sync(session_id: str, meta: dict[str, Any] | None, *, filename: str = "", entity: str = "",
         db_path: Path | None = None) -> dict[str, Any] | None:
    """검토 직후 — 보류된 전달본이면 대기열에 넣는다(같은 판이 이미 있으면 그대로, 바뀌었으면 다시 대기)."""
    if not isinstance(meta, dict):
        return None
    dlv = meta.get("business_brief_delivery") or {}
    sections = meta.get("business_brief_sections")
    if not dlv.get("blocked") or not isinstance(sections, list):
        return None
    _ensure(db_path)
    fp = fingerprint(sections)
    brief = meta.get("business_brief") or {}
    now = _now()
    with connection(db_path) as conn:
        cur = conn.execute("SELECT brief_fingerprint, status FROM brief_review_queue WHERE session_id = ?",
                           (session_id,)).fetchone()
        args = (filename, entity, json.dumps(dlv.get("reasons") or [], ensure_ascii=False),
                json.dumps(dlv.get("quality_gate") or {}, ensure_ascii=False), str(brief.get("title") or ""),
                str(brief.get("verdict") or ""), json.dumps(sections, ensure_ascii=False), fp)
        if cur is None:
            conn.execute(
                "INSERT INTO brief_review_queue(session_id, filename, entity, reasons_json, gate_json, title, verdict, "
                "sections_json, brief_fingerprint, status, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (session_id, *args, PENDING, now, now))
        elif cur["brief_fingerprint"] != fp:
            # 다시 검토해 전달본이 바뀌었다 — 이전 승인·반려는 이 판에 해당하지 않는다
            conn.execute(
                "UPDATE brief_review_queue SET filename=?, entity=?, reasons_json=?, gate_json=?, title=?, verdict=?, "
                "sections_json=?, brief_fingerprint=?, status=?, approved_sections_json=NULL, reviewer=NULL, "
                "decided_at=NULL, note=NULL, updated_at=? WHERE session_id=?",
                (*args, PENDING, now, session_id))
        conn.commit()
    return get(session_id, db_path=db_path)


def list_queue(status: str | None = None, *, limit: int = 100, db_path: Path | None = None) -> list[dict[str, Any]]:
    _ensure(db_path)
    sql = ("SELECT session_id, filename, entity, status, created_at, updated_at, title, verdict, reasons_json, "
           "reviewer, decided_at FROM brief_review_queue")
    params: list[Any] = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END, updated_at DESC LIMIT ?"
    params.append(int(limit))
    with connection(db_path) as conn:
        return [_row(r) for r in conn.execute(sql, params).fetchall()]


def get(session_id: str, *, db_path: Path | None = None) -> dict[str, Any] | None:
    _ensure(db_path)
    with connection(db_path) as conn:
        r = conn.execute("SELECT * FROM brief_review_queue WHERE session_id = ?", (session_id,)).fetchone()
        if r is None:
            return None
        d = _row(r)
        d["feedback"] = [dict(x) for x in conn.execute(
            "SELECT item_no, item_title, verdict, comment, reviewer, created_at FROM issue_feedback "
            "WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()]
    return d


def decide(session_id: str, *, status: str, reviewer: str, note: str = "", sections: Any = None,
           expected_fingerprint: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """승인(고친 판이 있으면 그 판으로) 또는 반려. 법무가 보던 판이 그 사이 바뀌었으면 거절한다."""
    if status not in (APPROVED, REJECTED):
        raise ValueError("status 는 approved 또는 rejected")
    if not str(reviewer or "").strip():
        raise ValueError("승인·반려한 법무 담당자 이름이 필요합니다")
    cur = get(session_id, db_path=db_path)
    if cur is None:
        raise KeyError(session_id)
    if expected_fingerprint and expected_fingerprint != cur["brief_fingerprint"]:
        raise RuntimeError("검토가 다시 실행되어 전달본이 바뀌었습니다 — 새 판을 열어 다시 확인하십시오")
    approved = None
    if status == APPROVED:
        approved = validate_sections(sections) if sections is not None else cur["sections"]
    with connection(db_path) as conn:
        conn.execute(
            "UPDATE brief_review_queue SET status=?, approved_sections_json=?, reviewer=?, note=?, decided_at=?, "
            "updated_at=? WHERE session_id=?",
            (status, json.dumps(approved, ensure_ascii=False) if approved is not None else None, reviewer.strip(),
             note, _now(), _now(), session_id))
        conn.commit()
    return get(session_id, db_path=db_path) or {}


def approved_sections(session_id: str, meta: dict[str, Any] | None, *, db_path: Path | None = None) -> list[Any] | None:
    """사업팀에 내보낼 승인본 — 지금 전달본과 같은 판에 대한 승인이 있을 때만."""
    if not isinstance(meta, dict) or not isinstance(meta.get("business_brief_sections"), list):
        return None
    cur = get(session_id, db_path=db_path)
    if not cur or cur["status"] != APPROVED or cur["brief_fingerprint"] != fingerprint(meta["business_brief_sections"]):
        return None
    return cur.get("approved_sections")


def add_feedback(session_id: str, *, item_no: str, verdict: str, reviewer: str = "", item_title: str = "",
                 comment: str = "", brief_fingerprint: str = "", db_path: Path | None = None) -> dict[str, Any]:
    if verdict not in ("correct", "incorrect"):
        raise ValueError("verdict 는 correct 또는 incorrect")
    if not str(item_no or "").strip():
        raise ValueError("item_no 가 필요합니다")
    _ensure(db_path)
    now = _now()
    with connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO issue_feedback(session_id, brief_fingerprint, item_no, item_title, verdict, comment, reviewer, "
            "created_at) VALUES(?,?,?,?,?,?,?,?)",
            (session_id, brief_fingerprint, item_no.strip(), item_title, verdict, comment, reviewer, now))
        conn.commit()
        fid = cur.lastrowid
    return {"id": fid, "session_id": session_id, "item_no": item_no, "verdict": verdict, "created_at": now}


def list_feedback(session_id: str | None = None, *, db_path: Path | None = None) -> list[dict[str, Any]]:
    _ensure(db_path)
    with connection(db_path) as conn:
        if session_id:
            rows = conn.execute("SELECT * FROM issue_feedback WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM issue_feedback ORDER BY id DESC LIMIT 500").fetchall()
    return [dict(r) for r in rows]


__all__ = ["APPROVED", "PENDING", "REJECTED", "add_feedback", "approved_sections", "decide", "fingerprint", "get",
           "list_feedback", "list_queue", "sync", "validate_sections"]
