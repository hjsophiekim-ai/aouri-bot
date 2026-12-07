"""AnthropicProvider 가 최신 모델에서도 본문을 돌려주는지(2026-12-07).

사전 질문 생성을 Claude 로 돌리자 두 가지로 실패했다.
1) Sonnet 5.5 는 temperature 를 받지 않아 400 을 낸다.
2) 기본으로 생각(thinking)부터 해서 max_tokens 를 다 쓰고 본문이 비었다.
네트워크 없이 urlopen 을 바꿔 끼워 두 동작을 고정한다.
"""
from __future__ import annotations

import io
import json
import unittest
from unittest import mock
from urllib.error import HTTPError

from runtime.ai import anthropic_provider as ap
from runtime.ai.provider import AIMessage, AIRequest


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ok(text: str) -> _Resp:
    body = {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}], "usage": {"input_tokens": 1, "output_tokens": 1}}
    return _Resp(json.dumps(body).encode("utf-8"))


def _err(msg: str) -> HTTPError:
    body = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": msg}}).encode()
    return HTTPError(ap.ANTHROPIC_API_URL, 400, "Bad Request", {}, io.BytesIO(body))


def _req() -> AIRequest:
    return AIRequest(model="m", messages=[AIMessage(role="user", content="hi")], temperature=0.1, max_tokens=50, timeout_sec=5)


class AnthropicProviderParamsTest(unittest.TestCase):
    def test_sends_thinking_off(self):
        sent: list[dict] = []

        def fake(r, timeout=None):
            sent.append(json.loads(r.data))
            return _ok('{"a":1}')

        with mock.patch.object(ap, "urlopen", fake):
            out = ap.AnthropicProvider(api_key="k", model="m").complete(_req())
        self.assertEqual(out.content, '{"a":1}')
        self.assertEqual(sent[0]["thinking"], {"type": "between_tools"})

    def test_drops_rejected_temperature_and_remembers(self):
        sent: list[dict] = []

        def fake(r, timeout=None):
            body = json.loads(r.data)
            sent.append(body)
            if "temperature" in body:
                raise _err("`temperature` is deprecated for this model.")
            return _ok("ok")

        p = ap.AnthropicProvider(api_key="k", model="m")
        with mock.patch.object(ap, "urlopen", fake):
            self.assertEqual(p.complete(_req()).content, "ok")
            self.assertEqual(p.complete(_req()).content, "ok")
        # 첫 호출: 거부 → 재시도, 두 번째 호출은 처음부터 temperature 없이 1회.
        self.assertEqual(len(sent), 3)
        self.assertNotIn("temperature", sent[2])

    def test_drops_rejected_thinking_for_old_models(self):
        def fake(r, timeout=None):
            if "thinking" in json.loads(r.data):
                raise _err("thinking.type: Input tag 'between_tools' found using 'type' does not match any of the expected tags")
            return _ok("ok")

        with mock.patch.object(ap, "urlopen", fake):
            self.assertEqual(ap.AnthropicProvider(api_key="k", model="m").complete(_req()).content, "ok")

    def test_other_errors_still_raise(self):
        def fake(r, timeout=None):
            raise _err("invalid x-api-key")

        with mock.patch.object(ap, "urlopen", fake):
            with self.assertRaises(RuntimeError):
                ap.AnthropicProvider(api_key="k", model="m").complete(_req())


if __name__ == "__main__":
    unittest.main()
