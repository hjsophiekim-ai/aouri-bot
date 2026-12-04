from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

from runtime.ai.config import load_ai_config
from runtime.ai.factory import create_ai_provider, is_ai_enabled
from runtime.law.cache import JsonFileCache
from runtime.law.config import load_law_api_config
from runtime.law.search_service import LawSearchService
from runtime.questions.generator import generate_questions
from runtime.questions.model import question_to_dict
from runtime.services.query_service import ReviewInput, RuleQueryService
from runtime.review.clause_extraction import extract_clauses
from runtime.review.clause_level import build_clause_level_result


def transaction_type_for(clause_meta: dict | None, text: str) -> str:
    """거래 원형을 하나만 확정해 돌려준다.

    [2026-09-10 아키텍처 지시 항목 1] 검토가 이미 확정해 저장한
    `legal_state.transaction_type` 이 있으면 **재계산하지 않고** 그것을 쓴다.
    저장된 값이 없는 경로에서만 효과 프로파일로 계산한다.
    """
    if isinstance(clause_meta, dict):
        stored = clause_meta.get("legal_state")
        if isinstance(stored, dict) and str(stored.get("transaction_type") or "").strip():
            return str(stored["transaction_type"])
    try:
        from runtime.review.clause_effect import build_effect_profile

        body = str(text or "")
        if not body.strip():
            return ""
        return build_effect_profile(text=body, clauses=extract_clauses(body)[0] or []).archetype
    except Exception:
        return ""


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SESSIONS_DIR = DATA_DIR / "question_sessions"
RULES_RESOURCE_PATH = Path(__file__).resolve().parents[1] / "resources" / "review_rules_master.json"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rules_sha256() -> str:
    b = RULES_RESOURCE_PATH.read_bytes()
    return sha256(b).hexdigest()


@dataclass
class QuestionSession:
    session_id: str
    created_at: str
    updated_at: str
    rules_sha256: str
    input: dict[str, Any]
    extraction: dict[str, Any]
    classification: dict[str, Any]
    detected_rule_ids: list[str]
    questions: list[dict[str, Any]]
    answers: dict[str, Any]
    review_result: dict[str, Any] | None


def _session_path(session_id: str) -> Path:
    return SESSIONS_DIR / f"{session_id}.json"


def save_session(doc: dict[str, Any]) -> None:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    p = _session_path(doc["session_id"])
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def load_session(session_id: str) -> dict[str, Any]:
    p = _session_path(session_id)
    return json.loads(p.read_text(encoding="utf-8"))


