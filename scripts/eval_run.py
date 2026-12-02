"""평가 세트 채점 — 전체·유형별·보류 세트(집계만)·자동 검사 위반 수.

    python scripts/eval_run.py                       # 채점 후 요약 출력
    python scripts/eval_run.py --save c2_baseline    # eval/baseline/c2_baseline.json 에 집계 저장
    python scripts/eval_run.py --compare c2_baseline # 저장된 기준과 비교(어떤 유형이든 하락하면 실패 코드 1)
    python scripts/eval_run.py --only case_b_supporters

보류(holdout) 세트는 케이스별 결과를 출력하지도, 파일에 쓰지도 않는다. 집계 점수만 낸다.
개발 세트의 케이스별 상세는 eval/out/dev_details.json(커밋하지 않음)에 쓴다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# ai=off 채점은 실제 API 키를 쓰지 않는다 — .env 를 읽지 않게 한다(conftest 와 같은 방식)
os.environ.setdefault("AOURIBOT_DOTENV_DISABLED", "1")
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from runtime.evaluation.cases import EVAL_DIR, load_cases  # noqa: E402
from runtime.evaluation.score import aggregate, score_case  # noqa: E402


def _fmt(v) -> str:
    return "-" if v is None else f"{v:.1f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ai", default="off", choices=["off"])
    ap.add_argument("--save", default="")
    ap.add_argument("--compare", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-external", action="store_true")
    a = ap.parse_args()

    cases = load_cases(include_external=not a.no_external)
    if a.only:
        cases = [c for c in cases if c.id == a.only]
        if cases and cases[0].split == "holdout":
            print("보류 세트 케이스는 단독으로 채점·출력하지 않습니다.")
            return 2
    results = []
    for c in cases:
        r = score_case(c, ai=a.ai)
        results.append(r)
        tag = "보류" if c.split == "holdout" else c.id
        print(f"  채점 {len(results):>2}/{len(cases)} {tag} ({r.seconds:.0f}s)", file=sys.stderr, flush=True)
    agg = aggregate(results)

    print(f"\n전체 {agg['n']}건  점수 {_fmt(agg['overall'])}   (개발 {agg['dev']['n']}건 {_fmt(agg['dev']['score'])} / "
          f"보류 {agg['holdout']['n']}건 {_fmt(agg['holdout']['score'])})")
    print("유형별: " + " | ".join(f"{t} {v['n']}건 {_fmt(v['score'])}" for t, v in agg["by_type"].items()))
    gv = agg["gate_violations"]
    print(f"자동 검사 위반 {gv['total']}건 (전달 보류 {gv['cases_blocked']}건) "
          + (", ".join(f"{k} {v}" for k, v in gv["by_category"].items()) or ""))
    mf = agg["must_find"]
    print(f"핵심 쟁점 {mf['found']}/{mf['total']} 전달본 도달, 내부에만 있음 {mf['internal_only']}건 · 오류 {agg['errors']}건 · "
          f"총 {agg['seconds']:.0f}초")
    dev = [r for r in results if r.split == "dev"]
    if dev:
        print("\n[개발 세트]")
        print(f"{'id':28} {'유형':8} {'점수':>5}  쟁점  금지위반 요청  지위 게이트")
        for r in sorted(dev, key=lambda x: (x.type, x.id)):
            nf = len(r.found) + len(r.missed)
            nq = len(r.requests_ok) + len(r.requests_bad)
            print(f"{r.id:28} {r.type:8} {r.score:5.1f}  {len(r.found)}/{nf:<3} {len(r.must_not_hits):^7} "
                  f"{len(r.requests_ok)}/{nq:<3} {('-' if r.role_ok is None else 'O' if r.role_ok else 'X'):^4} {r.gate_total}"
                  + (f"  ERROR {r.error}" if r.error else ""))
        out = EVAL_DIR / "out"
        out.mkdir(exist_ok=True)
        (out / "dev_details.json").write_text(json.dumps([r.to_dict() for r in dev], ensure_ascii=False, indent=2),
                                              encoding="utf-8")

    rc = 0
    if a.compare:
        base = json.loads((EVAL_DIR / "baseline" / f"{a.compare}.json").read_text(encoding="utf-8"))
        print(f"\n[비교: {a.compare}]")
        drops = []
        for key, cur, old in [("전체", agg["overall"], base.get("overall")),
                              ("보류", agg["holdout"]["score"], (base.get("holdout") or {}).get("score"))] + [
                (f"유형 {t}", v["score"], ((base.get("by_type") or {}).get(t) or {}).get("score"))
                for t, v in agg["by_type"].items()]:
            if cur is None or old is None:
                continue
            d = round(cur - old, 1)
            print(f"  {key}: {old:.1f} → {cur:.1f} ({d:+.1f})")
            if d < 0:
                drops.append(key)
        gd = gv["total"] - ((base.get("gate_violations") or {}).get("total") or 0)
        print(f"  자동 검사 위반: {(base.get('gate_violations') or {}).get('total')} → {gv['total']} ({gd:+d})")
        if drops:
            print("  하락: " + ", ".join(drops) + " — 반영하지 않는다")
            rc = 1
    if a.save:
        (EVAL_DIR / "baseline").mkdir(exist_ok=True)
        dev_scores = {r.id: r.score for r in dev}
        (EVAL_DIR / "baseline" / f"{a.save}.json").write_text(
            json.dumps({**agg, "dev_cases": dev_scores, "ai": a.ai}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n저장: eval/baseline/{a.save}.json")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
