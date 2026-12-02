"""평가 세트 채점 도구(2026-12-02) — 보류 배정 규칙과 판정 규칙을 고정한다."""
from __future__ import annotations

import json
import unittest

from runtime.evaluation.cases import EVAL_DIR, assign_split, load_cases
from runtime.evaluation.score import _group_hit, _k


class SplitTest(unittest.TestCase):
    def test_thirty_percent_per_type_and_stable(self) -> None:
        types = {f"a{i}": "A" for i in range(5)} | {f"b{i}": "B" for i in range(3)} | {"c0": "C"}
        s1 = assign_split(types, {})
        self.assertEqual(sum(1 for k, v in s1.items() if v == "holdout" and k.startswith("a")), 2)
        self.assertEqual(sum(1 for k, v in s1.items() if v == "holdout" and k.startswith("b")), 1)
        self.assertEqual(s1["c0"], "dev")
        # 새 케이스가 들어와도 기존 배정은 바뀌지 않는다
        s2 = assign_split(types | {"a5": "A", "a6": "A"}, s1)
        self.assertTrue(all(s2[k] == v for k, v in s1.items()))

    def test_pinned_never_holdout(self) -> None:
        types = {f"x{i}": "X" for i in range(4)}
        s = assign_split(types, {}, pinned_dev={"x0", "x1", "x2"})
        self.assertEqual(s["x0"], "dev")
        self.assertEqual(s["x3"], "holdout")

    def test_repo_split_matches_folders(self) -> None:
        cases = load_cases(include_external=False)
        split = json.loads((EVAL_DIR / "split.json").read_text(encoding="utf-8"))["split"]
        for c in cases:
            self.assertEqual(split[c.id], c.split, c.id)
            self.assertTrue(c.source.exists(), c.source)


class MatchTest(unittest.TestCase):
    def test_group_hit_ignores_spacing(self) -> None:
        self.assertTrue(_group_hit([["기한의 이익"]], _k("갑만 기한의이익을 상실한다")))
        self.assertTrue(_group_hit([["없음"], ["개인정보", "위탁"]], _k("개인정보 처리 위탁 계약")))
        self.assertFalse(_group_hit([["개인정보", "위탁"]], _k("개인정보 수집")))


if __name__ == "__main__":
    unittest.main()