def create_session(
    service: RuleQueryService,
    entity: str,
    contract_type: str,
    filename: str | None,
    extraction: dict[str, Any],
    text: str,
    classification: dict[str, Any],
    review_focus: str | None = None,
    intake: dict[str, Any] | None = None,
    source: str = "upload",
    question_plan: Any = None,
) -> dict[str, Any]:
    bundle = build_clause_level_result(
        service=service,
        entity=str(entity),
        contract_type=str(contract_type),
        text=str(text),
        filename=str(filename) if isinstance(filename, str) else None,
        answers=None,
        review_focus=review_focus,
        law_service=None,
        ai_provider=None,
        ai_model=None,
        ai_timeout_sec=None,
        ai_max_tokens=None,
        ai_temperature=None,
        max_clause_law_items=0,
    )
    original_clauses = [
        {
            "clause_id": c.clause_id,
            "article_number": c.article_number,
            "paragraph_number": c.paragraph_number,
            "item_number": c.item_number,
            "subitem_number": c.subitem_number,
            "display_path": c.display_path,
            "parent_clause_id": c.parent_clause_id,
            "context_text": c.context_text,
            "clause_title": c.title,
            "text": c.text,
        }
        for c in (bundle.clauses or [])
    ]
    pre = bundle.review
    detected_ids = [r.get("rule_id") for r in pre.get("matched_rules", []) if isinstance(r.get("rule_id"), str)]
    _detailed_profile = bundle.meta.get("detailed_contract_profile") if isinstance(bundle.meta, dict) else None
    _canonical_type_code = str(_detailed_profile.get("contract_type") or "") if isinstance(_detailed_profile, dict) else ""
    # 유형 기반 질문 게이트는 canonical 유형으로 부른다(v17 원칙).
    _cs = bundle.meta.get("canonical_state") if isinstance(bundle.meta, dict) else None
    if isinstance(_cs, dict) and str(_cs.get("contract_type") or "").strip():
        _canonical_type_code = str(_cs["contract_type"])
    _question_gate: dict[str, Any] = {}
    qs = generate_questions(
        entity=entity,
        contract_type=contract_type,
        detected_rule_ids=detected_ids,
        law_topics=None,
        contract_text=text,
        clause_results=bundle.clause_results,
        max_questions=5,
        review_focus=review_focus,
        contract_type_code=_canonical_type_code,
        gate_report=_question_gate,
        # 2026-09-30 — 파일 업로드 경로만 AI 질문 계획과 거래 원형 게이트 없이
        # 질문을 만들어, 키워드 탐지 하나가 질문을 정했다(한글날 제품개발 계약에
        # 위탁매매 질문 5개). 텍스트 입력 경로와 같은 두 겹 방어를 건다.
        question_plan=question_plan,
        transaction_type=transaction_type_for(
            bundle.meta if isinstance(bundle.meta, dict) else None, text,
        ),
    )

    now = _utc_now_iso()
    session_id = uuid4().hex
    doc = {
        "session_id": session_id,
        "created_at": now,
        "updated_at": now,
        "rules_sha256": _rules_sha256(),
        "source": source,
        "input": {"filename": filename, "review_focus": (review_focus or None)},
        "intake": dict(intake or {}),
        "extraction": dict(extraction),
        "classification": dict(classification),
        "detected_rule_ids": detected_ids,
        "questions": [question_to_dict(q) for q in qs],
        "question_gate": _question_gate,
        "answers": {},
        "review_result": None,
        "original_clauses": original_clauses,
        "text": text,
        "entity": entity,
        "contract_type": contract_type,
    }
    save_session(doc)
    return doc


def create_text_session(
    *,
    entity: str,
    contract_type: str,
    filename: str | None,
    text: str,
    review_focus: str | None,
    extraction: dict[str, Any] | None = None,
    classification: dict[str, Any] | None = None,
    detected_rule_ids: list[str] | None = None,
    questions: list[dict[str, Any]] | None = None,
    intake: dict[str, Any] | None = None,
    source: str = "api_text",
) -> dict[str, Any]:
    now = _utc_now_iso()
    session_id = uuid4().hex
    clauses, _ = extract_clauses(str(text or ""))
    original_clauses = [
        {
            "clause_id": c.clause_id,
            "article_number": c.article_number,
            "paragraph_number": c.paragraph_number,
            "item_number": c.item_number,
            "subitem_number": c.subitem_number,
            "display_path": c.display_path,
            "parent_clause_id": c.parent_clause_id,
            "context_text": c.context_text,
            "clause_title": c.title,
            "text": c.text,
        }
        for c in (clauses or [])
    ]
    doc = {
        "session_id": session_id,
        "created_at": now,
        "updated_at": now,
        "rules_sha256": _rules_sha256(),
        "source": source,
        "input": {"filename": filename, "review_focus": (review_focus or None)},
        "intake": dict(intake or {}),
        "extraction": dict(extraction or {"success": True, "method": "api_text"}),
        "classification": dict(classification or {"entity": entity, "contract_type": contract_type}),
        "detected_rule_ids": [str(x) for x in (detected_rule_ids or []) if isinstance(x, str) and x.strip()],
        "questions": list(questions or []),
        "answers": {},
        "review_result": None,
        "review_result_sig": None,
        "review_result_fast": None,
        "review_result_fast_sig": None,
        "original_clauses": original_clauses,
        "text": str(text or ""),
        "entity": str(entity or "all"),
        "contract_type": str(contract_type or "all"),
    }
    save_session(doc)
    return doc


