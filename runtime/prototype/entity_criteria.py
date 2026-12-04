"""법인별 법률검토 기준(법무팀 기준문서 v1) — 의뢰 법인에 해당하는 절만 골라 검토 요청에 붙인다(2026-12-04).

기준문서 전체를 매번 넣지 않는다: 공통 원칙(2절) + 그 법인 절(4~11절) + 해외 법인이면 해외 공통 비교(12절).
법인을 알 수 없으면 공통 원칙만 붙인다. 원문: entity_criteria_v1.md (docs/아우리봇 법인별 법률검토 기준문서_v1.docx 에서 옮김).
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
SOURCE = HERE / "entity_criteria_v1.md"

# 절 번호 → 법인. 앞쪽 규칙이 먼저 맞는다(해외 법인명이 국내 법인명을 품고 있으므로 해외를 먼저 본다).
_ENTITY_RULES: list[tuple[re.Pattern, int]] = [
    (re.compile(r"홀딩스|holdings", re.I), 0),          # 기준문서에 지주회사 절이 없다 — 공통 원칙만
    (re.compile(r"sidiz\s*america|시디즈\s*아메리카", re.I), 9),
    (re.compile(r"fursys\s*america|퍼시스\s*아메리카", re.I), 10),
    (re.compile(r"iloom\s*taiwan|일룸\s*(?:대만|타이완)", re.I), 11),
    (re.compile(r"fursys\s*vietnam|퍼시스\s*(?:베트남|vn)|베트남\s*법인", re.I), 8),
    (re.compile(r"바로스|baros", re.I), 7),
    (re.compile(r"일룸|iloom|슬로우|slou|데스커|desker", re.I), 6),
    (re.compile(r"시디즈|sidiz", re.I), 5),
    (re.compile(r"퍼시스|fursys", re.I), 4),
]
_OVERSEAS = {8, 9, 10, 11}
# 최상위 절 머리만(절 안의 "1. 법령 우선 원칙" 같은 번호 목록은 아니다)
_RX_TOP = re.compile(r"(?m)^(\d{1,2})\.\s+(?:문서 목적|공통 적용 원칙|법인별 기준문서 작성 방식|.+기준문서 초안|해외 자회사 공통 비교 정리)\s*$")


@lru_cache(maxsize=1)
def _sections() -> dict[int, str]:
    if not SOURCE.exists():
        return {}
    text = SOURCE.read_text(encoding="utf-8")
    text = re.sub(r"(?s)<!--.*?-->\s*", "", text)
    heads = [(int(m.group(1)), m.start()) for m in _RX_TOP.finditer(text)]
    out: dict[int, str] = {}
    for i, (n, pos) in enumerate(heads):
        end = heads[i + 1][1] if i + 1 < len(heads) else len(text)
        out[n] = text[pos:end].strip()
    return out


def section_for(entity: str | None) -> int | None:
    e = str(entity or "")
    for rx, n in _ENTITY_RULES:
        if rx.search(e):
            return n or None
    return None


def criteria_text(entity: str | None) -> str:
    """검토 요청에 붙일 기준 본문. 기준문서가 없으면 빈 문자열."""
    secs = _sections()
    if not secs:
        return ""
    parts = [secs.get(2, "")]
    n = section_for(entity)
    if n and secs.get(n):
        parts.append(secs[n])
        if n in _OVERSEAS and secs.get(12):
            parts.append(secs[12])
    return "\n\n".join(p for p in parts if p).strip()


def criteria_hash(entity: str | None) -> str:
    return hashlib.sha256(criteria_text(entity).encode("utf-8")).hexdigest()[:16]
