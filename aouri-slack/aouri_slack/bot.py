"""슬랙 이벤트 처리 — DM 과 @아우리봇 멘션에 답한다. 슬랙 연결(bolt)과 떨어진 핵심 동작이라 시험에서 가짜 클라이언트로 돌린다."""
from __future__ import annotations

import datetime as _dt
import hashlib
import logging
import re
import threading
import time
from collections import defaultdict
from typing import Any, Callable

from .answer import Reply, answer
from .config import Settings

log = logging.getLogger("aouri_slack")

THINKING = "좋은 질문이에요! 답변을 준비하고 있어요… :hourglass_flowing_sand:"
FAILED = "앗, 지금은 답변을 드리기 어려워요. 죄송해요! 잠시 후 다시 물어봐 주시고, 급한 일이면 {contact}에 문의해 주세요."
LIMITED = "오늘 질문 한도({n}건)를 다 쓰셨어요. 내일 또 편하게 물어봐 주세요! 급한 일이면 {contact}에 문의해 주세요."


class Limiter:
    """사람마다 하루 질문 수 제한(모델을 부르는 질문만 센다)."""

    def __init__(self, per_day: int):
        self.per_day = per_day
        self._n: dict[tuple[str, str], int] = defaultdict(int)
        self._lock = threading.Lock()

    def take(self, user: str) -> bool:
        key = (user, _dt.date.today().isoformat())
        with self._lock:
            if self._n[key] >= self.per_day:
                return False
            self._n[key] += 1
            return True


class Threads:
    """스레드별 최근 대화(후속 질문에 앞 내용을 이어서 답하도록). 메모리에만 두고 1시간 뒤 버린다."""

    def __init__(self, max_turns: int = 6, ttl_sec: int = 3600):
        self.max_turns, self.ttl = max_turns, ttl_sec
        self._h: dict[tuple[str, str], tuple[float, list[dict[str, str]]]] = {}
        self._lock = threading.Lock()

    def get(self, key: tuple[str, str]) -> list[dict[str, str]]:
        with self._lock:
            now = time.time()
            for k in [k for k, (t, _) in self._h.items() if now - t > self.ttl]:
                del self._h[k]
            return list(self._h.get(key, (0, []))[1])

    def add(self, key: tuple[str, str], question: str, reply: str) -> None:
        with self._lock:
            hist = self._h.get(key, (0, []))[1] + [{"role": "user", "content": question},
                                                   {"role": "assistant", "content": reply}]
            self._h[key] = (time.time(), hist[-2 * self.max_turns:])


def _anon(user: str) -> str:
    return hashlib.sha256(user.encode()).hexdigest()[:10]


class AouriSlackBot:
    def __init__(self, settings: Settings, ask: Callable[[list[dict[str, str]], str], tuple[dict[str, str], float]]):
        self.s = settings
        self.ask = ask
        self.limiter = Limiter(settings.daily_limit_per_user)
        self.threads = Threads()
        self.bot_user_id = ""

    # ── 이벤트 ──
    def on_mention(self, event: dict[str, Any], client: Any) -> None:
        """채널에서 @아우리봇 — 스레드로 답한다."""
        self._handle(event, client, thread_ts=event.get("thread_ts") or event.get("ts"))

    def on_message(self, event: dict[str, Any], client: Any) -> None:
        """DM. 봇 메시지·수정·삭제 알림은 넘기고, 파일 올린 메시지는 받는다."""
        if event.get("channel_type") != "im" or event.get("bot_id"):
            return
        if event.get("subtype") not in (None, "file_share"):
            return
        self._handle(event, client, thread_ts=event.get("thread_ts"))

    # ── 처리 ──
    def _handle(self, event: dict[str, Any], client: Any, thread_ts: str | None) -> None:
        channel, user = event.get("channel", ""), event.get("user", "")
        text = re.sub(r"<@[A-Z0-9]+>", "", event.get("text") or "").strip()
        has_files = bool(event.get("files"))
        key = (channel, thread_ts or "dm")
        contact = self.s.legal_team_contact

        def ask(history: list[dict[str, str]], q: str) -> tuple[dict[str, str], float]:
            if not self.limiter.take(user):
                raise _Limited
            return self.ask(history, q)

        placeholder = None
        try:
            from .answer import looks_like_contract_request
            if text and not looks_like_contract_request(text, has_files, self.s.max_question_chars):
                placeholder = client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=THINKING)
            reply = answer(text, history=self.threads.get(key), has_files=has_files, aouribot_url=self.s.aouribot_url,
                           legal_contact=contact, max_chars=self.s.max_question_chars, ask=ask)
        except _Limited:
            reply = Reply("limited", LIMITED.format(n=self.s.daily_limit_per_user, contact=contact))
        except Exception as exc:  # noqa: BLE001 - 어떤 오류든 사용자에게는 짧게 알린다
            log.warning("answer failed: %s", type(exc).__name__)
            reply = Reply("error", FAILED.format(contact=contact))
        self._post(client, channel, thread_ts, reply.text, placeholder)
        if reply.model_called:
            self.threads.add(key, text, reply.text)
        # 질문 내용은 남기지 않는다 — 누가(익명화) 어떤 경로로 얼마를 썼는지만
        log.info("user=%s route=%s model=%s usd=%.4f", _anon(user), reply.route, reply.model_called, reply.usd)

    @staticmethod
    def _post(client: Any, channel: str, thread_ts: str | None, text: str, placeholder: Any) -> None:
        ts = (placeholder or {}).get("ts") if placeholder is not None else None
        if ts:
            client.chat_update(channel=channel, ts=ts, text=text)
        else:
            client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=text)


class _Limited(Exception):
    pass