def _merge_review_focus_with_answers(doc: dict[str, Any], answers: dict[str, Any]) -> str | None:
    """Append the user's question answers as readable Q&A text to review_focus.

    review_focus is read directly by the AI deep-review prompt (see
    clause_level.build_clause_level_result), so folding the answers in here
    (rather than only passing the raw {question_id: value} answers dict) makes
    sure the LLM actually sees what each answer means, not just an opaque id.
    Idempotent: always rebuilds from the original (pre-answer) review_focus so
    repeated calls don't duplicate the Q&A block.
    """
    inp = doc.get("input") if isinstance(doc.get("input"), dict) else {}
    base = inp.get("review_focus_base")
    if not isinstance(base, str):
        base = inp.get("review_focus")
        if isinstance(base, str):
            inp["review_focus_base"] = base
    base = base or ""

    q_by_id = {
        q.get("question_id"): q
        for q in (doc.get("questions") or [])
        if isinstance(q, dict) and isinstance(q.get("question_id"), str)
    }
    lines: list[str] = []
    for qid, val in (answers or {}).items():
        ans_str = str(val).strip() if val is not None else ""
        if not ans_str:
            continue
        q = q_by_id.get(qid)
        title = q.get("title") if isinstance(q, dict) and isinstance(q.get("title"), str) else qid
        lines.append(f"- {title}: {ans_str}")

    if not lines:
        return base or None
    qa_block = "[사용자 확인 답변]\n" + "\n".join(lines)
    merged = f"{base}\n\n{qa_block}" if base else qa_block
    inp["review_focus"] = merged
    doc["input"] = inp
    return merged


def save_answers(session_id: str, answers: dict[str, Any]) -> dict[str, Any]:
    doc = load_session(session_id)
    doc["answers"] = dict(answers)
    _merge_review_focus_with_answers(doc, answers)
    doc["updated_at"] = _utc_now_iso()
    save_session(doc)
    return doc


#: 검토 엔진 지문. 캐시 시그니처에 포함되어, **코드가 바뀌면 캐시가 자동으로
#: 무효화**된다. 이것이 없으면 같은 문서·같은 세션은 엔진을 아무리 고쳐도
#: 예전에 저장된 결과(REVIEW_FAILED 포함)를 그대로 돌려주어, 사용자가 재시도해도
#: 똑같은 실패만 반복된다(2026-09-09 실측: 공사도급계약 수정본 생성 실패).
#:
#: runtime/review 소스의 내용 해시라서 수동 관리가 필요 없다 — 룰·게이트·
#: 정규식 중 무엇이 바뀌어도 값이 달라진다.
_REVIEW_ENGINE_DIR = Path(__file__).resolve().parents[1] / "review"


@lru_cache(maxsize=1)
def _review_engine_fingerprint() -> str:
    h = sha256()
    for f in sorted(_REVIEW_ENGINE_DIR.rglob("*.py")):
        try:
            h.update(f.name.encode("utf-8"))
            h.update(f.read_bytes())
        except OSError:
            continue
    return h.hexdigest()[:16]


