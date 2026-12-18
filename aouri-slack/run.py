"""아우리봇 슬랙 연결 실행: python run.py

Socket Mode 로 슬랙에 바깥으로만 연결하므로 서버를 외부에 열 필요가 없다."""
from __future__ import annotations

import logging

import anthropic
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from aouri_slack.answer import call_claude
from aouri_slack.bot import AouriSlackBot
from aouri_slack.config import Settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    s = Settings.from_env()
    claude = anthropic.Anthropic()   # ANTHROPIC_API_KEY 는 환경변수에서 읽는다
    bot = AouriSlackBot(s, ask=lambda history, q: call_claude(claude, model=s.model, history=history, question=q))

    app = App(token=s.slack_bot_token)
    bot.bot_user_id = app.client.auth_test()["user_id"]
    app.event("app_mention")(lambda event, client: bot.on_mention(event, client))
    app.event("message")(lambda event, client: bot.on_message(event, client))
    logging.getLogger("aouri_slack").info("아우리봇 슬랙 연결 시작 (model=%s)", s.model)
    SocketModeHandler(app, s.slack_app_token).start()


if __name__ == "__main__":
    main()
