"""케이스 하나를 엔진으로 돌리고 기대값과 대조해 점수를 낸다(eval/README.md 의 판정 방식)."""
from __future__ import annotations

import logging
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from runtime.evaluation.cases import Case, read_source

WEIGHTS = {"must_find": 50.0, "legal": 50.0, "requests": 20.0, "must_not": 15.0, "role": 15.0}
_LEVEL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


@dataclass
class CaseResult:
    id: str
    type: str
    split: str
    basis: str = "test"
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
    extra_valid: int = 0           # 기대값에 없지만 평가자가 원문 근거로 타당하다고 본 지적
    extra_unfounded: int = 0       # 근거 없는 지적
    extra_unjudged: int = 0        # 평가자를 돌리지 않아 판정하지 않은 지적
    legal_total: int = 0           # 법무 항목 중 실질 수정·메모 수(평가자 판정)
    legal_caught: int = 0
    legal_partial: int = 0
    unscored: bool = False         # 점수를 낼 기대값·판정이 없다(평가자 미실행·기대값 없는 보류 케이스) — 점수 평균에서 뺀다
    seconds: float = 0.0
    usd: float = 0.0
    llm_seconds: float = 0.0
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

    text = read_source(case.source)
    if ai.startswith("prototype"):
        # 시제품: 절차 지침 + Claude 한 번 + 원문 근거 검증 + 기존 전달본 생성기. ai="prototype:replay" 는 저장본만 쓴다.
        from types import SimpleNamespace

        from runtime.prototype import review as P

        mode = ai.split(":", 1)[1] if ":" in ai else "live"
        rec = P.call_claude(contract_text=text, entity=case.entity, review_focus=case.review_focus,
                            answers=dict(case.answers or {}), source_path=case.source, mode=mode)
        pr = P.to_review(rec["output"], contract_text=text)
        brief = P.build_brief(pr, contract_text=text, clauses=extract_clauses(text)[0], answers=dict(case.answers or {}))
        res = SimpleNamespace(clause_results=pr.clause_results, meta=pr.meta,
                              proto={"usd": rec["usd"], "cached": rec["cached"], "seconds": rec["seconds"],
                                     "usage": rec["usage"], "dropped": len(pr.dropped)})
        return res, brief, text
    if ai == "counsel":
        # 운영 심층 검토와 같은 엔진(1차 검토 + 전 조항 판정 누락 보완 + 시니어 재검토 + 원문 근거 검증)
        from types import SimpleNamespace

        from runtime.prototype import review as P
        from runtime.review import counsel_engine as CE

        docx = case.source.with_suffix(".docx")
        run = CE.review(contract_text=text, entity=case.entity, review_focus=case.review_focus,
                        answers=dict(case.answers or {}), source_docx=docx.read_bytes() if docx.exists() else None)
        pr = run["result"]
        brief = P.build_brief(pr, contract_text=text, clauses=extract_clauses(text)[0], answers=dict(case.answers or {}))
        res = SimpleNamespace(clause_results=pr.clause_results, meta=pr.meta,
                              proto={"usd": run["usd"], "cached": run["cached"], "seconds": run["seconds"],
                                     "usage": {}, "dropped": len(pr.dropped)})
        return res, brief, text
    if ai != "off":
        raise ValueError(f"알 수 없는 ai 모드: {ai}")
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
        plain = " / ".join(x for x in (it.title, ", ".join(c for c in it.clauses if c), it.current, it.problem, it.action,
                                        next((e.new_text for e in it.edits if e.new_text), "")) if _s(x).strip())
        out.append({"text": _k(" ".join(_s(p) for p in parts)), "arts": _art_keys(" ".join(_s(c) for c in locs)),
                    "risk": _s(it.risk).upper(), "no": it.no, "plain": plain[:900], "card": it in cards})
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


