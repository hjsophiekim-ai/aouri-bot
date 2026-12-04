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
    ap.add_argument("--ai", default="off", choices=["off", "prototype", "prototype:replay", "prototype:refresh", "counsel"],
                    help="off=기존 엔진(LLM 없음) / prototype=시제품(Claude, 저장본 있으면 재사용) / prototype:replay=저장본만")
    ap.add_argument("--estimate", action="store_true", help="시제품 예상 비용·시간만 출력하고 호출하지 않는다")
    ap.add_argument("--judge", default="", choices=["", "live", "replay"],
                    help="기대값에 없는 지적을 평가자(Claude)가 원문 근거로 타당/근거 없음으로 판정")
    ap.add_argument("--save", default="")
    ap.add_argument("--compare", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-external", action="store_true")
    ap.add_argument("--workers", type=int, default=1, help="시제품·평가자 실행 동시 호출 수")
    ap.add_argument("--dev-sample", type=int, default=0, help="개발 세트에서 유형이 고르게 섞인 N건만(sha256 순 유형 순환)")
    a = ap.parse_args()
    if a.ai == "off" and not a.judge:
        # LLM 을 쓰지 않는 채점은 실제 API 키를 읽지 않는다(conftest 와 같은 방식)
        os.environ.setdefault("AOURIBOT_DOTENV_DISABLED", "1")
    elif not a.estimate:
        from runtime.ai.dotenv import ensure_dotenv_loaded
        from runtime.prototype import review as P

        ensure_dotenv_loaded()
        # 키가 비어 있어도 멈추지 않는다: 저장된 응답만 쓰고, 저장본이 없는 케이스는 '미실행'으로 빼고 집계한다
        if a.ai.startswith("prototype") and a.ai != "prototype:replay" and not P.api_key_present():
            print(f"[알림] 시제품 제공자({P.load_config()['provider']}) 키가 비어 있습니다 — 저장된 응답만 사용합니다")
            a.ai = "prototype:replay"
        if a.judge == "live" and not os.environ.get("ANTHROPIC_API_KEY", "").strip():
            # 평가자는 가장 강한 모델(Claude)로만 돌린다 — 다른 제공자로 대신하지 않는다
            print("[알림] ANTHROPIC_API_KEY 가 비어 있습니다 — 평가자는 저장된 판정만 사용합니다(나머지는 미판정)")
            a.judge = "replay"

    cases = load_cases(include_external=not a.no_external)
    if a.only:
        cases = [c for c in cases if c.id == a.only]
        if cases and cases[0].split == "holdout":
            print("보류 세트 케이스는 단독으로 채점·출력하지 않습니다.")
            return 2
    if a.dev_sample:
        import hashlib
        from collections import defaultdict

        by_t = defaultdict(list)
        for c in sorted((c for c in cases if c.split == "dev"), key=lambda c: hashlib.sha256(c.id.encode()).hexdigest()):
            by_t[c.type].append(c)
        pick = []
        while len(pick) < a.dev_sample and any(by_t.values()):
            for t in sorted(by_t):
                if by_t[t] and len(pick) < a.dev_sample:
                    pick.append(by_t[t].pop(0))
        cases = pick
    if a.estimate:
        from runtime.evaluation.cases import read_source
        from runtime.prototype import review as P

        cfg = P.load_config()
        tot = 0.0
        for c in cases:
            t = read_source(c.source)
            e = P.estimate_cost(cfg, contract_text=t, review_focus=c.review_focus, n_images=len(P.docx_images(c.source)))
            tot += e["usd"]
            if c.split == "dev":
                print(f"  {c.id:28} 입력 ~{e['input_tokens']:>6} 출력 ~{e['output_tokens']:>6}  ${e['usd']:.2f}")
        print(f"\n{cfg['model']} effort={cfg.get('effort')} · {len(cases)}건 예상 합계 ${tot:.2f} "
              f"(1회 상한 ${cfg['cost_cap_usd_per_eval_run']}, 계약당 상한 ${cfg['cost_cap_usd_per_contract']})")
        return 0
    cap = None
    if a.ai.startswith("prototype") or a.ai == "counsel" or a.judge:
        from runtime.prototype import review as P

        cap = float(P.load_config()["cost_cap_usd_per_eval_run"])
    results = []
    skipped: list = []
    spent = 0.0
    import threading
    from concurrent.futures import ThreadPoolExecutor

    lock = threading.Lock()
    stop = threading.Event()

    guard = {"over": 0, "errors": 0, "reason": ""}

    def est_usd(c) -> float:
        if not (a.ai.startswith("prototype") or a.ai == "counsel") and not a.judge:
            return 0.0
        from runtime.evaluation.cases import read_source
        from runtime.prototype import review as P

        cfg = P.load_config()
        pr = cfg["price_per_mtok"].get("claude-opus-5-5")
        t = read_source(c.source)
        e = P.estimate_cost(cfg, contract_text=t, review_focus=c.review_focus, n_images=0)["usd"] if (a.ai.startswith("prototype") or a.ai == "counsel") else 0.0
        if a.ai == "counsel":
            e *= 2.5  # 1차 + 누락 보완 + 시니어 재검토(여러 번 호출)
        if a.judge:
            items = (c.expect or {}).get("legal_items") or []
            itxt = sum(len(json.dumps(i, ensure_ascii=False)) for i in items)
            e += ((1500 + len(t) / 1.3 + itxt / 1.3 + 6000) * pr["input"] + (4800 + 80 * len(items)) * pr["output"]) / 1e6
        return e

    def one(c):
        nonlocal spent
        if stop.is_set():
            return
        est = est_usd(c)
        r = score_case(c, ai=a.ai, judge=a.judge or None)
        with lock:
            # 멈춤 기준(2026-12-02 지시): 계약당 비용이 예상의 2배 초과, 또는 오류율이 높음
            if r.usd and est and r.usd > 2 * est:
                guard["over"] += 1
                guard["reason"] = f"계약당 비용이 예상의 2배 초과(${r.usd:.2f} > 2×${est:.2f})"
                stop.set()
            if r.error and not r.error.startswith("ReplayMiss"):
                guard["errors"] += 1
            done = len(results) + 1
            if done >= 5 and guard["errors"] / done > 0.2:
                guard["reason"] = f"오류율 높음({guard['errors']}/{done})"
                stop.set()
            if a.ai == "prototype:replay" and r.error.startswith("ReplayMiss"):
                skipped.append(c)   # 저장된 응답이 없다(키 등록 후 실행) — 0점으로 세지 않는다
                return
            results.append(r)
            spent += r.usd
            if cap is not None and spent >= cap and not stop.is_set():
                stop.set()
                print(f"  비용 상한 ${cap} 도달 — 이후 케이스는 채점하지 않음", file=sys.stderr)
            tag = "보류" if c.split == "holdout" else c.id
            print(f"  채점 {len(results):>3}/{len(cases)} {tag} ({r.seconds:.0f}s" + (f", ${r.usd:.2f}" if r.usd else "") + ")",
                  file=sys.stderr, flush=True)

    # LLM 을 쓰는 실행만 병렬(기존 엔진은 메모리 때문에 순차)
    workers = a.workers if (a.ai != "off" or a.judge) else 1
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(one, cases))
    if guard["reason"]:
        print(f"[멈춤] {guard['reason']} — 남은 케이스는 실행하지 않았습니다")
    if skipped:
        print(f"[알림] 저장된 응답이 없어 미실행 {len(skipped)}건(집계에서 제외)")
    if not results:
        print("채점한 케이스가 없습니다.")
        return 0
    agg = aggregate(results)
    if cap is not None:
        print(f"시제품 비용 ${agg['usd']:.2f} (상한 ${cap}) · 최장 호출 {agg['llm_seconds_max']:.0f}초")

    if agg["n_scored"] != agg["n"]:
        print(f"점수 미산출 {agg['n'] - agg['n_scored']}건(평가자 미실행이거나 기대값 없는 보류 케이스 — 아래 추가 지적 판정으로만 집계)")
    li = agg["legal_items"]
    if li["total"]:
        print(f"법무 항목(실질) {li['total']}개 중 반영 {li['caught']} · 부분 {li['partial']} · 누락 {li['total'] - li['caught'] - li['partial']}")
    print(f"\n전체 {agg['n']}건  점수 {_fmt(agg['overall'])}   (개발 {agg['dev']['n']}건 {_fmt(agg['dev']['score'])} / "
          f"보류 {agg['holdout']['n']}건 {_fmt(agg['holdout']['score'])})")
    _BL = {"test": "기존 시험 기반(추정 포함)", "legal_final": "법무 정답 기반", "legal_final_comment": "법무 정답(복원-코멘트형)",
           "judge_only": "평가자 전용(원본만)"}
    print("기대값 출처별: " + " | ".join(f"{_BL.get(b, b)} {v['n']}건 {_fmt(v['score'])}" for b, v in agg["by_basis"].items()))
    print("유형별: " + " | ".join(f"{t} {v['n']}건 {_fmt(v['score'])}" for t, v in agg["by_type"].items()))
    gv = agg["gate_violations"]
    # 실제 상태 지표(2026-12-02 지시): 기대값 점수는 기존 시험에서 옮겨 와 높게 나온다 — 전달 보류율을 함께 본다
    print(f"사업팀 전달 보류 {gv['cases_blocked']}/{agg['n']}건 ({100 * gv['cases_blocked'] / max(1, agg['n']):.0f}%)")
    print(f"자동 검사 위반 {gv['total']}건 "
          + (", ".join(f"{k} {v}" for k, v in gv["by_category"].items()) or ""))
    mf = agg["must_find"]
    print(f"핵심 쟁점 {mf['found']}/{mf['total']} 전달본 도달, 내부에만 있음 {mf['internal_only']}건 · 오류 {agg['errors']}건 · "
          f"총 {agg['seconds']:.0f}초")
    ex = agg["extra_issues"]
    print(f"기대값에 없는 지적: 타당한 추가 쟁점 {ex['valid']}건 · 근거 없는 지적 {ex['unfounded']}건"
          + (f" · 미판정 {ex['unjudged']}건(--judge 로 평가자 실행)" if ex["unjudged"] else ""))
    dev = [r for r in results if r.split == "dev"]
    if dev:
        print("\n[개발 세트]")
        print(f"{'id':28} {'유형':8} {'점수':>5}  쟁점  금지위반 요청  지위 게이트  추가(타당/근거없음/미판정)")
        for r in sorted(dev, key=lambda x: (x.type, x.id)):
            nf = len(r.found) + len(r.missed)
            nq = len(r.requests_ok) + len(r.requests_bad)
            print(f"{r.id:28} {r.type:8} {r.score:5.1f}  {len(r.found)}/{nf:<3} {len(r.must_not_hits):^7} "
                  f"{len(r.requests_ok)}/{nq:<3} {('-' if r.role_ok is None else 'O' if r.role_ok else 'X'):^4} {r.gate_total:^5} {r.extra_valid}/{r.extra_unfounded}/{r.extra_unjudged}"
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
        ob = (base.get("gate_violations") or {}).get("cases_blocked")
        if ob is not None:
            print(f"  사업팀 전달 보류: {ob}/{base.get('n')} → {gv['cases_blocked']}/{agg['n']}")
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
