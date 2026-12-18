"""설정 — 모두 환경변수(.env)에서 읽는다. 토큰·키는 코드와 로그에 남기지 않는다."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: Path) -> None:
    """간단한 .env 읽기(이미 설정된 환경변수는 덮어쓰지 않는다)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


@dataclass(frozen=True)
class Settings:
    slack_bot_token: str
    slack_app_token: str
    aouribot_url: str
    legal_team_contact: str
    model: str = "claude-sonnet-5-5"
    daily_limit_per_user: int = 30
    max_question_chars: int = 2000

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        missing = [k for k in ("SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "ANTHROPIC_API_KEY", "AOURIBOT_URL")
                   if not os.environ.get(k)]
        if missing:
            raise SystemExit(f".env 에 다음 값이 없습니다: {', '.join(missing)} (.env.example 참고)")
        return cls(
            slack_bot_token=os.environ["SLACK_BOT_TOKEN"],
            slack_app_token=os.environ["SLACK_APP_TOKEN"],
            aouribot_url=os.environ["AOURIBOT_URL"].strip(),
            legal_team_contact=os.environ.get("LEGAL_TEAM_CONTACT", "법무팀").strip() or "법무팀",
            model=os.environ.get("AOURI_SLACK_MODEL", "claude-sonnet-5-5").strip(),
            daily_limit_per_user=int(os.environ.get("DAILY_LIMIT_PER_USER", "30")),
            max_question_chars=int(os.environ.get("MAX_QUESTION_CHARS", "2000")),
        )
