from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from runtime.ai.provider import AIMessage, AIRequest, AIResponse, AIUsage

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicProvider:
    def __init__(self, *, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model
        # 모델이 거부한 선택 파라미터(temperature·thinking)는 이후 호출부터 보내지 않는다.
        self._rejected: dict[str, set[str]] = {}

    def complete(self, req: AIRequest) -> AIResponse:
        model = req.model or self._model

        system_content = ""
        messages: list[dict[str, str]] = []
        for m in req.messages:
            if m.role == "system":
                system_content = m.content
            else:
                messages.append({"role": m.role, "content": m.content})

        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": req.max_tokens,
            "messages": messages,
        }
        if system_content:
            payload["system"] = system_content
        rejected = self._rejected.setdefault(model, set())
        if req.temperature is not None and "temperature" not in rejected:
            payload["temperature"] = req.temperature
        # 이 프로바이더는 사전 질문·문안 다듬기 같은 짧은 단일 호출용이다. 최신 모델
        # (Sonnet 5.5 등)은 기본으로 생각(thinking)부터 해서 max_tokens 를 다 쓰고
        # 본문이 빈 채로 끝난다(2026-12-07 사전 질문 생성 실패 원인). 그래서 생각을
        # 끈다. 이 모델에서 생각을 끄는 값은 {"type": "between_tools"} 다.
        if "thinking" not in rejected:
            payload["thinking"] = {"type": "between_tools"}

        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
        }

        def _post(body: dict[str, Any]) -> str:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            http_req = Request(ANTHROPIC_API_URL, data=data, headers=headers, method="POST")
            try:
                with urlopen(http_req, timeout=req.timeout_sec) as res:
                    return res.read().decode("utf-8", errors="replace")
            except HTTPError as exc:
                try:
                    msg = exc.read().decode("utf-8", errors="replace")
                except Exception:
                    msg = str(exc)
                raise RuntimeError(msg) from exc

        # 모델이 받지 않는 선택 파라미터가 있으면(예: Sonnet 5.5 의 "`temperature`
        # is deprecated", 구형 모델의 thinking 값 오류) 그 파라미터만 빼고 다시
        # 보낸다. 파라미터마다 한 번씩만 재시도한다(2026-12-07).
        while True:
            try:
                raw = _post(payload)
                break
            except RuntimeError as exc:
                msg = str(exc)
                bad = next((k for k in ("temperature", "thinking") if k in payload and k in msg), None)
                if bad is None:
                    raise
                payload.pop(bad, None)
                rejected.add(bad)

        obj = json.loads(raw) if raw else {}
        content = ""
        if isinstance(obj, dict):
            content_blocks = obj.get("content")
            if isinstance(content_blocks, list):
                for block in content_blocks:
                    if isinstance(block, dict) and block.get("type") == "text":
                        content = str(block.get("text") or "")
                        break

        usage_obj = obj.get("usage") if isinstance(obj, dict) else None
        usage = None
        if isinstance(usage_obj, dict):
            inp = usage_obj.get("input_tokens")
            out = usage_obj.get("output_tokens")
            usage = AIUsage(
                input_tokens=int(inp) if inp is not None else None,
                output_tokens=int(out) if out is not None else None,
                total_tokens=None,
            )
        if isinstance(usage_obj, dict):
            from runtime.ai.usage_log import record as _record_usage
            _record_usage(provider="anthropic", model=str(obj.get("model") or model), usage=usage_obj)
        return AIResponse(content=content, usage=usage, raw=obj if isinstance(obj, dict) else None)
