"""여러 문서 계약 검토 서버(추가 기능) — 기본 프로그램은 고치지 않는다.

기본 서버의 요청 처리기(create_handler)를 그대로 물려받아, 아래만 덧붙이거나 가로챈다.
- GET  /multi                         여러 파일을 첨부하는 데모 화면(기본 데모 화면 + 다중 첨부)
- POST /multi/api/upload              여러 파일 업로드 → 묶음 세션 생성
- GET  /multi/api/documents           세션의 문서 목록·문서별 쟁점 수
- POST /multi/api/download            문서별(index) 또는 묶음(zip) 변경추적본·클린본·PDF
- POST /api/question_sessions/<id>/review   묶음 세션이면 결과에 문서 표시를 붙여 돌려주고 저장한다
그 밖의 요청(질문·검토·사업팀 전달본 다운로드 등)은 기본 서버 처리 그대로다.

    python -m multidoc.server --port 8801
"""
from __future__ import annotations

import argparse
import io
import json
import re
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from runtime.api import server as base
from runtime.questions.storage import create_session, load_session, save_session

from multidoc.bundle import MAIN_ROLE, combine, parts_of, read_files, review_request
from multidoc.outputs import build_one, build_zip
from multidoc.route import counts, label_review

_RX_REVIEW = re.compile(r"^/api/question_sessions/([^/]+)/review$")


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], list[tuple[str, bytes]]]:
    """multipart/form-data → (일반 칸, [(파일 이름, 내용)]). 파일 내용 끝의 구분 줄바꿈만 정확히 떼어 낸다."""
    m = re.search(r'boundary="?([^";]+)"?', content_type)
    if not m:
        raise ValueError("missing boundary")
    delim = b"--" + m.group(1).encode("latin-1")
    fields: dict[str, str] = {}
    files: list[tuple[str, bytes]] = []
    for chunk in body.split(delim)[1:]:
        if chunk.startswith(b"--"):
            break
        if chunk.startswith(b"\r\n"):
            chunk = chunk[2:]
        if chunk.endswith(b"\r\n"):
            chunk = chunk[:-2]
        head, sep, content = chunk.partition(b"\r\n\r\n")
        if not sep:
            continue
        h = head.decode("utf-8", errors="replace")
        name = re.search(r'name="([^"]*)"', h)
        fn = re.search(r'filename="([^"]*)"', h)
        if fn is not None:
            if fn.group(1) and content:
                files.append((fn.group(1), content))
        elif name:
            fields[name.group(1)] = content.decode("utf-8", errors="replace")
    return fields, files


def _is_multi(session: dict[str, Any]) -> bool:
    return len((session.get("multidoc") or {}).get("documents") or []) >= 2


def make_handler(service: Any) -> type:
    Base = base.create_handler(service)

    class MultiDocHandler(Base):  # type: ignore[misc, valid-type]
        # ── GET ──────────────────────────────────────────────────────────────
        def do_GET(self) -> None:  # noqa: N802
            u = urlparse(self.path)
            if u.path in ("", "/"):
                # 이 서버(8801)의 첫 화면은 여러 파일을 첨부하는 데모 화면 — 기본 프로그램의 첫 화면(규칙 조회)은 /admin 으로 그대로 열린다
                self.send_response(302)
                self.send_header("Location", "/multi" + (f"?{u.query}" if u.query else ""))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if u.path in ("/multi", "/multi/"):
                from multidoc.ui import MULTI_DEMO_HTML

                base._html_response(self, MULTI_DEMO_HTML)
                return
            if u.path == "/multi/api/documents":
                sid = (parse_qs(u.query).get("session_id") or [""])[0]
                try:
                    session = load_session(sid)
                except Exception as exc:  # noqa: BLE001
                    base._json_response(self, HTTPStatus.NOT_FOUND, {"error": str(exc)})
                    return
                parts = parts_of(session)
                rr = session.get("review_result") if isinstance(session.get("review_result"), dict) else {}
                c = counts(rr) if rr else {}
                base._json_response(self, HTTPStatus.OK, {"documents": [
                    {"index": p.index, "label": p.label, "role": p.role, "filename": p.filename, "kind": p.kind,
                     "chars": len(p.text), "counts": c.get(p.index, {"HIGH": 0, "MEDIUM": 0, "LOW": 0})} for p in parts]})
                return
            super().do_GET()

        # ── POST ─────────────────────────────────────────────────────────────
        def do_POST(self) -> None:  # noqa: N802
            u = urlparse(self.path)
            if u.path == "/multi/api/upload":
                self._multi_upload()
                return
            if u.path == "/multi/api/download":
                self._multi_download()
                return
            m = _RX_REVIEW.match(u.path)
            if m:
                try:
                    session = load_session(m.group(1))
                except Exception:  # noqa: BLE001 - 기본 처리에 맡긴다
                    session = {}
                if _is_multi(session):
                    self._labeled_review(m.group(1), first=("stage=first" in (u.query or "")))
                    return
            super().do_POST()

        def _labeled_review(self, sid: str, *, first: bool) -> None:
            """기본 검토 처리의 응답을 받아 문서 표시를 붙이고, 정본 결과는 세션에도 저장한다."""
            real = self.wfile
            buf = io.BytesIO()
            self.wfile = buf
            try:
                super().do_POST()
                try:
                    self.wfile.flush()
                except Exception:  # noqa: BLE001
                    pass
            finally:
                self.wfile = real
            raw = buf.getvalue()
            head, _, body = raw.partition(b"\r\n\r\n")
            status_line = head.split(b"\r\n", 1)[0].decode("latin-1", errors="replace")
            code = int(status_line.split()[1]) if len(status_line.split()) > 1 else 200
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception:  # noqa: BLE001 - JSON 이 아니면 그대로 돌려준다
                self.wfile.write(raw)
                return
            session = load_session(sid)
            parts = parts_of(session)
            combined = str(session.get("text") or "")
            rev = data.get("review") if isinstance(data.get("review"), dict) else data
            if isinstance(rev, dict) and isinstance(rev.get("clause_results"), list):
                lab = label_review(rev, parts, combined)
                if isinstance(data.get("review"), dict):
                    data["review"] = lab
                else:
                    data = lab
                key = "review_result_first" if first else "review_result"
                if isinstance(session.get(key), dict):
                    session[key] = label_review(session[key], parts, combined)
                    save_session(session)
            base._json_response(self, code, data)

        def _multi_upload(self) -> None:
            ct = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in ct:
                base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": "multipart/form-data required"})
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                fields, files = parse_multipart(ct, self.rfile.read(n) if n > 0 else b"")
                if not files:
                    base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": "파일을 하나 이상 첨부해 주세요"})
                    return
                parts, failed = read_files(files)
                if not parts:
                    base._json_response(self, HTTPStatus.OK, {
                        "status": "REVIEW_FAILED_TEXT_EXTRACTION", "failed": failed,
                        "extraction": {"success": False, "error": "; ".join(f"{f['filename']}: {f['error']}" for f in failed)}})
                    return
                entity = (fields.get("entity") or "").strip() or None
                contract_type = (fields.get("contract_type") or "").strip() or None
                focus = (fields.get("review_focus") or "").strip()
                combined = combine(parts) if len(parts) > 1 else parts[0].text
                req = review_request(parts)
                # 편입 문서(견적서 등)와 계약서의 지급조건·제외 범위·금액 차이를 요청으로 덧붙인다 — 엔진이 반드시 답한다
                from multidoc.crosscheck import cross_check
                xs = cross_check(parts) if len(parts) > 1 else []
                if xs:
                    req = "\n".join([req] + [f"[문서 교차 확인] {x}" for x in xs])
                review_focus = "\n".join(x for x in (focus, req) if x) or None
                main = next((p for p in parts if p.role == MAIN_ROLE), parts[0])
                cls = base.classify(entity, contract_type, main.text, main.filename)
                filename = main.filename if len(parts) == 1 else f"{main.filename} 외 {len(parts) - 1}건"
                session = create_session(
                    service=service, entity=cls.entity, contract_type=cls.contract_type, filename=filename,
                    extraction={"success": True, "method": "multidoc", "text_length": len(combined),
                                "margin_annotations": [a for p in parts for a in p.extra.get("margin_annotations") or []]},
                    text=combined,
                    classification={"entity": cls.entity, "contract_type": cls.contract_type,
                                    "entity_source": cls.entity_source, "contract_type_source": cls.contract_type_source,
                                    "is_inferred": cls.is_inferred},
                    review_focus=review_focus, intake={}, source="upload",
                    question_plan=base._build_question_plan(entity=cls.entity, contract_type=cls.contract_type,
                                                            text=combined, review_focus=review_focus, max_questions=5),
                )
                session["multidoc"] = {"documents": [p.to_dict() for p in parts], "user_focus": focus}
                if len(parts) == 1:
                    # 한 문서면 기본 프로그램과 똑같이 — 원본을 세션에 두어 기본 다운로드도 그대로 쓴다
                    if parts[0].docx_b64:
                        session["original_docx_b64"] = parts[0].docx_b64
                    elif parts[0].pdf_b64:
                        session["original_pdf_b64"] = parts[0].pdf_b64
                save_session(session)
                base._json_response(self, HTTPStatus.OK, {
                    "filename": filename,
                    "extraction": {"success": True, "method": "multidoc", "text_length": len(combined),
                                   "preview": combined[:200] + ("…" if len(combined) > 200 else "")},
                    "classification": {"entity": cls.entity, "contract_type": cls.contract_type,
                                       "entity_source": cls.entity_source,
                                       "contract_type_source": cls.contract_type_source, "is_inferred": cls.is_inferred},
                    "question_session_id": session["session_id"],
                    "detected_rule_ids": session["detected_rule_ids"],
                    "questions": session["questions"],
                    "review_focus": focus or None,
                    "documents": [{"index": p.index, "label": p.label, "role": p.role, "filename": p.filename,
                                   "kind": p.kind, "chars": len(p.text)} for p in parts],
                    "failed": failed,
                })
            except Exception as exc:  # noqa: BLE001
                base._json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR, {"error": base.sanitize_error_message(str(exc))})

        def _multi_download(self) -> None:
            try:
                n = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}
                session = load_session(str(body.get("session_id") or ""))
            except Exception as exc:  # noqa: BLE001
                base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            kind = str(body.get("kind") or "redline")
            if kind not in ("redline", "clean", "pdf"):
                base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": "kind 는 redline·clean·pdf 중 하나"})
                return
            rr = session.get("review_result")
            if not (isinstance(rr, dict) and isinstance(rr.get("clause_results"), list)):
                base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": "검토가 끝난 뒤에 내려받을 수 있습니다"})
                return
            parts = parts_of(session)
            if not parts:
                base._json_response(self, HTTPStatus.BAD_REQUEST, {"error": "여러 문서 세션이 아닙니다"})
                return
            rr = label_review(rr, parts, str(session.get("text") or ""))
            try:
                idx = body.get("index")
                if idx:
                    name, data, ctype, _info = build_one(session, rr, parts, int(idx), kind)
                    base._binary_response(self, HTTPStatus.OK, data, filename=name, content_type=ctype)
                    return
                data, _infos = build_zip(session, rr, parts, kind)
                title = {"redline": "변경추적본", "clean": "클린본", "pdf": "변경추적본_PDF"}[kind]
                base._binary_response(self, HTTPStatus.OK, data, filename=f"aouribot_{title}_문서{len(parts)}건.zip",
                                      content_type="application/zip")
            except PermissionError as exc:
                base._json_response(self, HTTPStatus.CONFLICT, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                base._json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR,
                                    {"error": "파일 생성 실패", "detail": base.sanitize_error_message(str(exc))})

    return MultiDocHandler


def run(host: str = "127.0.0.1", port: int = 8801) -> None:
    loader = base.RuleLoader()
    loader.load()
    service = base.RuleQueryService(loader)
    httpd = ThreadingHTTPServer((host, port), make_handler(service))
    print(f"[AouriBot 여러 문서 검토] http://{host}:{port}/multi")
    httpd.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8801)
    a = ap.parse_args()
    from runtime.ai.dotenv import ensure_dotenv_loaded

    ensure_dotenv_loaded()
    run(a.host, a.port)


if __name__ == "__main__":
    main()
