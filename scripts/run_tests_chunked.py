"""회귀 시험을 파일 묶음별로 나눠 순차 실행하고, 실패 목록을 기준선과 비교한다(2026-12-02).

한 번에 `pytest runtime/tests` 를 돌리면 메모리가 부족해 중간에 끊긴다. 묶음마다 새 프로세스로 돌려 메모리를 돌려받는다.

    python scripts/run_tests_chunked.py                  # 전체, 묶음당 20파일
    python scripts/run_tests_chunked.py --chunk 10
    python scripts/run_tests_chunked.py --update-baseline   # 현재 실패 목록을 기준선으로 저장(승인 후에만)

기준선: scripts/test_baseline_failures.txt (한 줄에 시험 id 하나). 종료 코드 0 = 기준선과 같음, 1 = 새 실패, 2 = 실행 오류.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "runtime" / "tests"
BASELINE = ROOT / "scripts" / "test_baseline_failures.txt"
_RX_FAIL = re.compile(r"^(?:FAILED|ERROR|SUBFAIL\w*)\s+(\S+?)(?:\s+-\s.*)?$")
_RX_SUM = re.compile(r"(\d+)\s+(failed|passed|error|errors)\b")


def _files() -> list[Path]:
    return sorted(p for p in TESTS.rglob("test_*.py") if "__pycache__" not in p.parts)


def _run_chunk(files: list[Path]) -> tuple[set[str], dict[str, int], str]:
    cmd = [sys.executable, "-m", "pytest", "-q", "-rfE", "-p", "no:cacheprovider", *[str(f) for f in files]]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = proc.stdout + proc.stderr
    fails: set[str] = set()
    for line in out.splitlines():
        m = _RX_FAIL.match(line.strip())
        if m:
            fails.add(m.group(1).replace("\\", "/").split("runtime/tests/")[-1])
    counts: dict[str, int] = {}
    tail = [ln for ln in out.splitlines() if re.search(r"\b(passed|failed)\b.* in [\d.]+s", ln)]
    for ln in tail[-1:]:
        for n, k in _RX_SUM.findall(ln):
            counts[k.rstrip("s") if k != "passed" else k] = counts.get(k, 0) + int(n)
    if proc.returncode not in (0, 1):   # 수집 오류·중단
        counts["crash"] = 1
    return fails, counts, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", type=int, default=20)
    ap.add_argument("--update-baseline", action="store_true")
    a = ap.parse_args()

    files = _files()
    chunks = [files[i:i + a.chunk] for i in range(0, len(files), a.chunk)]
    all_fail: set[str] = set()
    total: dict[str, int] = {}
    crashed: list[str] = []
    t0 = time.perf_counter()
    for n, ch in enumerate(chunks, 1):
        t1 = time.perf_counter()
        fails, counts, out = _run_chunk(ch)
        all_fail |= fails
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        if counts.get("crash"):
            crashed.append(f"{ch[0].name}..{ch[-1].name}")
            print(out[-2000:], file=sys.stderr)
        print(f"[{n}/{len(chunks)}] {ch[0].name} .. {ch[-1].name}: "
              f"{counts.get('passed', 0)} passed, {counts.get('failed', 0)} failed ({time.perf_counter() - t1:.0f}s)", flush=True)

    print(f"\n합계: {total.get('passed', 0)} passed, {total.get('failed', 0)} failed, 실패 시험 {len(all_fail)}종 "
          f"({time.perf_counter() - t0:.0f}s)")
    if a.update_baseline:
        BASELINE.write_text("\n".join(sorted(all_fail)) + "\n", encoding="utf-8")
        print(f"기준선 저장: {BASELINE.relative_to(ROOT)}")
        return 0
    base = {ln.strip() for ln in BASELINE.read_text(encoding="utf-8").splitlines() if ln.strip()} if BASELINE.exists() else set()
    new, fixed = sorted(all_fail - base), sorted(base - all_fail)
    print(f"기준선 {len(base)}종 대비 — 새 실패 {len(new)}종, 고쳐진 것 {len(fixed)}종")
    for x in new:
        print("  NEW  ", x)
    for x in fixed:
        print("  FIXED", x)
    if crashed:
        print("수집 오류·중단 묶음: " + ", ".join(crashed))
        return 2
    return 1 if new else 0


if __name__ == "__main__":
    raise SystemExit(main())
