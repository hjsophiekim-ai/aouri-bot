"""가짜 슬랙·가짜 모델로 동작 확인."""
import unittest

from aouri_slack.answer import format_reply, looks_like_contract_request
from aouri_slack.bot import AouriSlackBot
from aouri_slack.config import Settings

URL = "https://apps.example.test/aouribot"


class FakeClient:
    def __init__(self):
        self.posts, self.updates = [], []

    def chat_postMessage(self, **kw):
        self.posts.append(kw)
        return {"ts": f"p{len(self.posts)}"}

    def chat_update(self, **kw):
        self.updates.append(kw)
        return {"ok": True}


def make_bot(route="answer", text="지체상금은 납기를 어겼을 때 내는 약정 배상금이에요.", limit=30):
    calls = []

    def ask(history, q):
        calls.append((list(history), q))
        return {"route": route, "answer": text}, 0.003

    s = Settings(slack_bot_token="x", slack_app_token="y", aouribot_url=URL, legal_team_contact="법무팀",
                 daily_limit_per_user=limit)
    return AouriSlackBot(s, ask=ask), calls


class BotTest(unittest.TestCase):
    def test_simple_question_answered_with_footer(self):
        bot, calls = make_bot()
        c = FakeClient()
        bot.on_message({"channel_type": "im", "channel": "D1", "user": "U1", "text": "지체상금이 뭐야?", "ts": "1"}, c)
        self.assertEqual(len(calls), 1)
        self.assertEqual("답변을 준비" in c.posts[0]["text"], True)       # 먼저 '준비 중' 표시
        final = c.updates[0]["text"]
        self.assertIn("지체상금은", final)
        self.assertIn(URL, final)
        self.assertIn("더 정확하고 구체적인 문의는 법무팀에 해 주세요", final)

    def test_file_upload_goes_to_aouribot_without_model(self):
        bot, calls = make_bot()
        c = FakeClient()
        bot.on_message({"channel_type": "im", "subtype": "file_share", "channel": "D1", "user": "U1",
                        "text": "이 계약서 봐줘", "files": [{"id": "F1"}], "ts": "1"}, c)
        self.assertEqual(calls, [])
        self.assertIn(URL, c.posts[0]["text"])
        self.assertIn("열어 보지 않아요", c.posts[0]["text"])

    def test_pasted_contract_goes_to_aouribot(self):
        self.assertTrue(looks_like_contract_request("제1조 목적\n…\n제2조 정의\n…\n제3조 기간\n…", False, 2000))
        self.assertFalse(looks_like_contract_request("NDA 비밀유지 기간 3년이면 짧아?", False, 2000))
        self.assertTrue(looks_like_contract_request("가" * 2500, False, 2000))

    def test_hard_question_routes_to_legal_team(self):
        bot, _ = make_bot(route="legal_team", text="내용증명은 상대방에게 의사를 공식적으로 알리는 문서예요.")
        c = FakeClient()
        bot.on_mention({"channel": "C1", "user": "U1", "text": "<@UBOT> 거래처가 소송한대요 어떡해요", "ts": "9"}, c)
        self.assertEqual(c.posts[0]["thread_ts"], "9")                           # 채널에서는 스레드로
        self.assertIn("내용증명은", c.updates[0]["text"])                           # 일반 법률 내용을 먼저 답한다
        self.assertIn(":scales: 더 정확하고 구체적인 문의는 *법무팀* 에 해 주세요.", c.updates[0]["text"])

    def test_follow_up_keeps_thread_context(self):
        bot, calls = make_bot()
        c = FakeClient()
        ev = {"channel": "C1", "user": "U1", "ts": "9"}
        bot.on_mention({**ev, "text": "<@UBOT> 지체상금이 뭐야?"}, c)
        bot.on_mention({**ev, "text": "<@UBOT> 보통 몇 퍼센트야?", "thread_ts": "9", "ts": "10"}, c)
        self.assertEqual(len(calls[1][0]), 2)                                    # 앞 질문·답변을 함께 보낸다

    def test_daily_limit(self):
        bot, calls = make_bot(limit=1)
        c = FakeClient()
        for ts in ("1", "2"):
            bot.on_message({"channel_type": "im", "channel": "D1", "user": "U1", "text": "질문", "ts": ts}, c)
        self.assertEqual(len(calls), 1)
        self.assertIn("한도", c.updates[-1]["text"])

    def test_ignores_bot_and_edits(self):
        bot, calls = make_bot()
        c = FakeClient()
        bot.on_message({"channel_type": "im", "bot_id": "B1", "text": "hi"}, c)
        bot.on_message({"channel_type": "im", "subtype": "message_changed"}, c)
        bot.on_message({"channel_type": "channel", "text": "hi"}, c)
        self.assertEqual((calls, c.posts), ([], []))

    def test_model_error_is_short(self):
        s = Settings(slack_bot_token="x", slack_app_token="y", aouribot_url=URL, legal_team_contact="법무팀")

        def boom(h, q):
            raise RuntimeError("network")

        bot, c = AouriSlackBot(s, ask=boom), FakeClient()
        bot.on_message({"channel_type": "im", "channel": "D1", "user": "U1", "text": "질문", "ts": "1"}, c)
        self.assertIn("지금은 답변을 드리기 어려워요", c.updates[0]["text"])

    def test_format_contract_route(self):
        t = format_reply("contract_review", "", aouribot_url=URL, legal_contact="법무팀")
        self.assertIn(f"<{URL}|아우리봇 계약 검토>", t)


if __name__ == "__main__":
    unittest.main()
