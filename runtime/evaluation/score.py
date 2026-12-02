"""케이스 하나를 엔진으로 돌리고 기대값과 대조해 점수를 낸다(eval/README.md 의 판정 방식)."""
from __future__ import annotations

import logging
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from runtime.evaluation.cases import Case, read_source

WEIGHTS = {"must_find": 50.0, "requests": 20.0, "must_not": 15.0, "role": 15.0}
_LEVEL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


@dataclass
class CaseResult:
    id: str
    type: str
    split: str
    score: float = 0.0
    parts: dict[str, float | None] = field(default_factory=dict)
    found: list[str] = field(default_factory=list)
    found_internal_only: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)
    must_not_hits: list[str] = field(default_factory=list)
    requests_ok: list[str] = field(default_factory=list)
    requests_bad: list[str] = field(default_factory=list)
    role_ok: bool | None = None
    gate_counts: dict[str, int] = field(default_factory=dict)
    gate_total: int = 0
    delivery_blocked: bool = False
    seconds: float = 0.0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _k(text: str) -> str:
    return re.sub(r"[\s·∙•‧ㆍ·]+", "", _s(text)).lower()


def _group_hit(groups: list[list[str]], text_key: str) -> bool:
    return any(g and all(_k(t) in text_key for t in g) for g in groups or [])


def _art_keys(text: str) -> set[str]:
    from runtime.review.output_quality_gate import _refs

    keys = {k for k, _ in _refs(text)}
    keys |= {"en" + str(int(m.group(1))) for m in re.finditer(r"\b(?:Article|Section)\s+(\d+)", _s(text), re.I)}
    return keys


# ── 엔진 실행 ────────────────────────────────────────────────────────────────

_SERVICE = None


def _service():
    global _SERVICE
    if _SERVICE is None:
        from runtime.rules.loader import RuleLoader
        from runtime.services.query_service import RuleQueryService

        loader = RuleLoader()
        loader.load()
        _SERVICE = RuleQueryService(loader)
    return _SERVICE


def run_engine(case: Case, *, ai: str = "off") -> tuple[Any, Any, str]:
    """(검토 결과, 전달본, 원문). ai='off' — LLM 없이 결정적으로(기존 회귀 시험과 같은 경로)."""
    from runtime.review.clause_extraction import extract_clauses
    from runtime.review.clause_level import build_clause_level_result
    from runtime.review.delivery_docs import brief_from_meta

    if ai != "off":
        raise NotImplementedError("LLM 경로 채점은 녹화·재생(커밋 5) 이후에 연다 — 지금은 ai=off 만")
    text = read_source(case.source)
    res = build_clause_level_result(
        service=_service(), entity=case.entity, contract_type=case.contract_type, text=text,
        filename=case.source.name, answers=dict(case.answers or {}), review_focus=case.review_focus or None,
        law_service=None, ai_provider=None, ai_model=None, ai_timeout_sec=None, ai_max_tokens=None, ai_temperature=None,
    )
    brief = brief_from_meta(clause_results=res.clause_results, meta=res.meta, clauses=extract_clauses(text)[0],
                            contract_text=text, answers=dict(case.answers or {}))
    return res, brief, text


# ── 채점 ────────────────────────────────────────────────────────────────────

def _items(brief: Any) -> list[dict[str, Any]]:
    cards = list(getattr(brief, "cards", []) or [])
    pool = cards + [d for d in getattr(brief, "decisions", []) or [] if d not in cards] \
        + [c for c in getattr(brief, "checks", []) or [] if c not in cards]
    out = []
    for it in pool:
        parts = [it.title, it.current, it.problem, it.action, it.recommendation, it.fallback, it.loss,
                 " ".join(c.what for c in it.checks)]
        locs = list(it.clauses)
        for e in it.edits:
            parts += [e.new_text, e.current_text]
            locs.append(e.location)
        out.append({"text": _k(" ".join(_s(p) for p in parts)), "arts": _art_keys(" ".join(_s(c) for c in locs)),
                    "risk": _s(it.risk).upper(), "no": it.no})
    for g in getattr(brief, "general_checks", []) or []:
        out.append({"text": _k(g.what), "arts": set(), "risk": "", "no": "확인"})
    return out


_INTERNAL_FIELDS = ("issue_title", "title", "problem", "legal_business_reason", "risk_summary", "suggested_rewrite",
                    "proposed_revision", "recommendation", "brief_risk", "brief_action", "brief_current", "display_path")


def _internal_text(res: Any) -> str:
    return _k(" ".join(_s(cr.get(f)) for cr in (getattr(res, "clause_results", None) or []) if isinstance(cr, dict)
                       for f in _INTERNAL_FIELDS))


def _role_text(meta: Any, depth: int = 0) -> str:
    if depth > 3:
        return ""
    if isinstance(meta, dict):
        out = []
        for k, v in meta.items():
            if re.search(r"role|perspective|position|party|canonical_state|지위", _s(k), re.I):
                out.append(_s(v)[:2000] if not isinstance(v, (dict, list)) else _role_text(v, depth + 1) or _s(v)[:2000])
            elif isinstance(v, dict):
                out.append(_role_text(v, depth + 1))
        return " ".join(x for x in out if x)
    if isinstance(meta, list):
        return " ".join(_role_text(x, depth + 1) for x in meta[:20])
    return ""


