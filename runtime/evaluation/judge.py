"""추가 쟁점 평가자(2026-12-02) — 기대값(법무 최종본·정답 시험)에 없는 지적을 원문 근거로 판정한다.

법무 최종본은 "최소한 잡아야 할 쟁점"의 기준일 뿐 완전한 정답이 아니다. 그래서 기대값과 맞지 않는 전달본 쟁점을
바로 오답으로 세지 않고, 시니어 변호사 기준 평가자가 하나씩 본다.

  · 타당한 추가 쟁점: 원문 문장에 근거가 있고, 우리 입장에서 실제 위험·필요한 조치가 있다
  · 근거 없는 지적: 원문에 근거가 없거나, 원문을 잘못 읽었거나, 우리에게 위험이 아니거나, 과잉이다

평가자가 '타당'이라 해도 근거로 든 원문 인용이 실제 원문에 없으면 '근거 없음'으로 센다(평가자의 환각도 거른다).
평가자는 검토 엔진과 다른 절차로 판정한다 — 엔진의 절차 지침을 보지 않는다. 결과는 원문·쟁점·평가자 버전으로 저장해 재사용한다.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

JUDGE_VERSION = "judge-v1"
JUDGE_MODEL = "claude-opus-5-5"
CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "judge_cache"

SYSTEM = """당신은 계약 검토 결과를 채점하는 시니어 변호사다. 의뢰 회사(우리) 입장에서 작성된 검토 의견의 쟁점들을 받는다.
각 쟁점이 다음 중 무엇인지 판정한다.
- valid: 계약서 원문에 근거가 있고, 우리에게 실제 위험이 있거나 조치가 필요하며, 지적 내용이 원문을 바르게 읽었다.
- unfounded: 원문에 근거가 없다, 원문을 잘못 읽었다, 우리에게 위험이 아니다(상대방에게만 불리 등), 통상적인 조항을 과잉 지적했다, 사실과 다른 전제를 깔았다.
판정마다 근거가 되는 계약서 문장을 원문 그대로 복사해 evidence_quote 에 넣는다(15자 이상, 고치거나 줄이지 말 것). 근거 문장이 없는 '계약에 없는 조항' 지적이면 빈 문자열로 두고 이유에 그 점을 적는다.
엄격하게 판정하되, 검토 의견이 기대 정답 목록에 없다는 이유만으로 unfounded 로 보지 않는다."""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["verdicts"],
    "properties": {"verdicts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["no", "verdict", "reason", "evidence_quote"],
        "properties": {"no": {"type": "string"}, "verdict": {"type": "string", "enum": ["valid", "unfounded"]},
                       "reason": {"type": "string"}, "evidence_quote": {"type": "string"}}}}},
}


def _key(contract_text: str, entity: str, items: list[dict[str, str]]) -> str:
    h = hashlib.sha256()
    for p in (JUDGE_VERSION, JUDGE_MODEL, SYSTEM, contract_text, entity, json.dumps(items, ensure_ascii=False, sort_keys=True)):
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


def judge_items(*, contract_text: str, entity: str, items: list[dict[str, str]], mode: str = "live") -> dict[str, Any]:
    """items: [{'no','text'}] → {'verdicts': {no: {'verdict','reason','evidence_quote','grounded'}}, 'usd', 'cached'}."""
    if not items:
        return {"verdicts": {}, "usd": 0.0, "cached": True}
    key = _key(contract_text, entity, items)
    cpath = CACHE_DIR / f"{key}.json"
    if cpath.exists():
        rec = json.loads(cpath.read_text(encoding="utf-8"))
        return {**rec, "cached": True}
    if mode == "replay":
        raise RuntimeError(f"평가자 저장본 없음: {key}")
    import anthropic

    client = anthropic.Anthropic()
    body = (f"[의뢰 회사(우리)] {entity or '(계약서에서 판단)'}\n\n[계약서 원문]\n{contract_text}\n\n[채점할 쟁점]\n"
            + "\n".join(f"- ({it['no']}) {it['text']}" for it in items))
    with client.beta.messages.stream(
        model=JUDGE_MODEL, max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        system=SYSTEM, thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": body}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"평가자 응답 불완전: {msg.stop_reason}")
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    from runtime.review.output_quality_gate import _in_source, source_key

    src = source_key(contract_text)
    verdicts: dict[str, Any] = {}
    for v in data.get("verdicts") or []:
        q = str(v.get("evidence_quote") or "").strip()
        grounded = (not q) or _in_source(q, src)
        verdict = v.get("verdict")
        if verdict == "valid" and q and not grounded:
            verdict = "unfounded"   # 평가자가 든 근거가 원문에 없다
        verdicts[str(v.get("no"))] = {"verdict": verdict, "reason": v.get("reason"), "evidence_quote": q, "grounded": grounded}
    u = msg.usage
    usd = (u.input_tokens * 4.0 + u.output_tokens * 20.0) / 1e6
    rec = {"verdicts": verdicts, "usd": round(usd, 4)}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return {**rec, "cached": False}


LEGAL_SYSTEM = """당신은 계약 검토 결과를 채점하는 시니어 변호사다. 의뢰 회사(우리)의 법무팀이 실제로 이 계약에 한 수정·메모(법무 항목)와,
검토 엔진이 낸 쟁점 목록을 받는다. 법무 항목은 '최소한 잡아야 할 쟁점'이지 완전한 정답이 아니다.
1) 법무 항목마다:
 - substantive: 오탈자·띄어쓰기·번호·서식·공란 채우기·당사자 표기만 고친 것이면 false, 그 밖의 실질 수정·메모면 true.
 - status: caught(엔진 쟁점이 같은 곳의 같은 문제를 같은 방향으로 지적했다) / partial(지적은 했으나 수정 방향·정도·위치·위험 수준이 실질적으로 다르거나 약하다) / missed(지적이 없다).
 - matched: 그 판단에 쓴 엔진 쟁점 번호들.
