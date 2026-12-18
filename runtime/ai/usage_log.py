"""모든 유료 AI 호출의 토큰·비용 기록(2026-12-11).

세션에는 사내변호사 엔진 비용만 남아, 사전 질문·문안 다듬기·검증 보정 같은 다른 호출이 얼마나 드는지 알 수 없었다.
호출마다 한 줄씩 runtime/data/ai_usage.jsonl 에 남긴다(키·계약 내용은 남기지 않는다).
"""
from __future__ import annotations

import inspect
import json
import threading
import time
from pathlib import Path
from typing import Any

_PATH = Path(__file__).resolve().parents[1] / "data" / "ai_usage.jsonl"
_LOCK = threading.Lock()
_PRICE_FILE = Path(__file__).resolve().parents[1] / "prototype" / "config.json"


def _price(model: str) -> dict[str, float] | None:
    try:
        table = json.loads(_PRICE_FILE.read_text(encoding="utf-8")).get("price_per_mtok") or {}
    except (OSError, ValueError):
        return None
    if model in table:
        return table[model]
    return next((v for k, v in table.items() if model.startswith(k)), None)


def usd_of(model: str, usage: dict[str, Any]) -> float | None:
    p = _price(model or "")
    if not p:
        return None
    inp = int(usage.get("input_tokens") or 0)
    out = int(usage.get("output_tokens") or 0)
    cr = int(usage.get("cache_read_input_tokens") or 0)
    cw = int(usage.get("cache_creation_input_tokens") or 0)
    w1h = min(cw, int(usage.get("cache_creation_1h_input_tokens") or 0))   # 1시간 캐시 쓰기는 2배
    return round((inp * p["input"] + (cw - w1h) * p["input"] * 1.25 + w1h * p["input"] * 2.0 + cr * p.get("cache_read", p["input"] * 0.1)
                  + out * p["output"]) / 1e6, 5)


def _caller() -> str:
    """runtime/ai 밖에서 처음 만나는 호출 위치(모듈:함수) — 어느 단계 호출인지."""
    for fr in inspect.stack()[2:12]:
        f = fr.filename.replace("\\", "/")
        if "/runtime/" in f and "/runtime/ai/" not in f:
            return f.split("/runtime/", 1)[1].removesuffix(".py").replace("/", ".") + ":" + fr.function
    return "?"


def record(*, provider: str, model: str, usage: dict[str, Any] | None, stage: str = "", seconds: float | None = None) -> None:
    import os
    if os.environ.get("AOURIBOT_DOTENV_DISABLED") == "1" and not os.environ.get("AOURIBOT_USAGE_LOG_PATH"):
        return   # 테스트 실행(conftest 가 키를 지운 상태)은 실제 기록 파일을 건드리지 않는다
    usage = dict(usage or {})
    row = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "provider": provider, "model": model, "stage": stage or _caller(),
           "input": int(usage.get("input_tokens") or 0), "output": int(usage.get("output_tokens") or 0),
           "cache_read": int(usage.get("cache_read_input_tokens") or 0),
           "cache_write": int(usage.get("cache_creation_input_tokens") or 0),
           "usd": usd_of(model, usage), "seconds": seconds}
    try:
        with _LOCK:
            path = Path(os.environ.get("AOURIBOT_USAGE_LOG_PATH") or _PATH)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass
