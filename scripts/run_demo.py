"""아우리봇 데모 서버를 Claude 데스크톱 앱과 분리해 띄운다.

앱 안에서 띄운 서버는 앱의 작업 그룹(Windows Job)에 묶여, 앱이 자동 업데이트로 다시 시작되면 함께 꺼진다
(2026-12-21 실측: 검토를 마친 직후 앱이 유휴 상태로 보고 업데이트하며 데모 서버를 종료 — 다운로드 전에 화면이 끊김).
앱 밖의 일반 PowerShell·명령 프롬프트 창에서 이 스크립트를 실행하면 서버가 앱과 무관한 분리 프로세스로 떠서, 앱이 다시
시작돼도 서버는 계속 돈다(앱 안에서 실행하면 앱 작업 그룹에 묶여 분리되지 않는다).

    python scripts/run_demo.py            # 8799 포트로 시작(이미 떠 있으면 그대로 둔다)
    python scripts/run_demo.py --port 8800
    python scripts/run_demo.py --stop     # 이 스크립트가 띄운 서버만 끈다
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "runtime" / "data"

# Windows CreateProcess 플래그
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
CREATE_NO_WINDOW = 0x08000000


def _pid_file(port: int) -> Path:
    return DATA / f"demo_server_{port}.pid"


def _alive(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def start(port: int) -> int:
    if _alive(port):
        print(f"이미 실행 중: http://127.0.0.1:{port}/demo")
        return 0
    DATA.mkdir(parents=True, exist_ok=True)
    log = open(DATA / f"demo_server_{port}.log", "ab")
    code = ("from runtime.ai.dotenv import ensure_dotenv_loaded; ensure_dotenv_loaded(); "
            f"from runtime.api.server import run_server; run_server(host='127.0.0.1', port={port})")
    kw: dict = {"cwd": str(ROOT), "stdout": log, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL}
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    if os.name == "nt":
        base = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        try:
            p = subprocess.Popen([sys.executable, "-c", code], creationflags=base | CREATE_BREAKAWAY_FROM_JOB, env=env, **kw)
        except OSError:
            # 작업 그룹이 분리를 허용하지 않으면 분리 없이 띄운다(앱이 다시 시작되면 함께 꺼질 수 있음)
            print("주의: 앱 작업 그룹에서 분리하지 못했습니다 — 앱이 다시 시작되면 서버도 꺼질 수 있습니다.")
            p = subprocess.Popen([sys.executable, "-c", code], creationflags=base, env=env, **kw)
    else:
        p = subprocess.Popen([sys.executable, "-c", code], start_new_session=True, env=env, **kw)
    _pid_file(port).write_text(str(p.pid), encoding="utf-8")
    for _ in range(40):
        if _alive(port):
            print(f"시작됨(pid {p.pid}): http://127.0.0.1:{port}/demo")
            return 0
        if p.poll() is not None:
            break
        time.sleep(0.5)
    print(f"서버가 시작되지 않았습니다 — 로그: {DATA / f'demo_server_{port}.log'}")
    return 1


def stop(port: int) -> int:
    f = _pid_file(port)
    if not f.exists():
        print("이 스크립트가 띄운 서버 기록이 없습니다.")
        return 1
    pid = int(f.read_text(encoding="utf-8").strip() or 0)
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass
    f.unlink(missing_ok=True)
    print(f"종료: pid {pid}")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--stop", action="store_true")
    a = ap.parse_args()
    return stop(a.port) if a.stop else start(a.port)


if __name__ == "__main__":
    sys.exit(main())