2) 어떤 법무 항목과도 맞지 않는 엔진 쟁점마다 valid/unfounded 를 판정한다.
 - valid: 원문에 근거가 있고 우리에게 실제 위험이나 필요한 조치가 있으며 원문을 바르게 읽었다.
 - unfounded: 원문 근거 없음, 오독, 우리에게 위험 아님, 통상 조항 과잉 지적, 사실과 다른 전제.
 - evidence_quote 에 근거 계약서 문장을 원문 그대로 복사한다(15자 이상). 없는 조항을 지적한 것이면 빈 문자열.
법무 항목에 없다는 이유만으로 unfounded 로 보지 않는다."""

LEGAL_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["legal", "extra"],
    "properties": {
        "legal": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["id", "substantive", "status", "matched", "reason"],
            "properties": {"id": {"type": "string"}, "substantive": {"type": "boolean"},
                           "status": {"type": "string", "enum": ["caught", "partial", "missed"]},
                           "matched": {"type": "array", "items": {"type": "string"}}, "reason": {"type": "string"}}}},
        "extra": SCHEMA["properties"]["verdicts"],
    },
}


def _legal_line(it: dict[str, Any]) -> str:
    head = f"({it['id']}) [{it.get('clause') or '위치 미상'}] "
    if it.get("kind") == "comment":
        return head + f"메모: {it.get('comment')}  ← 걸린 문장: {it.get('anchor')}"
    return head + f"수정 전: {it.get('before')}  → 수정 후: {it.get('after')}"


def judge_legal_items(*, contract_text: str, entity: str, legal_items: list[dict[str, Any]],
                      issues: list[dict[str, str]], mode: str = "live") -> dict[str, Any]:
    """법무 항목 반영 여부 + 법무 항목 밖 지적의 타당성. → {'legal': {id: {...}}, 'extra': {no: {...}}, 'usd', 'cached'}."""
    key = _key(contract_text, entity, [{"L": legal_items}, *issues, {"v": LEGAL_SYSTEM}])
    cpath = CACHE_DIR / f"L{key}.json"
    if cpath.exists():
        return {**json.loads(cpath.read_text(encoding="utf-8")), "cached": True}
    if mode == "replay":
        raise RuntimeError(f"평가자 저장본 없음: L{key}")
    import anthropic

    client = anthropic.Anthropic()
    body = (f"[의뢰 회사(우리)] {entity or '(계약서에서 판단)'}\n\n[계약서 원문]\n{contract_text}\n\n[법무 항목]\n"
            + "\n".join(_legal_line(it) for it in legal_items)
            + "\n\n[엔진 쟁점]\n" + ("\n".join(f"- ({it['no']}) {it['text']}" for it in issues) or "(없음)"))
    with client.beta.messages.stream(
        model=JUDGE_MODEL, max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        system=LEGAL_SYSTEM, thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": LEGAL_SCHEMA}},
        messages=[{"role": "user", "content": body}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"평가자 응답 불완전: {msg.stop_reason}")
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    from runtime.review.output_quality_gate import _in_source, source_key

    src = source_key(contract_text)
    extra: dict[str, Any] = {}
    for v in data.get("extra") or []:
        q = str(v.get("evidence_quote") or "").strip()
        grounded = (not q) or _in_source(q, src)
        verdict = "unfounded" if (v.get("verdict") == "valid" and q and not grounded) else v.get("verdict")
        extra[str(v.get("no"))] = {"verdict": verdict, "reason": v.get("reason"), "evidence_quote": q, "grounded": grounded}
    legal = {str(x.get("id")): {k: x.get(k) for k in ("substantive", "status", "matched", "reason")} for x in data.get("legal") or []}
    u = msg.usage
    rec = {"legal": legal, "extra": extra, "usd": round((u.input_tokens * 4.0 + u.output_tokens * 20.0) / 1e6, 4)}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return {**rec, "cached": False}


__all__ = ["JUDGE_MODEL", "JUDGE_VERSION", "judge_items", "judge_legal_items"]