def score_case(case: Case, *, ai: str = "off", judge: str | None = None) -> CaseResult:
    r = CaseResult(id=case.id, type=case.type, split=case.split, basis=case.basis)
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
    proto = getattr(res, "proto", None) or {}
    r.usd = 0.0 if proto.get("cached") else float(proto.get("usd") or 0.0)
    r.llm_seconds = float(proto.get("seconds") or 0.0)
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

    # 법무 최종본 항목(원문 그대로) — 평가자가 하나씩 반영 여부를 판정한다. 평가자를 안 돌리면 채점하지 않는다.
    legal = ex.get("legal_items") or []
    cards = [it for it in items if it.get("card")]
    if legal:
        extra = []
        if not judge:
            r.unscored = True
            r.extra_unjudged = len(cards)
        else:
            from runtime.evaluation.judge import judge_legal_items

            try:
                jr = judge_legal_items(contract_text=_text, entity=case.entity, legal_items=legal,
                                       issues=[{"no": it["no"], "text": it["plain"]} for it in cards], mode=judge)
                subs = [v for v in jr["legal"].values() if v.get("substantive")]
                r.legal_caught = sum(1 for v in subs if v.get("status") == "caught")
                r.legal_partial = sum(1 for v in subs if v.get("status") == "partial")
                r.legal_total = len(subs)
                r.parts["legal"] = ((r.legal_caught + 0.5 * r.legal_partial) / r.legal_total) if r.legal_total else None
                ev = jr["extra"]
                r.extra_valid = sum(1 for v in ev.values() if v.get("verdict") == "valid")
                r.extra_unfounded = sum(1 for v in ev.values() if v.get("verdict") == "unfounded")
                matched = {m for v in jr["legal"].values() for m in (v.get("matched") or [])}
                r.extra_unjudged = max(0, len([c for c in cards if c["no"] not in matched]) - r.extra_valid - r.extra_unfounded)
                r.usd += 0.0 if jr.get("cached") else float(jr.get("usd") or 0.0)
            except Exception as exc:  # noqa: BLE001
                r.unscored = True
                r.extra_unjudged = len(cards)
                r.error = (r.error + " / " if r.error else "") + f"평가자 실패: {exc}"[:200]
    else:
        # 기대값에 없는 지적 — 바로 오답으로 세지 않는다. 평가자가 원문 근거로 타당/근거 없음을 가른다(2026-12-02 지시).
        extra = [it for it in cards if not any(_group_hit(f.get("any") or [], it["text"]) for f in mf)]
    if not legal and extra and judge:
        from runtime.evaluation.judge import judge_items

        try:
            jr = judge_items(contract_text=_text, entity=case.entity,
                             items=[{"no": it["no"], "text": it["plain"]} for it in extra], mode=judge)
            vs = jr["verdicts"]
            r.extra_valid = sum(1 for it in extra if (vs.get(it["no"]) or {}).get("verdict") == "valid")
            r.extra_unfounded = sum(1 for it in extra if (vs.get(it["no"]) or {}).get("verdict") == "unfounded")
            r.extra_unjudged = len(extra) - r.extra_valid - r.extra_unfounded
            r.usd += 0.0 if jr.get("cached") else float(jr.get("usd") or 0.0)
        except Exception as exc:  # noqa: BLE001
            r.extra_unjudged = len(extra)
            r.error = (r.error + " / " if r.error else "") + f"평가자 실패: {exc}"[:200]
    else:
        r.extra_unjudged = len(extra)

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
    if not w:
        r.unscored = True
    r.score = round(100 * sum(WEIGHTS[k] * r.parts[k] for k in w) / sum(w.values()), 1) if w else 0.0
    return r


# ── 집계 ────────────────────────────────────────────────────────────────────

def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 1) if xs else None


def aggregate(results: list[CaseResult]) -> dict[str, Any]:
    allr = results
    scored = [r for r in results if not r.unscored]
    types = sorted({r.type for r in results})
    gate: dict[str, int] = {}
    for r in results:
        for k, v in r.gate_counts.items():
            gate[k] = gate.get(k, 0) + v
    results = scored   # 점수 평균은 점수를 낸 케이스만
    hold = [r for r in results if r.split == "holdout"]
    dev = [r for r in results if r.split == "dev"]
    return {
        "n": len(allr),
        "n_scored": len(scored),
        "legal_items": {"total": sum(r.legal_total for r in allr), "caught": sum(r.legal_caught for r in allr),
                        "partial": sum(r.legal_partial for r in allr)},
        "overall": _mean([r.score for r in results]),
        "dev": {"n": len(dev), "score": _mean([r.score for r in dev])},
        "holdout": {"n": len(hold), "score": _mean([r.score for r in hold]),
                    "gate_violations": sum(r.gate_total for r in allr if r.split == "holdout")},
        "by_basis": {b: {"n": len([r for r in results if r.basis == b]),
                     "score": _mean([r.score for r in results if r.basis == b])} for b in sorted({r.basis for r in results})},
        "by_type": {t: {"n": len([r for r in results if r.type == t]),
                        "score": _mean([r.score for r in results if r.type == t])} for t in types},
        "gate_violations": {"total": sum(gate.values()), "by_category": gate,
                            "cases_blocked": sum(1 for r in allr if r.delivery_blocked)},
        "must_find": {"total": sum(len(r.found) + len(r.missed) for r in results),
                      "found": sum(len(r.found) for r in results),
                      "internal_only": sum(len(r.found_internal_only) for r in results)},
        "extra_issues": {"valid": sum(r.extra_valid for r in allr), "unfounded": sum(r.extra_unfounded for r in allr),
                         "unjudged": sum(r.extra_unjudged for r in allr)},
        "errors": sum(1 for r in allr if r.error),
        "seconds": round(sum(r.seconds for r in allr), 1),
        "usd": round(sum(r.usd for r in allr), 3),
        "llm_seconds_max": max([r.llm_seconds for r in allr] or [0.0]),
    }
