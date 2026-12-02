"""평가 케이스 읽기와 dev/holdout 배정."""
from __future__ import annotations

import hashlib
import json
import math
import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
EVAL_DIR = REPO / "eval"
DEFAULT_EXTERNAL = Path(os.environ.get("AOURIBOT_PRIVATE_FIXTURES") or (Path.home() / "aouribot-private-fixtures")) / "eval"
HOLDOUT_RATIO = 0.3


@dataclass
class Case:
    id: str
    type: str
    source: Path
    split: str
    origin: str                      # "repo" | "external"
    entity: str = ""
    contract_type: str = ""
    basis: str = "test"            # "test" = 기존 시험에서 옮김(추정 포함) / "legal_final" = 법무 최종본에서 뽑음
    review_focus: str = ""
    answers: dict[str, Any] = field(default_factory=dict)
    expect: dict[str, Any] = field(default_factory=dict)


def external_dir() -> Path | None:
    p = Path(os.environ.get("AOURIBOT_EVAL_DIR") or DEFAULT_EXTERNAL)
    return p if p.is_dir() else None


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def assign_split(types: dict[str, str], fixed: dict[str, str], pinned_dev: set[str] = frozenset()) -> dict[str, str]:
    """이미 정해진 배정은 바꾸지 않고, 새 케이스만 유형별 30% 규칙으로 배정한다."""
    out = dict(fixed)
    by_type: dict[str, list[str]] = defaultdict(list)
    for cid, t in types.items():
        by_type[t].append(cid)
    for t, ids in by_type.items():
        want = math.floor(HOLDOUT_RATIO * len(ids) + 0.5)
        have = sum(1 for i in ids if out.get(i) == "holdout")
        new = sorted([i for i in ids if i not in out and i not in pinned_dev], key=_h)
        for i in new:
            if have < want:
                out[i] = "holdout"
                have += 1
            else:
                out[i] = "dev"
        for i in ids:
            out.setdefault(i, "dev")
    return out


def _load_json(p: Path) -> dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def _case(d: dict[str, Any], *, base: Path, split: str, origin: str) -> Case:
    src = Path(d["source"])
    if not src.is_absolute():
        src = (base / src) if (base / src).exists() else (REPO / src)
    return Case(id=d["id"], type=d.get("type") or "기타", source=src, split=split, origin=origin,
                entity=d.get("entity") or "", contract_type=d.get("contract_type") or "", basis=d.get("basis") or "test", review_focus=d.get("review_focus") or "",
                answers=d.get("answers") or {}, expect=d.get("expect") or {})


def load_cases(*, include_external: bool = True) -> list[Case]:
    cases: list[Case] = []
    split_doc = _load_json(EVAL_DIR / "split.json")
    split = split_doc.get("split") or {}
    for sub in ("dev", "holdout"):
        for p in sorted((EVAL_DIR / "cases" / sub).glob("*.json")):
            d = _load_json(p)
            sp = split.get(d["id"], sub)
            if sp != sub:
                raise ValueError(f"{p.name}: split.json 은 {sp}, 폴더는 {sub}")
            cases.append(_case(d, base=EVAL_DIR, split=sp, origin="repo"))
    ext = external_dir() if include_external else None
    if ext is not None:
        ds = [_load_json(p) for p in sorted(ext.glob("*.json")) if p.name != "split.json"]
        ds = [d for d in ds if isinstance(d, dict) and d.get("id") and d.get("source")]
        sp_path = ext / "split.json"
        fixed = (_load_json(sp_path).get("split") or {}) if sp_path.exists() else {}
        # pin: "dev"(개발 중 이미 본 케이스) / "holdout"(평가자 채점 전용 보류 케이스). 기대값 출처별로 따로 30% 를 뗀다
        for d in ds:
            if d.get("pin") == "holdout":
                fixed.setdefault(d["id"], "holdout")
        pinned = {d["id"] for d in ds if d.get("pin") == "dev"}
        types = {d["id"]: f"{d.get('basis') or 'test'}|{d.get('type') or '기타'}" for d in ds if d.get("pin") != "holdout"}
        new_split = {**{k: v for k, v in fixed.items() if k not in types}, **assign_split(types, fixed, pinned)}
        if new_split != fixed:
            sp_path.write_text(json.dumps({"rule": "per type round_half_up(0.3*n) by sha256(id)", "split": new_split},
                                          ensure_ascii=False, indent=2), encoding="utf-8")
        for d in ds:
            cases.append(_case(d, base=ext, split=new_split[d["id"]], origin="external"))
    ids = [c.id for c in cases]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"케이스 id 중복: {sorted(dup)}")
    return cases


def read_source(path: Path) -> str:
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8")
    from runtime.review.text_extract import extract_text_from_file

    res = extract_text_from_file(path)
    return str(getattr(res, "text", "") or (res.get("text") if isinstance(res, dict) else "") or "")