def score_case(case: Case, *, ai: str = "off") -> CaseResult:
    r = CaseResult(id=case.id, type=case.type, split=case.split)
    t0 = time.perf_counter()
    logging.disable(logging.CRITICAL)
    try:
        res, brief, _text = run_engine(case, ai=ai)
    except Exception as exc:  # noqa: BLE001 - 실패도 점수(0)로 남긴다
        r.error = f"{type(exc).__name__}: {exc}"[:300]
        r.seconds = round(time.perf_counter() - t0, 1)
        return r
    finally:
        logging.disable(logging.NOTSET)
    r.seconds = round(time.perf_counter() - t0, 1)
    ex = case.expect or {}
    qg = getattr(brief, "quality_gate", {}) or {}
    r.gate_counts = {k: v for k, v in (qg.get("counts") or {}).items() if v}
    r.gate_total = sum(r.gate_counts.values())
    r.delivery_blocked = bool(getattr(brief, "delivery_blocked", False))

    items = _items(brief)
    internal = _internal_text(res)
    from runtime.review.business_brief import brief_text

    brief_all = _k(brief_text(brief))

    # 핵심 쟁점
    mf = ex.get("must_find") or []
    for f in mf:
        want_art = _art_keys(_s(f.get("clause")))
        min_lv = _LEVEL.get(_s(f.get("min_level")).upper(), -1)
        hit = any(_group_hit(f.get("any") or [], it["text"])
                  and (not want_art or (want_art & it["arts"]))
                  and _LEVEL.get(it["risk"], 0) >= min_lv
                  for it in items)
        if hit:
            r.found.append(f["id"])
        else:
            r.missed.append(f["id"])
            if _group_hit(f.get("any") or [], internal):
                r.found_internal_only.append(f["id"])
    r.parts["must_find"] = (len(r.found) / len(mf)) if mf else None

    # 금지 항목
    mn = ex.get("must_not") or []
    for n in mn:
        hay = brief_all + (internal if _s(n.get("where")) == "any" else "")
        if _group_hit(n.get("any") or [], hay):
            r.must_not_hits.append(n["id"])
    r.parts["must_not"] = (1 - len(r.must_not_hits) / len(mn)) if mn else None

    # 요청 답변
    rq = ex.get("requests") or []
    flagged = {v.get("where") for v in qg.get("violations") or [] if v.get("category") == "질문 미답변"}
    reqs = list(getattr(brief, "requests", []) or [])
    by_no = {i["no"]: i for i in items if i.get("no")}
    for q in rq:
        best, best_sc = None, 0.0
        qt = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", _s(q.get("question"))))
        for ra in reqs:
            rt = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", _s(ra.request)))
            sc = len(qt & rt) / max(1, len(qt))
            if sc > best_sc:
                best, best_sc = ra, sc
        if best is None and len(reqs) == 1 and len(rq) == 1:
            best = reqs[0]
        ok = best is not None and f"요청 {best.index}" not in flagged
        if ok and q.get("answer_any"):
            hay = _k(best.answer) + "".join(by_no[n]["text"] for n in best.items if n in by_no)
            ok = _group_hit(q["answer_any"], hay)
        (r.requests_ok if ok else r.requests_bad).append(q["id"])
    r.parts["requests"] = (len(r.requests_ok) / len(rq)) if rq else None

    # 우리 지위
    roles = ex.get("our_role_any") or []
    if roles:
        rt = _k(_role_text(getattr(res, "meta", {}) or {}))
        r.role_ok = any(_k(x) in rt for x in roles)
        r.parts["role"] = 1.0 if r.role_ok else 0.0
    else:
        r.parts["role"] = None

    w = {k: WEIGHTS[k] for k, v in r.parts.items() if v is not None}
    r.score = round(100 * sum(WEIGHTS[k] * r.parts[k] for k in w) / sum(w.values()), 1) if w else 0.0
    return r


# ── 집계 ────────────────────────────────────────────────────────────────────

def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 1) if xs else None


def aggregate(results: list[CaseResult]) -> dict[str, Any]:
    types = sorted({r.type for r in results})
    gate: dict[str, int] = {}
    for r in results:
        for k, v in r.gate_counts.items():
            gate[k] = gate.get(k, 0) + v
    hold = [r for r in results if r.split == "holdout"]
    dev = [r for r in results if r.split == "dev"]
    return {
        "n": len(results),
        "overall": _mean([r.score for r in results]),
        "dev": {"n": len(dev), "score": _mean([r.score for r in dev])},
        "holdout": {"n": len(hold), "score": _mean([r.score for r in hold]),
                    "gate_violations": sum(r.gate_total for r in hold)},
        "by_type": {t: {"n": len([r for r in results if r.type == t]),
                        "score": _mean([r.score for r in results if r.type == t])} for t in types},
        "gate_violations": {"total": sum(gate.values()), "by_category": gate,
                            "cases_blocked": sum(1 for r in results if r.delivery_blocked)},
        "must_find": {"total": sum(len(r.found) + len(r.missed) for r in results),
                      "found": sum(len(r.found) for r in results),
                      "internal_only": sum(len(r.found_internal_only) for r in results)},
        "errors": sum(1 for r in results if r.error),
        "seconds": round(sum(r.seconds for r in results), 1),
    }
