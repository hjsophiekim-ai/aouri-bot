"""검토 시제품(커밋 4, 2026-12-02) — 절차 지침 + Claude 한 번 호출(정형 JSON, 원문 인용 필수) + 기존 검증 + 기존 문서 출력.

기존 엔진의 17개 남짓한 강등·삭제 필터 대신 **원문 근거 검증** 하나로 거른다.
  · 쟁점의 인용(quote)이 계약 원문에 없으면 그 쟁점을 싣지 않는다(지어낸 근거).
  · 수정 문구의 바꿀 문장(target_text)이 원문에 없으면 수정 문구만 걷어 낸다(쟁점은 남긴다).
  · 수정 문구가 우리 권리를 줄이거나 상대방 권리와 맞바꿔 우리 의무를 늘리면 수정 문구를 걷어 낸다(direction_gate 규칙).
그다음은 기존 사업팀 전달본 생성기와 출력 품질 게이트를 그대로 쓴다.

같은 원문·절차 버전·모델·요청이면 저장한 응답을 다시 쓴다(운영 캐시이자 시험 녹화). 절차나 모델이 바뀌면 키가 달라져
자동으로 새로 호출한다. mode="replay" 는 저장본만 쓰고, 없으면 실패한다(시험용 — 실호출로 떨어지지 않는다).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CACHE_DIR = HERE.parents[1] / "runtime" / "data" / "prototype_cache"



def _strip_dangling_quote(repl: str, target: str = "") -> str:
    """수정 문구 끝에 짝 없는 닫는 따옴표(…아니한다.”)가 붙어 나오면 뗀다 — 원문 끝이 따옴표로 끝나는 경우는 둔다(2026-12-09 실측)."""
    t = repl.rstrip()
    for o, c in (("“", "”"), ("‘", "’")):
        if t.endswith(c) and t.count(c) > t.count(o) and not target.rstrip().endswith(c):
            return t[:-1].rstrip()
    if t.endswith('"') and t.count('"') % 2 == 1 and not target.rstrip().endswith('"'):
        return t[:-1].rstrip()
    return repl

def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _article_of(path: str) -> str | None:
    """'제12조 제1항' → '12'. 조가 없으면(서명란·별첨 등) None."""
    m = re.search(r"제\s*(\d+)\s*조", path or "")
    return m.group(1) if m else None


def load_config(provider: str | None = None) -> dict[str, Any]:
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    # 제공자: 기본 Claude. PROTOTYPE_PROVIDER=openai 는 연결 확인·비교 전용(평가자는 항상 Claude)
    # provider 인자는 운영 엔진(runtime.review.counsel_engine)이 키 유무로 고른 값이다 — 환경변수보다 우선한다.
    cfg["provider"] = (provider or os.environ.get("PROTOTYPE_PROVIDER") or cfg.get("provider") or "anthropic").strip().lower()
    if os.environ.get("AI_MODEL_REASONING"):
        cfg["model"] = os.environ["AI_MODEL_REASONING"]
    elif cfg["provider"] == "openai":
        cfg["model"] = (os.environ.get("OPENAI_MODEL") or "").strip() or cfg.get("openai_model", "gpt-4.1")
    elif (os.environ.get("COUNSEL_MODEL") or "").strip():
        # 운영 속도·비용 조정용(예: claude-sonnet-5-5). 평가와 운영을 다른 모델로 돌릴 때도 쓴다.
        cfg["model"] = os.environ["COUNSEL_MODEL"].strip()
    if (os.environ.get("COUNSEL_EFFORT") or "").strip().lower() in ("low", "medium", "high", "xhigh", "max"):
        cfg["effort"] = os.environ["COUNSEL_EFFORT"].strip().lower()
    return cfg


def api_key_present(cfg: dict[str, Any] | None = None) -> bool:
    cfg = cfg or load_config()
    env = "OPENAI_API_KEY" if cfg["provider"] == "openai" else "ANTHROPIC_API_KEY"
    return bool((os.environ.get(env) or "").strip())


def procedure_text() -> str:
    return (HERE / "procedure.md").read_text(encoding="utf-8")


# ── 출력 형식 ────────────────────────────────────────────────────────────────

_STR = {"type": "string"}
_STRS = {"type": "array", "items": {"type": "string"}}


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


SCHEMA: dict[str, Any] = _obj({
    "our_party": _obj({"label": _STR, "role": _STR, "basis_quote": _STR}),
    "counterparty_label": _STR,
    "deal_summary": _STR,
    "money_flows": {"type": "array", "items": _obj({"payer": _STR, "payee": _STR, "amount": _STR, "when": _STR,
                                                     "for_what": _STR, "pass_through": {"type": "boolean"}})},
    "regulatory": {"type": "array", "items": _obj({"activity": _STR, "law": _STR,
                                                   "conclusion": {"type": "string", "enum": ["적용", "요건 확인 필요", "비적용"]},
                                                   "reason": _STR, "issue_ids": _STRS})},
    "answers": {"type": "array", "items": _obj({"question": _STR, "conclusion": _STR, "reasons": _STR, "risk": _STR,
                                                "contract_actions": _STR, "outside_actions": _STR, "issue_ids": _STRS})},
    "issues": {"type": "array", "items": _obj({
        "id": _STR, "clause_path": _STR, "clause_title": _STR, "quote": _STR, "missing_clause": {"type": "boolean"},
        "title": _STR, "risk": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
        "action_type": {"type": "string", "enum": ["필수수정", "권장수정", "체결 전 확인", "사업부 결정"]},
        "current": _STR, "problem": _STR, "action": _STR,
        "rewrite": _obj({"location": _STR, "target_text": _STR, "replacement_text": _STR}),
        # 우리에게 유리한 조항을 법령 준수를 위해 좁히는 수정이면 그 법령·조문(원칙 8). 아니면 빈 문자열.
        "compliance_basis": _STR,
        "outside_actions": {"type": "array", "items": _obj({"what": _STR, "who": _STR, "when": _STR})},
    })},
    "clause_sweep": {"type": "array", "items": _obj({"clause_path": _STR,
                                                     "verdict": {"type": "string", "enum": ["유지", "수정", "삭제", "확인"]},
                                                     "note": _STR})},
    "confirm_questions": _STRS,
    # 유형별 필수 조항 대조(원칙 9) — "유형 | 항목 | 있음/불충분/없음/해당 없음 | 쟁점id,…" 한 줄씩.
    # 객체 배열로 두면 엄격 출력 문법이 한도를 넘어 API 가 400 을 돌려준다(2026-12-04 실측) — 문자열로 받고 코드가 나눈다.
    "checklist": _STRS,
    # 회사 검토 기준 항목의 적용 여부(원칙 7) — "항목 | 적용/비적용/확인 필요 | 이유 | 쟁점id,…" 한 줄씩. 기준이 없으면 빈 배열
    "criteria_check": _STRS,
})
# 스키마에 칸을 더하지 않는다: 2026-12-07 실측으로 지금 스키마가 엄격 출력 문법 한도 바로 아래다. 쟁점 객체에 문자열 칸 둘,
# 또는 맨 위 문자열 배열 하나만 더해도 API 가 400("compiled grammar is too large")을 돌려주고 모든 검토가 기존 엔진으로
# 떨어졌다. 양보안·상대방용 사유는 action 문장 끝에 표지("양보안:", "상대방 사유:")로 받고 split_action 이 나눈다.

_RX_ACTION_TAG = re.compile(r"\s*(?:/\s*)?(양보안|상대방\s*사유|실익|수용\s*가능성|우리\s*영향)\s*[:：]\s*")


def action_parts(action: str) -> dict[str, str]:
    """"조치 … 실익: … 수용 가능성: … 양보안: … 상대방 사유: …" → {main, benefit, acceptance, fallback, note}."""
    parts = _RX_ACTION_TAG.split(str(action or ""))
    out = {"main": parts[0].strip(), "benefit": "", "acceptance": "", "fallback": "", "note": ""}
    for tag, val in zip(parts[1::2], parts[2::2]):
        val = val.strip().rstrip("/").strip()
        if tag.startswith("우리"):
            out["our_effect"] = val      # 우리 영향(강화·중립·약화 — 원칙 29) — 법무 기록용, 사업팀·상대방 문장에 섞지 않는다
            continue
        key = ("fallback" if tag.startswith("양보") else "benefit" if tag == "실익"
               else "acceptance" if tag.startswith("수용") else "note")
        out[key] = val
    return out


def split_action(action: str) -> tuple[str, str, str]:
    """"조치 … 양보안: … 상대방 사유: …" → (조치, 양보안, 상대방용 사유). 표지가 없으면 (action, "", "")."""
    a = action_parts(action)
    return a["main"], a["fallback"], a["note"]


def _canon_state(v: str) -> str:
    """모델이 적은 상태 값을 정해진 낱말로 — "비비적용" 같은 반복·군더더기를 바로잡는다."""
    t = re.sub(r"\s+", "", str(v or ""))
    for pat, out in (("해당없음", "해당 없음"), ("비적용", "비적용"), ("확인", "확인 필요"), ("불충분", "불충분"),
                     ("없음", "없음"), ("적용", "적용"), ("있음", "있음"), ("해당", "해당")):
        if pat in t:
            return out
    return str(v or "").strip()


def parse_rows(rows: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    """"A | B | C | id1,id2" 줄을 {키: 값} 으로 — 마지막 칸(issue_ids)은 목록. 이미 객체면 그대로 둔다."""
    out: list[dict[str, Any]] = []
    for r in rows or []:
        if isinstance(r, dict):
            out.append(r)
            continue
        parts = [x.strip() for x in str(r or "").split("|")]
        if not any(parts):
            continue
        parts += [""] * (len(keys) - len(parts))
        head, tail = parts[:len(keys) - 1], " | ".join(parts[len(keys) - 1:])
        d: dict[str, Any] = dict(zip(keys[:-1], head))
        for k in ("status", "applies"):
            if k in d:
                d[k] = _canon_state(d[k])
        d[keys[-1]] = [x.strip() for x in re.split(r"[,，\s]+", tail) if x.strip()]
        out.append(d)
    return out


# ── 입력 ────────────────────────────────────────────────────────────────────

def docx_images(path: Path | bytes | None) -> list[tuple[str, bytes]]:
    """판독할 이미지 — 표·글자가 있을 법한 큰 이미지만. 서명·직인·로고(작거나 정사각형에 가까운 것)는 보내지 않는다.
    path 는 docx 파일 경로 또는 docx 원본 bytes(업로드 세션에 저장된 원본)."""
    import io
    import zipfile

    if path is None:
        return []
    if isinstance(path, (bytes, bytearray)):
        if not path[:2] == b"PK":
            return []
        src: Any = io.BytesIO(bytes(path))
    else:
        if path.suffix.lower() != ".docx":
            return []
        src = path
    out: list[tuple[str, bytes]] = []
    try:
        zf = zipfile.ZipFile(src)
    except zipfile.BadZipFile:
        return []
    with zf as z:
        for n in sorted(z.namelist()):
            if not re.match(r"word/media/.+\.(png|jpe?g)$", n, re.I):
                continue
            data = z.read(n)
            w, h = _img_size(data)
            if not w or not h:
                continue
            ratio = w / h
            if w < 500 or (0.6 <= ratio <= 1.6 and w < 900) or len(data) < 15000:
                continue   # 서명·직인·로고로 보이는 것
            mt = "image/png" if n.lower().endswith(".png") else "image/jpeg"
            out.append((mt, data))
    return out


def _img_size(data: bytes) -> tuple[int, int]:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
            i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return 0, 0


def entity_criteria_enabled() -> bool:
    """법인별 검토 기준(법무팀 기준문서)을 검토 요청에 붙이는가. COUNSEL_ENTITY_CRITERIA=off 로 끈다(비교 실험용)."""
    return (os.environ.get("COUNSEL_ENTITY_CRITERIA") or "on").strip().lower() not in ("0", "off", "false", "no")


def _criteria_block(entity: str) -> str:
    if not entity_criteria_enabled():
        return ""
    from runtime.prototype.entity_criteria import criteria_text

    body = criteria_text(entity)
    return f"[회사 검토 기준 — 우리 법무팀 내부 기준문서(절차 지침 0-7 에 따라 적용)]\n{body}" if body else ""


def type_checklist_enabled() -> bool:
    """유형별 필수 조항 체크리스트를 붙이는가. COUNSEL_TYPE_CHECKLIST=off 로 끈다(비교 실험용)."""
    return (os.environ.get("COUNSEL_TYPE_CHECKLIST") or "on").strip().lower() not in ("0", "off", "false", "no")


def _checklist_block() -> str:
    path = HERE / "type_checklists.md"
    if not type_checklist_enabled() or not path.exists():
        return ""
    return "[유형별 필수 조항 체크리스트(절차 지침 원칙 9 에 따라 적용)]\n" + path.read_text(encoding="utf-8").strip()


def _deletion_as_replace(target: str, contract_text: str) -> tuple[str, str]:
    """삭제할 문장 앞의 같은 항 문장을 찾아 (앞 문장 + 삭제 문장, 앞 문장) 으로 — 앞 문장이 없으면 ("", "")."""
    from runtime.review.checklists.provider_exposure import _sentences, paragraphs

    key = re.sub(r"\s+", "", target)
    for p in paragraphs(contract_text):
        sents = _sentences(p["text"])
        for i, s in enumerate(sents):
            if re.sub(r"\s+", "", s) == key and i > 0:
                return sents[i - 1] + " " + s, sents[i - 1]
    return target, ""


def _bare_party(label: str) -> str:
    """'용역제공자(퍼시스)' → '용역제공자', '“Company”' → 'Company'."""
    return re.sub(r"\s*[(（].*$", "", str(label or "")).strip(" ‘’'\"“”")


def user_text(*, contract_text: str, entity: str, review_focus: str, answers: dict[str, Any], filename: str = "",
              notes: list[str] | None = None) -> str:
    return "\n\n".join(user_text_parts(contract_text=contract_text, entity=entity, review_focus=review_focus,
                                        answers=answers, filename=filename, notes=notes))


def user_text_parts(*, contract_text: str, entity: str, review_focus: str, answers: dict[str, Any],
                    filename: str = "", notes: list[str] | None = None) -> tuple[str, str]:
    """(한 검토의 모든 호출에서 같은 앞부분, 호출마다 다른 뒷부분). 계약서 원문을 앞에 두어 캐시로 다시 읽게 하고,
    검토 지시(1차·재검토·보완)는 뒤에 둔다(2026-12-17: 원문이 지시 뒤에 있어 재검토·보완 때마다 원문 값을 다시 냈다)."""
    parts = [f"[의뢰 회사(우리)] {entity or '(미지정 — 계약서에서 우리 쪽을 판단하고 근거를 our_party 에 적을 것)'}"]
    if filename:
        parts.append(f"[계약서 파일명] {filename}")
    crit = _criteria_block(entity)
    if crit:
        parts.append(crit)
    chk = _checklist_block()
    if chk:
        parts.append(chk)
    parts.append("[계약서 원문]\n" + contract_text)
    tail = [f"[사용자 검토 요청]\n{review_focus or '(별도 요청 없음 — 계약 전반 검토)'}"]
    if answers:
        tail.append("[사용자 답변(사용자 진술 — 계약서와 다르면 사실로 쓰지 말 것)]\n"
                     + "\n".join(f"- {k}: {v}" for k, v in sorted(answers.items())))
    if notes:
        # 계약서 여백 메모(워드 주석이 PDF 에 찍힌 것) — 본문에서 떼어 냈으므로 따로 알린다(절차 지침 원칙 11, 2026-12-09)
        tail.append("[계약서에 달린 메모 — 본문이 아님. 누가 썼는지 내용으로 판단하고 모두 처리할 것]\n"
                     + "\n".join(f"- {str(n).strip()}" for n in notes if str(n).strip()))
    tail.append("[검토 지시는 위 [사용자 검토 요청]을 따른다. 계약서 원문은 앞에 있다.]")
    return "\n\n".join(parts), "\n\n".join(tail)


def cache_key(cfg: dict[str, Any], *, contract_text: str, images: list[tuple[str, bytes]], entity: str,
              review_focus: str, answers: dict[str, Any], filename: str = "", notes: list[str] | None = None) -> str:
    h = hashlib.sha256()
    for part in (cfg["procedure_version"], hashlib.sha256(procedure_text().encode()).hexdigest(),
                 ("" if cfg.get("provider", "anthropic") == "anthropic" else cfg["provider"]), cfg["model"],
                 cfg.get("effort", ""), hashlib.sha256(contract_text.encode()).hexdigest(), entity, review_focus,
                 json.dumps(answers or {}, ensure_ascii=False, sort_keys=True),
                 *([hashlib.sha256(_criteria_block(entity).encode()).hexdigest()] if _criteria_block(entity) else []),
                 *([hashlib.sha256(_checklist_block().encode()).hexdigest()] if _checklist_block() else []),
                 *[hashlib.sha256(d).hexdigest() for _, d in images],
                 *([filename] if filename else []),
                 *([json.dumps(list(notes), ensure_ascii=False)] if notes else [])):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


def estimate_cost(cfg: dict[str, Any], *, contract_text: str, review_focus: str, n_images: int) -> dict[str, float]:
    e = cfg["estimate"]
    # 단가를 모르는 모델(비교용 등)은 가장 비싼 단가로 보수적으로 추정한다
    price = cfg["price_per_mtok"].get(cfg["model"]) or max(cfg["price_per_mtok"].values(), key=lambda p: p["output"])
    inp =e["system_tokens"] + (len(contract_text) + len(review_focus)) / e["chars_per_token"] + 1600 * n_images
    out = e["expected_output_tokens"]
    return {"input_tokens": round(inp), "output_tokens": out,
            "usd": round(inp / 1e6 * price["input"] + out / 1e6 * price["output"], 3)}


# ── 호출 ────────────────────────────────────────────────────────────────────

class CostCapExceeded(RuntimeError):
    pass


class ReplayMiss(RuntimeError):
    pass


def call_claude(*, contract_text: str, entity: str, review_focus: str, answers: dict[str, Any],
                source_path: Path | bytes | None = None, mode: str = "live",
                provider: str | None = None, filename: str = "", notes: list[str] | None = None) -> dict[str, Any]:
    """{'output': 정형 결과, 'usage': {...}, 'usd': 실제 비용, 'seconds', 'cached': bool, 'key'}."""
    cfg = load_config(provider)
    images = docx_images(source_path)
    key = cache_key(cfg, contract_text=contract_text, images=images, entity=entity, review_focus=review_focus,
                    answers=answers, filename=filename, notes=notes)
    cpath = CACHE_DIR / f"{key}.json"
    if cpath.exists() and mode != "refresh":
        rec = json.loads(cpath.read_text(encoding="utf-8"))
        return {**rec, "cached": True, "key": key}
    if mode == "replay":
        raise ReplayMiss(f"저장된 응답 없음: {key}")
    est = estimate_cost(cfg, contract_text=contract_text, review_focus=review_focus, n_images=len(images))
    if est["usd"] > cfg["cost_cap_usd_per_contract"]:
        raise CostCapExceeded(f"예상 비용 ${est['usd']} > 계약당 상한 ${cfg['cost_cap_usd_per_contract']}")
    if cfg["provider"] == "openai":
        rec = _call_openai(cfg, images=images, est=est, text=user_text(
            contract_text=contract_text, entity=entity, review_focus=review_focus, answers=answers, filename=filename,
            notes=notes))
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        return {**rec, "cached": False, "key": key}

    import anthropic

    client = anthropic.Anthropic(timeout=cfg["time_cap_sec_per_contract"])
    content: list[dict[str, Any]] = []
    for mt, data in images:
        content.append({"type": "image", "source": {"type": "base64", "media_type": mt,
                                                    "data": base64.standard_b64encode(data).decode("ascii")}})
    if images:
        content.append({"type": "text", "text": f"위 이미지 {len(images)}개는 계약서 본문·별첨에 들어 있는 표·글자 이미지다. "
                                                "판독한 내용은 계약 내용으로 다루고, 인용할 때는 '[이미지 판독]'이라고 밝힌다(quote 에는 넣지 않는다)."})
    # 계약서 원문은 1시간 캐시로 둔다(2026-12-17). 5분 캐시는 1차 검토(최대 7분)가 끝나기 전에 사라져 쓰기 할증만 붙었다
    # (2026-12-11 실측) — 1시간이면 재검토·보완 호출이 원문을 10% 값에 다시 읽는다.
    head, tail = user_text_parts(contract_text=contract_text, entity=entity, review_focus=review_focus,
                                 answers=answers, filename=filename, notes=notes)
    content.append({"type": "text", "text": head, "cache_control": {"type": "ephemeral", "ttl": "1h"}})
    content.append({"type": "text", "text": tail})
    t0 = time.perf_counter()
    # 긴 응답을 받는 도중 사내망·프록시가 연결을 끊는 일이 있다(2026-12-03 실측: WinError 10054).
    # 스트림 중간 끊김은 SDK 가 재시도하지 않으므로 여기서 다시 요청한다(최대 3회, 간격을 늘려 가며).
    msg = None
    for attempt in range(3):
        try:
            with client.beta.messages.stream(
                model=cfg["model"],
                max_tokens=cfg["max_tokens"],
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=[{"type": "text", "text": procedure_text(), "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
                thinking={"type": "adaptive"},
                output_config={"effort": cfg.get("effort", "high"), "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": content}],
            ) as stream:
                msg = stream.get_final_message()
            break
        except Exception as exc:  # noqa: BLE001
            if attempt == 2 or not _is_network_drop(exc):
                raise
            time.sleep(5 * (attempt + 1))
    secs = round(time.perf_counter() - t0, 1)
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"모델이 거절함: {getattr(msg, 'stop_details', None)}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("출력 한도에 걸려 결과가 잘림 — max_tokens 를 늘리거나 계약을 나눠야 함")
    text = next(b.text for b in msg.content if b.type == "text")
    out = json.loads(text)
    u = msg.usage
    price = cfg["price_per_mtok"].get(getattr(msg, "model", cfg["model"]), cfg["price_per_mtok"][cfg["model"]])
    usage = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
             "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0}
    cc = getattr(u, "cache_creation", None)
    usage["cache_creation_1h_input_tokens"] = int(getattr(cc, "ephemeral_1h_input_tokens", 0) or 0) if cc else 0
    w1h = min(usage["cache_creation_1h_input_tokens"], usage["cache_creation_input_tokens"])
    # 캐시 쓰기 할증: 5분 1.25배, 1시간 2배
    usd = (usage["input_tokens"] * price["input"] + (usage["cache_creation_input_tokens"] - w1h) * price["input"] * 1.25
           + w1h * price["input"] * 2.0
           + usage["cache_read_input_tokens"] * price["cache_read"] + usage["output_tokens"] * price["output"]) / 1e6
    from runtime.ai.usage_log import record as _record_usage
    _record_usage(provider="anthropic", model=str(getattr(msg, "model", cfg["model"])), usage=usage, seconds=secs)
    rec = {"output": out, "usage": usage, "usd": round(usd, 4), "seconds": secs, "model": getattr(msg, "model", cfg["model"]),
           "provider": "anthropic",
           "procedure_version": cfg["procedure_version"], "request_id": getattr(msg, "_request_id", ""), "estimate": est,
           "n_images": len(images)}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return {**rec, "cached": False, "key": key}


def _is_network_drop(exc: BaseException) -> bool:
    """연결 끊김·시간 초과처럼 다시 요청하면 풀릴 수 있는 오류인가(인증·요청 형식 오류는 아니다)."""
    try:
        import anthropic

        if isinstance(exc, (anthropic.APIConnectionError, anthropic.APITimeoutError, anthropic.InternalServerError)):
            return True
    except Exception:  # noqa: BLE001
        pass
    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, (ConnectionError, TimeoutError)) or type(seen).__name__ in (
                "ReadError", "RemoteProtocolError", "ReadTimeout", "ConnectError"):
            return True
        seen = seen.__cause__ or seen.__context__
    return False


def _call_openai(cfg: dict[str, Any], *, images: list[tuple[str, bytes]], est: dict[str, Any], text: str) -> dict[str, Any]:
    """비교·연결 확인 전용(PROTOTYPE_PROVIDER=openai). 같은 절차 지침·출력 형식·원문 근거 검증을 쓴다."""
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY 가 없습니다")
    content: list[dict[str, Any]] = [
        {"type": "image_url", "image_url": {"url": f"data:{mt};base64," + base64.standard_b64encode(d).decode("ascii")}}
        for mt, d in images]
    if images:
        content.append({"type": "text", "text": f"위 이미지 {len(images)}개는 계약서 본문·별첨에 들어 있는 표·글자 이미지다. "
                                                "판독한 내용은 계약 내용으로 다루고, 인용할 때는 '[이미지 판독]'이라고 밝힌다(quote 에는 넣지 않는다)."})
    content.append({"type": "text", "text": text})
    payload = {"model": cfg["model"], "max_completion_tokens": int(cfg.get("openai_max_tokens", 32768)),
               "messages": [{"role": "system", "content": procedure_text()}, {"role": "user", "content": content}],
               "response_format": {"type": "json_schema",
                                   "json_schema": {"name": "review", "strict": True, "schema": SCHEMA}}}
    if not re.match(r"^(o\d|gpt-5)", str(cfg["model"])):
        # 추론 모델이 아니면 같은 입력에 같은 결과가 나오도록 온도 0·고정 시드(재현성)
        payload["temperature"] = 0
        payload["seed"] = 20261203
    req = Request("https://api.openai.com/v1/chat/completions", method="POST",
                  data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                  headers={"Content-Type": "application/json; charset=utf-8", "Authorization": f"Bearer {key}"})
    t0 = time.perf_counter()
    try:
        with urlopen(req, timeout=cfg["time_cap_sec_per_contract"]) as res:
            obj = json.loads(res.read().decode("utf-8", errors="replace"))
    except HTTPError as exc:
        raise RuntimeError(f"OpenAI 오류 {exc.code}: {exc.read().decode('utf-8', errors='replace')[:300]}") from exc
    secs = round(time.perf_counter() - t0, 1)
    ch = obj["choices"][0]
    if ch.get("finish_reason") == "length":
        raise RuntimeError("출력 한도에 걸려 결과가 잘림")
    if ch["message"].get("refusal"):
        raise RuntimeError(f"모델이 거절함: {ch['message']['refusal'][:200]}")
    out = json.loads(ch["message"]["content"])
    u = obj.get("usage") or {}
    usage = {"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0),
             "cache_read_input_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0,
             "cache_creation_input_tokens": 0}
    price = cfg["price_per_mtok"].get(cfg["model"])
    usd = None if price is None else round((usage["input_tokens"] * price["input"]
                                            + usage["output_tokens"] * price["output"]) / 1e6, 4)
    from runtime.ai.usage_log import record as _record_usage
    _record_usage(provider="openai", model=str(cfg["model"]), usage=usage, seconds=secs)
    return {"output": out, "usage": usage, "usd": usd or 0.0, "usd_unknown": price is None, "seconds": secs,
            "model": obj.get("model", cfg["model"]), "provider": "openai", "procedure_version": cfg["procedure_version"],
            "request_id": obj.get("id", ""), "estimate": est, "n_images": len(images)}


# ── 원문 근거 검증 → 기존 전달본 입력 ─────────────────────────────────────────

@dataclass
class ProtoResult:
    clause_results: list[dict[str, Any]]
    meta: dict[str, Any]
    coverage: list[dict[str, Any]]
    dropped: list[dict[str, str]] = field(default_factory=list)


#: 당사자가 합의할 상업조건 숫자(기간·비율·금액·횟수). 원문에 없는 값은 지어낸 것으로 보고 [ ] 로 바꾼다.
_RX_TERM = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*(?:영업일|시간|일|개월|주|년|%|퍼센트|회|원|만\s*원|억\s*원)"
                      r"|(?<![\d.,])\d+(?:\.\d+)?\s*(?:days?|months?|years?|weeks?|business\s+days|hours?|percent)\b", re.I)


def _procedural_period(m: re.Match, text: str) -> bool:
    """상대방 절차 의무 기한(통지·삭제·회신·반환 — 30 이하의 시간·영업일·일)은 우리 첫 제안값으로 둔다(절차 지침 원칙 12).
    날짜("2월 22일")·금액·요율·개월·년은 해당하지 않는다."""
    g = m.group(0)
    num = re.match(r"\d+", g.replace(",", ""))
    if not num or int(num.group(0)) > 30:
        return False
    if re.search(r"(?:영업일|시간|business\s+days|hours?)$", g.strip(), re.I):
        return True
    if re.search(r"(?:일|days?)$", g.strip(), re.I):
        return not re.search(r"(?:월|년)\s*$", text[max(0, m.start() - 4):m.start()])
    return False


def blank_new_terms(text: str, contract_text: str, allowed_text: str = "") -> tuple[str, int]:
    """원문·사용자 답변·계약서 메모(allowed_text)에 없는 상업조건 숫자를 [ ] 로. 절차 기한 제안값은 그대로 둔다."""
    src = re.sub(r"\s+", "", contract_text) + "|" + re.sub(r"\s+", "", allowed_text or "")
    n = 0

    def rep(m: re.Match) -> str:
        nonlocal n
        if re.sub(r"\s+", "", m.group(0)) in src or _procedural_period(m, text):
            return m.group(0)
        n += 1
        return "[ ]"
    return _RX_TERM.sub(rep, text), n


#: 수정 문구에 섞인 작업 지시 — 계약서에 그대로 들어가면 상대방에게 그대로 간다(2026-12-09 실사례: 제18조 ③ 끝에
#: "※ 제2항 2문장은 다음과 같이 바꾼다: …" 가 계약 문구로 들어감).
_RX_INSTR = re.compile(r"\s*※\s*(?P<ref>[^:：※]{0,40}?)\s*(?:은|는|을|를)?\s*다음과\s*같이\s*(?:바꾼다|바꿉니다|수정한다|변경한다|고친다)"
                       r"\s*[:：]\s*(?P<new>.+)$", re.S)
_RX_META = re.compile(r"※|다음과\s*같이\s*(?:바꾼다|바꿉니다|수정한다|변경한다|고친다)|\[\s*(?:수정|신설|삭제)\s*\]|→|⇒")


def _sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in str(text or "").splitlines():
        for part in re.split(r"(?<=다\.)\s+|(?<=\.)\s+(?=[①-⑳\d(“\"가-힣])", line):
            part = re.sub(r"^\s*(?:[①-⑳]|\d{1,2}(?=\s))\s*", "", part).strip()
            if len(part) >= 15:
                out.append(part)
    return out


def split_instructions(repl: str, contract_text: str) -> tuple[str, list[dict[str, str]]]:
    """수정 문구 끝의 "※ (제N항 M문장)은 다음과 같이 바꾼다: X" 를 떼어, X 가 바꿀 원문 문장을 찾아 별도 수정으로 돌려준다.
    반환: (본래 자리의 문구, [{"ref", "target", "replacement"}]). 바꿀 문장을 못 찾으면 target 을 비워 돌려준다(호출부가 보류)."""
    import difflib

    m = _RX_INSTR.search(repl or "")
    if not m:
        return repl, []
    main = repl[:m.start()].rstrip()
    new = m.group("new").strip()
    best, score = "", 0.0
    for sent in _sentences(contract_text):
        r = difflib.SequenceMatcher(None, re.sub(r"\s+", "", sent), re.sub(r"\s+", "", new)).ratio()
        if r > score:
            best, score = sent, r
    return main, [{"ref": m.group("ref").strip(), "target": best if score >= 0.6 else "", "replacement": new}]


def has_meta_instruction(text: str) -> bool:
    return bool(_RX_META.search(text or ""))


_CAT = {"필수수정": "필수수정", "권장수정": "권장수정", "체결 전 확인": "체결 전 확인", "사업부 결정": "수용 가능한 위험"}


def _split_issue_instructions(issues: list[dict[str, Any]], contract_text: str) -> list[dict[str, Any]]:
    """rewrite 안의 "※ … 다음과 같이 바꾼다: X" 를 떼어 같은 쟁점의 두 번째 수정(id+"b")으로 나눈다(절차 지침 원칙 12)."""
    out: list[dict[str, Any]] = []
    for it in issues or []:
        rw = dict(it.get("rewrite") or {})
        main, extra = split_instructions(_s(rw.get("replacement_text")), contract_text)
        if not extra:
            out.append(it)
            continue
        it = {**it, "rewrite": {**rw, "replacement_text": main}}
        out.append(it)
        for k, ex in enumerate(extra):
            base = _s(it.get("clause_path"))
            art = re.search(r"제\s*\d+\s*조(?:의\s*\d+)?", base)
            ref = ex["ref"]
            path = f"{art.group(0)} {ref}".strip() if art and not re.search(r"제\s*\d+\s*조", ref) else (ref or base)
            out.append({**it, "id": f"{_s(it.get('id'))}{'b' if k == 0 else chr(99 + k)}", "clause_path": path,
                        "quote": ex["target"] or _s(it.get("quote")),
                        "rewrite": {"location": path, "target_text": ex["target"], "replacement_text": ex["replacement"]},
                        "_split_unplaced": not ex["target"]})
    return out


def to_review(out: dict[str, Any], *, contract_text: str, allowed_text: str = "") -> ProtoResult:
    from runtime.review.direction_gate import _added_part, check_added_text, check_weakening, expand_labels
    from runtime.review.output_quality_gate import _in_source, source_key

    src = source_key(contract_text)
    # 엔진 호칭은 "용역제공자(퍼시스)" 처럼 괄호 설명이 붙어 나온다 — 계약서의 "“용역제공자”는" 과 맞추려면 괄호를 뗀다.
    # 떼지 않으면 우리 주어를 못 알아봐 우리에게 유리한 수정(기보유 지식재산 유보, 인격권 이용 축소)을 '우리 보호 삭제' 로
    # 걷어 냈다(2026-12-16 실측, 컨설팅 용역계약).
    from runtime.review.direction_gate import resolve_party_label

    _o = resolve_party_label(_s((out.get("our_party") or {}).get("label")), contract_text)
    _t = resolve_party_label(_s(out.get("counterparty_label")), contract_text)
    from runtime.review.checklists.provider_exposure import we_are_customer
    from runtime.review.direction_gate import narrows_their_liability

    customer = bool(_o and _t and we_are_customer(contract_text, _o, _t, _s((out.get("our_party") or {}).get("role"))))
    ours = expand_labels([x for x in (_o,) if x], contract_text)
    theirs = [x for x in expand_labels([x for x in (_t,) if x], contract_text) if x not in ours]
    crs: list[dict[str, Any]] = []
    dropped: list[dict[str, str]] = []
    for n, it in enumerate(_split_issue_instructions(out.get("issues") or [], contract_text), 1):
        iid = _s(it.get("id")) or f"P{n}"
        q = _s(it.get("quote")).strip()
        if q and not _in_source(q, src):
            dropped.append({"id": iid, "why": "인용이 원문에 없음", "quote": q[:80]})
            continue
        if not q and not it.get("missing_clause"):
            dropped.append({"id": iid, "why": "원문 인용 없음", "quote": ""})
            continue
        rw = it.get("rewrite") or {}
        target = _s(rw.get("target_text")).strip()
        repl = _strip_dangling_quote(_s(rw.get("replacement_text")).strip(), target)
        if target and not repl and _s(it.get("action_type")) in ("필수수정", "권장수정"):
            # 문장 삭제 — 같은 항의 앞 문장까지 바꿀 대상으로 잡고 앞 문장만 남긴다(빈 수정 문구는 반영되지 않았다,
            # 2026-12-16 실측: 위약벌 문장 삭제가 사라짐)
            target, repl = _deletion_as_replace(target, contract_text)
        ri: dict[str, Any] | None = None
        if repl and (it.get("_split_unplaced") or has_meta_instruction(repl)):
            # 바꿀 자리를 못 찾은 분리 수정, 또는 작업 지시가 남은 문구 — 계약서에 넣지 않는다(쟁점·조치는 남긴다)
            dropped.append({"id": iid, "why": "수정 문구에 작업 지시가 섞였거나 바꿀 자리를 찾지 못함 — 법무가 문구 확정",
                            "quote": repl[:80]})
            repl = ""
        if repl:
            ok = not target or _in_source(target, src)
            compliance = _s(it.get("compliance_basis")).strip()
            if ok and ours and not compliance:
                # 법령 준수를 위해 우리 권리를 좁히는 수정(원칙 8)은 근거 법령이 있으면 '우리에게 불리' 로 걷어내지 않는다
                ok = not check_added_text(_added_part(target, repl), contract_text=contract_text, ours=ours, theirs=theirs,
                                          original=target)
                ok = ok and not check_weakening(target, repl, ours=ours, theirs=theirs)
                if ok and customer and narrows_their_liability(target, repl, ours=ours, theirs=theirs):
                    # 우리가 서비스를 받는 쪽인데 상대방(양쪽) 배상 범위를 줄이는 수정 — 우리가 받을 배상이 줄어든다
                    # 쟁점 자체가 우리 쪽 이익과 반대라 전달본에서도 뺀다
                    dropped.append({"id": iid, "why": "우리가 받는 쪽인데 상대방 배상 범위·한도를 줄이는 수정 — 쟁점째 뺌",
                                    "quote": target[:80]})
                    continue
            if ok:
                repl, n_blank = blank_new_terms(repl, contract_text, allowed_text)
            if ok:
                loc = _s(rw.get("location")) or _s(it.get("clause_path"))
                m_new = re.match(r"\s*제\s*(\d+)\s*조\s*[(（\[]", repl) if not target else None
                if m_new and not re.match(rf"\s*제\s*{int(m_new.group(1)) - 1}\s*조\s*뒤에\s*제\s*{m_new.group(1)}\s*조\s*신설\s*$", loc):
                    # 수정 문구가 새 조 머리글("제28조 (특약) ① …")인데 위치는 "제27조 제2항 뒤에 제3항 신설" — 새 조로 넣는다
                    # (2026-12-16 실측: 신설 조 안의 참조가 제27조의 항으로 읽혀 보류됨)
                    n = int(m_new.group(1))
                    loc = f"제{n - 1}조 뒤에 제{n}조 신설"
                ri = {"edit_type": "replace" if target else "insert_after", "target_text": target,
                      "replacement_text": repl, "edit_location": loc,
                      "blanked_terms": n_blank}
                if not target and _s(rw.get("anchor_text")).strip():
                    ri["anchor_text"] = _s(rw.get("anchor_text"))   # 호·항 신설의 기준 단락(placement.place)
            else:
                dropped.append({"id": iid, "why": "수정 문구 걷어냄(원문 대상 없음 또는 우리에게 불리한 방향)", "quote": target[:80]})
        checks = [{"what": _s(c.get("what")), "who": _s(c.get("who")) or "사업부", "when": _s(c.get("when")) or "서명 전"}
                  for c in it.get("outside_actions") or [] if _s(c.get("what")).strip()]
        crs.append({
            "clause_id": iid, "finding_id": iid, "display_path": _s(it.get("clause_path")),
            # 조 번호 — 반영 후 참조 검사가 조 없이 쓴 "제1항" 을 이 조의 항으로 읽는다(없으면 모든 "제N항" 이 참조 불명확으로 보류됐다)
            "article_number": _article_of(_s(it.get("clause_path")) or _s(rw.get("location"))),
            "clause_title": _s(it.get("clause_title")), "issue_title": _s(it.get("title")),
            "risk_tier": it.get("risk"), "severity": it.get("risk"), "review_category": _CAT.get(_s(it.get("action_type")), "권장수정"),
            "is_requested_clause_review": True,   # 제목·현재·위험·조치 문장을 잘라 쓰지 않고 그대로 싣는다
            "brief_current": _s(it.get("current")), "brief_risk": _s(it.get("problem")), "brief_action": blank_new_terms(split_action(_s(it.get("action")))[0], contract_text, allowed_text)[0],
            "brief_checks": checks, "original_text": q, "problem": _s(it.get("problem")),
            "redline_instruction": ri, "suggested_rewrite": repl if ri else None,
            "has_rewrite_change": bool(ri), "is_prototype": True,
            "compliance_basis": _s(it.get("compliance_basis")).strip(),
            "fallback": split_action(_s(it.get("action")))[1],
            "counterparty_note": split_action(_s(it.get("action")))[2],
            "benefit": action_parts(_s(it.get("action")))["benefit"],
            "our_effect": action_parts(_s(it.get("action"))).get("our_effect", ""),
            "acceptance": action_parts(_s(it.get("action")))["acceptance"],
        })
    kept = {c["finding_id"] for c in crs}
    coverage = []
    for n, a in enumerate(out.get("answers") or [], 1):
        ans = " ".join(x for x in (_s(a.get("conclusion")), _s(a.get("reasons")), _s(a.get("risk"))) if x.strip())
        coverage.append({"issue_id": f"Q{n}", "request_index": n, "normalized_issue": _s(a.get("question")),
                         "brief_answer": ans, "judgment": ans,
                         "matched_finding_ids": [i for i in a.get("issue_ids") or [] if i in kept],
                         "required_action": "; ".join(x for x in (_s(a.get("contract_actions")), _s(a.get("outside_actions"))) if x.strip()),
                         "request_status": "반영" if ans.strip() else "미반영"})
    # 이후 검증(revision_set_check 등)도 계약서 정의어로 우리·상대방 문장을 가린다 — 엔진이 쓴 이름은 따로 둔다
    meta = {"party_role": {"our_label": _o or _s((out.get("our_party") or {}).get("label")),
                           "our_role": _s((out.get("our_party") or {}).get("role")),
                           "counterparty_label": _t or _s(out.get("counterparty_label")),
                           "engine_our_label": _s((out.get("our_party") or {}).get("label")),
                           "engine_counterparty_label": _s(out.get("counterparty_label"))},
            "prototype": {"deal_summary": out.get("deal_summary"), "money_flows": out.get("money_flows"),
                          "regulatory": out.get("regulatory"), "clause_sweep": out.get("clause_sweep"),
                          "confirm_questions": out.get("confirm_questions"), "dropped": dropped,
                          "checklist": parse_rows(out.get("checklist"), ("type", "item", "status", "issue_ids")),
                          "criteria_check": parse_rows(out.get("criteria_check"), ("item", "applies", "reason", "issue_ids"))}}
    return ProtoResult(clause_results=crs, meta=meta, coverage=coverage, dropped=dropped)


def build_brief(pr: ProtoResult, *, contract_text: str, clauses: list[Any] | None, answers: dict[str, Any] | None):
    from runtime.review.business_brief import build_business_brief

    high = [c for c in pr.clause_results if c["risk_tier"] == "HIGH"]
    med = [c for c in pr.clause_results if c["risk_tier"] != "HIGH"]
    general = [{"what": q, "who": "사업부", "when": "서명 전"} for q in (pr.meta["prototype"].get("confirm_questions") or [])]
    if general and pr.clause_results:
        pr.clause_results[0].setdefault("brief_checks", []).extend(general)
    pr_role = pr.meta["party_role"]
    return build_business_brief(
        clause_results=pr.clause_results, high_issues=high, medium_issues=med, user_review_coverage=pr.coverage,
        clauses=clauses, contract_text=contract_text, answers=answers,
        our_labels=[pr_role["our_label"]] if pr_role["our_label"] else None,
        their_labels=[pr_role["counterparty_label"]] if pr_role["counterparty_label"] else None,
    )


__all__ = ["CostCapExceeded", "ProtoResult", "ReplayMiss", "SCHEMA", "build_brief", "cache_key", "call_claude",
           "docx_images", "estimate_cost", "load_config", "to_review"]
