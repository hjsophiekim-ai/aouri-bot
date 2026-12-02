"""법무 항목 채점·외부 케이스 pin 배정(2026-12-02)."""
from __future__ import annotations

import json

from runtime.evaluation import score as S
from runtime.evaluation.cases import load_cases


def _ext(tmp_path, monkeypatch, docs):
    (tmp_path / "s.txt").write_text("제1조 (가상) 시험용 문서 첫째 줄.\n제2조 (가상) 시험용 문서 둘째 줄.", encoding="utf-8")
    for d in docs:
        (tmp_path / f"{d['id']}.json").write_text(json.dumps({"source": "s.txt", "type": "T", **d}, ensure_ascii=False),
                                                  encoding="utf-8")
    monkeypatch.setenv("AOURIBOT_EVAL_DIR", str(tmp_path))


def test_pins_and_basis_groups(tmp_path, monkeypatch):
    docs = [{"id": f"g{i}", "basis": "legal_final"} for i in range(10)]
    docs += [{"id": "p0", "basis": "legal_final", "pin": "dev"}, {"id": "h0", "basis": "judge_only", "pin": "holdout"}]
    _ext(tmp_path, monkeypatch, docs)
    cs = {c.id: c for c in load_cases() if c.origin == "external"}
    assert cs["p0"].split == "dev" and cs["h0"].split == "holdout"
    assert sum(1 for i in range(10) if cs[f"g{i}"].split == "holdout") == 3   # round_half_up(0.3*11) 중 pin 빼고


def test_legal_items_unscored_without_judge_and_scored_with(tmp_path, monkeypatch):
    _ext(tmp_path, monkeypatch, [{"id": "L", "basis": "legal_final", "pin": "dev",
                                  "expect": {"legal_items": [{"id": "L1", "kind": "edit", "before": "a", "after": "b"},
                                                             {"id": "L2", "kind": "edit", "before": "c", "after": "d"}]}}])
    case = next(c for c in load_cases() if c.id == "L")
    r = S.score_case(case)
    assert r.unscored and S.aggregate([r])["n_scored"] == 0

    import runtime.evaluation.judge as J

    monkeypatch.setattr(J, "judge_legal_items", lambda **kw: {
        "legal": {"L1": {"substantive": True, "status": "caught", "matched": []},
                  "L2": {"substantive": True, "status": "partial", "matched": []}},
        "extra": {}, "usd": 0.0, "cached": True})
    r2 = S.score_case(case, judge="replay")
    assert not r2.unscored and r2.legal_total == 2 and r2.parts["legal"] == 0.75
