"""검토 시제품(2026-12-02) — Claude 를 부르지 않는 부분: 원문 근거 검증, 전달본 변환, 캐시 키, 이미지 선별."""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from runtime.prototype import review as P

TEXT = """용역 계약서
주식회사 갑(이하 "갑")과 주식회사 을(이하 "을")은 다음과 같이 계약을 체결한다.
제1조 (목적) 이 계약은 갑이 을에게 위탁하는 용역의 조건을 정한다.
제2조 (대금) 갑은 을에게 용역대금을 검수 완료 후 30일 이내에 지급한다.
제3조 (해지) 갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다.
"""


def _issue(**kw):
    d = {"id": "I1", "clause_path": "제2조", "clause_title": "대금", "quote": "용역대금을 검수 완료 후 30일 이내에 지급한다",
         "missing_clause": False, "title": "검수 기준 없음", "risk": "MEDIUM", "action_type": "권장수정",
         "current": "검수 기준이 없습니다.", "problem": "지급 시기를 두고 다툼이 생길 수 있습니다.", "action": "검수 기준을 넣습니다.",
         "rewrite": {"location": "제2조", "target_text": "", "replacement_text": ""}, "outside_actions": []}
    d.update(kw)
    return d


def _out(issues, answers=()):
    return {"our_party": {"label": "갑", "role": "발주자", "basis_quote": "주식회사 갑"}, "counterparty_label": "을",
            "deal_summary": "", "money_flows": [], "regulatory": [], "answers": list(answers), "issues": issues,
            "clause_sweep": [], "confirm_questions": []}


class GroundingTest(unittest.TestCase):
    def test_fabricated_quote_dropped_real_kept(self) -> None:
        pr = P.to_review(_out([_issue(), _issue(id="I2", quote="을은 모든 손해를 무제한 배상한다")]), contract_text=TEXT)
        self.assertEqual([c["finding_id"] for c in pr.clause_results], ["I1"])
        self.assertEqual(pr.dropped[0]["id"], "I2")

    def test_missing_clause_allowed_without_quote(self) -> None:
        pr = P.to_review(_out([_issue(quote="", missing_clause=True, clause_path="")]), contract_text=TEXT)
        self.assertEqual(len(pr.clause_results), 1)
        pr = P.to_review(_out([_issue(quote="")]), contract_text=TEXT)
        self.assertEqual(len(pr.clause_results), 0)

    def test_rewrite_kept_when_grounded_dropped_when_bad_direction(self) -> None:
        good = _issue(rewrite={"location": "제2조", "target_text": "갑은 을에게 용역대금을 검수 완료 후 30일 이내에 지급한다.",
                               "replacement_text": "갑은 을에게 용역대금을 검수 완료 후 30일 이내에 지급한다. 검수 기준은 별첨 1에 따른다."})
        bad = _issue(id="I3", clause_path="제3조", quote="갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다",
                     rewrite={"location": "제3조", "target_text": "갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다.",
                              "replacement_text": "갑은 을이 계약을 위반한 경우 이 계약을 해지할 수 있다. 다만 갑은 을의 사전 서면 동의가 있는 경우에 한하여 해지할 수 있다."})
        pr = P.to_review(_out([good, bad]), contract_text=TEXT)
        by = {c["finding_id"]: c for c in pr.clause_results}
        self.assertIsNotNone(by["I1"]["redline_instruction"])
        self.assertIsNone(by["I3"]["redline_instruction"])   # 쟁점은 남고 수정 문구만 걷는다

    def test_brief_built_with_answers_and_gate(self) -> None:
        ans = {"question": "대금 조건이 적정한지", "conclusion": "지급 시기는 통상 범위이나 검수 기준이 없어 보완이 필요합니다.",
               "reasons": "", "risk": "", "contract_actions": "", "outside_actions": "", "issue_ids": ["I1"]}
        pr = P.to_review(_out([_issue()], [ans]), contract_text=TEXT)
        b = P.build_brief(pr, contract_text=TEXT, clauses=None, answers={})
        self.assertEqual(len(b.cards), 1)
        self.assertEqual(b.cards[0].title, "검수 기준 없음")
        self.assertEqual(b.requests[0].items, [b.cards[0].no])
        self.assertTrue(b.quality_gate["passed"], b.quality_gate)


class CacheTest(unittest.TestCase):
    def test_key_changes_with_procedure_or_model(self) -> None:
        cfg = P.load_config()
        k1 = P.cache_key(cfg, contract_text=TEXT, images=[], entity="갑", review_focus="", answers={})
        self.assertEqual(k1, P.cache_key(cfg, contract_text=TEXT, images=[], entity="갑", review_focus="", answers={}))
        self.assertNotEqual(k1, P.cache_key({**cfg, "model": "other"}, contract_text=TEXT, images=[], entity="갑",
                                            review_focus="", answers={}))
        self.assertNotEqual(k1, P.cache_key({**cfg, "procedure_version": "x"}, contract_text=TEXT, images=[], entity="갑",
                                            review_focus="", answers={}))

    def test_replay_miss_never_calls_api(self) -> None:
        with mock.patch.object(P, "CACHE_DIR", Path(__file__).parent / "_no_such_cache_dir"):
            with self.assertRaises(P.ReplayMiss):
                P.call_claude(contract_text=TEXT, entity="갑", review_focus="", answers={}, mode="replay")

    def test_cost_cap(self) -> None:
        with mock.patch.object(P, "CACHE_DIR", Path(__file__).parent / "_no_such_cache_dir"), \
                mock.patch.object(P, "load_config", return_value={**P.load_config(), "cost_cap_usd_per_contract": 0.0001}):
            with self.assertRaises(P.CostCapExceeded):
                P.call_claude(contract_text=TEXT, entity="갑", review_focus="", answers={})


class ImageFilterTest(unittest.TestCase):
    def test_case_b_table_image_selected(self) -> None:
        src = Path(__file__).resolve().parents[2] / "eval" / "sources" / "case_b_supporters.docx"
        imgs = P.docx_images(src)
        self.assertEqual(len(imgs), 1)
        self.assertEqual(imgs[0][0], "image/png")


if __name__ == "__main__":
    unittest.main()