def run_review_with_session(
    service: RuleQueryService, session_id: str, *, force: bool = False, stage: str = "full",
) -> dict[str, Any]:
    """stage='first': 사내변호사 엔진의 1차 검토만 돌려 화면에 먼저 보여 줄 결과(정본은 stage='full').
    1차 결과는 review_result_first 에만 두고 정본(review_result)·다운로드에는 쓰지 않는다."""
    from runtime.review import counsel_engine as _counsel_mod

    first_only = stage == "first" and _counsel_mod.should_run()[0]
    _rk, _sk = ("review_result_first", "review_result_first_sig") if first_only else ("review_result", "review_result_sig")
    doc = load_session(session_id)
    text = doc.get("text", "") or ""
    entity = doc.get("entity", "all")
    contract_type = doc.get("contract_type", "all")
    filename = (doc.get("input") or {}).get("filename")
    review_focus = (doc.get("input") or {}).get("review_focus")
    answers = doc.get("answers") or {}
    base_sig = sha256(
        json.dumps(
            {
                "entity": entity,
                "contract_type": contract_type,
                "filename": filename,
                "text_sha256": sha256(str(text).encode("utf-8", errors="replace")).hexdigest(),
                "answers": answers if isinstance(answers, dict) else {},
                "review_focus": review_focus if isinstance(review_focus, str) else None,
                "mode": "deep-first" if first_only else "deep",
                "engine": _review_engine_fingerprint(),
                "rules": _rules_sha256(),
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    # force=True 는 사용자가 명시적으로 재계산을 요청한 경우(다운로드의
    # rebuild=true)다 — 이때 캐시를 반환하면 "다시 눌러도 같은 실패"가 된다.
    if (
        not force
        and isinstance(doc.get(_rk), dict)
        and doc.get(_sk) == base_sig
    ):
        return doc[_rk]
    law_cfg = load_law_api_config()
    law_cache = JsonFileCache(path=DATA_DIR / "law_cache.json")
    law_service = LawSearchService(cfg=law_cfg, cache=law_cache) if law_cfg.enabled and law_cfg.api_key else None
    cfg = load_ai_config()
    ai_provider = create_ai_provider(cfg) if is_ai_enabled(cfg) else None
    # [사내변호사 엔진, 2026-12-03] 데모·업로드 세션 검토도 사내변호사 엔진이 정본이다. 이 엔진을 쓸 때는 기존 엔진의 조항별
    # AI 호출을 끄고(같은 계약을 두 번 읽히지 않는다), 업로드한 docx 원본을 넘겨 별첨 이미지(표)까지 읽게 한다.
    _use_counsel = _counsel_mod.should_run()[0]
    _src_docx = None
    if _use_counsel and doc.get("original_docx_b64"):
        try:
            import base64 as _b64

            _src_docx = _b64.b64decode(doc["original_docx_b64"])
        except Exception:  # noqa: BLE001
            _src_docx = None
    _legacy_ai = None if _use_counsel else ai_provider
    with _counsel_mod.stage("first" if first_only else "full"):
      bundle = build_clause_level_result(
        service=service,
        entity=str(entity),
        contract_type=str(contract_type),
        text=str(text),
        filename=str(filename) if isinstance(filename, str) else None,
        answers=answers if isinstance(answers, dict) else None,
        review_focus=review_focus if isinstance(review_focus, str) else None,
        # 이 세션에서 담당자에게 실제로 나간 질문 — Final Consistency Gate 가
        # "사전질문이 해당 거래구조에 맞는가" 를 확인한다(2026-09-16 지시 9항).
        asked_questions=doc.get("questions") if isinstance(doc.get("questions"), list) else None,
        margin_annotations=((doc.get("extraction") or {}).get("margin_annotations")
                            if isinstance(doc.get("extraction"), dict) else None),
        law_service=law_service,
        ai_provider=_legacy_ai,
        ai_model=cfg.model if _legacy_ai else None,
        ai_timeout_sec=cfg.timeout_sec if _legacy_ai else None,
        # Hybrid AI review schema (5-step reasoning + original_text_quote/
        # party_obligations/our_company_risk per item) needs more output
        # budget per chunk than the older rewrite-only schema did.
        ai_max_tokens=min(max(cfg.max_tokens, 4000), 8000) if _legacy_ai else None,
        ai_temperature=cfg.temperature if _legacy_ai else None,
        max_clause_law_items=2,
        source_docx_bytes=_src_docx,
        counsel_engine=_use_counsel,
      )
    result = dict(bundle.review)
    result["clause_results"] = bundle.clause_results
    result["clause_meta"] = bundle.meta
    original_clauses = doc.get("original_clauses")
    if not isinstance(original_clauses, list) or not original_clauses:
        original_clauses = [
            {
                "clause_id": c.clause_id,
                "article_number": c.article_number,
                "paragraph_number": c.paragraph_number,
                "item_number": c.item_number,
                "subitem_number": c.subitem_number,
                "display_path": c.display_path,
                "parent_clause_id": c.parent_clause_id,
                "context_text": c.context_text,
                "clause_title": c.title,
                "text": c.text,
            }
            for c in (bundle.clauses or [])
        ]
        doc["original_clauses"] = original_clauses
    result["original_clauses"] = original_clauses
    # 변경추적본을 한 번 만들어 수정안이 실제로 들어갔는지(적용·보류) 남기고, 그 결과로 화면 검토의견서를 다시 만든다 —
    # 화면이 "반영" 이라고 한 수정안이 Word 파일에 없는 일이 없게(2026-11-02 지시 3·6항).
    from runtime.review.delivery_docs import finalize_review_meta

    finalize_review_meta(doc, result)
    meta_ai = (bundle.meta.get("ai") if isinstance(bundle.meta, dict) else None) if isinstance(bundle.meta, dict) else None
    ai_enabled = bool(ai_provider) and is_ai_enabled(cfg)
    ai_used = bool(isinstance(meta_ai, dict) and meta_ai.get("used"))
    result["ai"] = {
        "enabled": ai_enabled,
        "provider": "openai" if ai_enabled else "mock",
        "model": cfg.model,
        "used": ai_used,
        "detail": meta_ai,
    }
    _ce = bundle.meta.get("counsel_engine") if isinstance(bundle.meta, dict) else None
    if isinstance(_ce, dict):
        result["ai"]["counsel_engine"] = _ce
        if _ce.get("used"):
            result["ai"].update({"enabled": True, "used": True, "provider": _ce.get("provider"), "model": _ce.get("model")})
    if first_only:
        result["review_stage"] = "first"
    doc[_rk] = result
    doc[_sk] = base_sig
    doc["updated_at"] = _utc_now_iso()
    save_session(doc)
    return result


def run_review_with_session_fast(
    service: RuleQueryService, session_id: str, *, force: bool = False,
) -> dict[str, Any]:
    doc = load_session(session_id)
    text = doc.get("text", "") or ""
    entity = doc.get("entity", "all")
    contract_type = doc.get("contract_type", "all")
    filename = (doc.get("input") or {}).get("filename")
    review_focus = (doc.get("input") or {}).get("review_focus")
    answers = doc.get("answers") or {}
    base_sig = sha256(
        json.dumps(
            {
                "entity": entity,
                "contract_type": contract_type,
                "filename": filename,
                "text_sha256": sha256(str(text).encode("utf-8", errors="replace")).hexdigest(),
                "answers": answers if isinstance(answers, dict) else {},
                "review_focus": review_focus if isinstance(review_focus, str) else None,
                "mode": "fast",
                "engine": _review_engine_fingerprint(),
                "rules": _rules_sha256(),
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    if (
        not force
        and isinstance(doc.get("review_result_fast"), dict)
        and doc.get("review_result_fast_sig") == base_sig
    ):
        return doc["review_result_fast"]

    bundle = build_clause_level_result(
        service=service,
        entity=str(entity),
        contract_type=str(contract_type),
        text=str(text),
        filename=str(filename) if isinstance(filename, str) else None,
        answers=answers if isinstance(answers, dict) else None,
        review_focus=review_focus if isinstance(review_focus, str) else None,
        # 이 세션에서 담당자에게 실제로 나간 질문 — Final Consistency Gate 가
        # "사전질문이 해당 거래구조에 맞는가" 를 확인한다(2026-09-16 지시 9항).
        asked_questions=doc.get("questions") if isinstance(doc.get("questions"), list) else None,
        margin_annotations=((doc.get("extraction") or {}).get("margin_annotations")
                            if isinstance(doc.get("extraction"), dict) else None),
        law_service=None,
        ai_provider=None,
        ai_model=None,
        ai_timeout_sec=None,
        ai_max_tokens=None,
        ai_temperature=None,
        max_clause_law_items=0,
    )
    result = dict(bundle.review)
    result["clause_results"] = bundle.clause_results
    result["clause_meta"] = bundle.meta
    original_clauses = doc.get("original_clauses")
    if not isinstance(original_clauses, list) or not original_clauses:
        original_clauses = [
            {
                "clause_id": c.clause_id,
                "article_number": c.article_number,
                "paragraph_number": c.paragraph_number,
                "item_number": c.item_number,
                "subitem_number": c.subitem_number,
                "display_path": c.display_path,
                "parent_clause_id": c.parent_clause_id,
                "context_text": c.context_text,
                "clause_title": c.title,
                "text": c.text,
            }
            for c in (bundle.clauses or [])
        ]
        doc["original_clauses"] = original_clauses
    result["original_clauses"] = original_clauses
    result["law_search"] = {
        "enabled": False,
        "note": "fast_mode",
        "queries": [],
        "results": {"laws": [], "precedents": [], "interpretations": [], "admin_rules": [], "local_ordinances": []},
        "errors": [],
    }
    result["ai"] = {
        "enabled": False,
        "provider": "mock",
        "model": None,
        "used": False,
        "detail": {"enabled": False, "used": False, "selected_clause_ids": [], "selected_count": 0},
    }
    doc["review_result_fast"] = result
    doc["review_result_fast_sig"] = base_sig
    doc["updated_at"] = _utc_now_iso()
    save_session(doc)
    return result

