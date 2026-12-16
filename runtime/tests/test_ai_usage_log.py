import json
import os
import tempfile
import unittest


class UsageLogTest(unittest.TestCase):
    def test_records_tokens_and_cost(self):
        from runtime.ai import usage_log

        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "u.jsonl")
            os.environ["AOURIBOT_USAGE_LOG_PATH"] = p
            try:
                usage_log.record(provider="anthropic", model="claude-sonnet-5-5",
                                 usage={"input_tokens": 1_000_000, "output_tokens": 100_000, "cache_read_input_tokens": 0})
            finally:
                os.environ.pop("AOURIBOT_USAGE_LOG_PATH")
            row = json.loads(open(p, encoding="utf-8").read().splitlines()[0])
        self.assertEqual(row["input"], 1_000_000)
        self.assertAlmostEqual(row["usd"], 3.0)
        self.assertTrue(row["stage"])


class QuestionPlanCacheTest(unittest.TestCase):
    def test_same_contract_plans_once(self):
        from unittest import mock

        import runtime.api.server as S
        from runtime.questions.contract_question_agent import ContractQuestionPlan

        S._QUESTION_PLAN_CACHE.clear()
        calls = []

        def fake(**kw):
            calls.append(kw)
            return ContractQuestionPlan(status="ai", deal_summary="x")

        with mock.patch.object(S, "_build_question_plan_uncached", side_effect=fake):
            for _ in range(5):
                S._build_question_plan(entity="e", contract_type="t", text="계약", review_focus=None, max_questions=5)
            S._build_question_plan(entity="e", contract_type="t", text="다른 계약", review_focus=None, max_questions=5)
        self.assertEqual(len(calls), 2)

    def test_failed_plan_is_not_cached(self):
        from unittest import mock

        import runtime.api.server as S
        from runtime.questions.contract_question_agent import ContractQuestionPlan

        S._QUESTION_PLAN_CACHE.clear()
        with mock.patch.object(S, "_build_question_plan_uncached",
                               return_value=ContractQuestionPlan(status="error")) as m:
            S._build_question_plan(entity="e", contract_type="t", text="x", review_focus=None, max_questions=5)
            S._build_question_plan(entity="e", contract_type="t", text="x", review_focus=None, max_questions=5)
        self.assertEqual(m.call_count, 2)

