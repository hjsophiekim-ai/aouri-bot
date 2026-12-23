"""엔진(LLM) 수정 문구의 결정적 보정 — 실행마다 달라지면 안 되는 두 가지(2026-12-21 재검토 실측).

1. 알려진 날짜를 빈칸으로 두지 않는다: 사업부 요청·답변·계약서에 "2027.01.15 BI 확정" 이 있는데 수정 문구가
   "BI 확정 2027년 1월 [ ]" 로 비워 두었다. 같은 달·같은 이름표(BI 확정·설계 마감·공사 착수)의 날짜가 하나뿐이면 채운다.
2. 법령 준수 목록에서 법령을 빼지 않는다: "건축법, …, 산업안전보건법, 중대재해처벌법 등 관련 법령" 을 넓히면서
   중대재해처벌법이 빠졌다(상대방의 준수 의무가 줄어 우리에게 불리). 원문 목록의 법령이 빠졌으면 제자리에 되살린다.
"""
from __future__ import annotations

import re
from typing import Any

_STOP = {"목표", "예정", "까지", "이내", "기준", "완료", "및", "또는", "부터", "에서", "으로", "하고", "한다", "이다"}
_RX_DATE = re.compile(r"(?:(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})\s*일?"
                      r"|(?<![\d.])(\d{2})\.(\d{2})(?![\d.])"
                      r"|(\d{1,2})\s*월\s*(\d{1,2})\s*일)")
_RX_BLANK = re.compile(r"(?:(20\d{2})\s*년\s*)?(\d{1,2})\s*월\s*\[\s*\](?:\s*(일))?")
_RX_TOKEN = re.compile(r"[A-Za-z]{2,}|[가-힣]{2,}")


def _tokens(s: str) -> set[str]:
    out = set()
    for t in _RX_TOKEN.findall(s or ""):
        t = re.sub(r"(?:일은|일을|일로|일|은|는|을|를|이|가|의|로)$", "", t) if re.match(r"[가-힣]", t) else t.upper()
        if len(t) >= 2 and t not in _STOP:
            out.add(t)
    return out


def known_dates(evidence: str) -> list[tuple[str | None, int, int, set[str]]]:
    """(연도, 월, 일, 이름표 낱말) — 이름표는 날짜 바로 뒤(쉼표·줄바꿈·다음 날짜 전까지), 없으면 바로 앞."""
    text = str(evidence or "")
    found = []
    for m in _RX_DATE.finditer(text):
        g = m.groups()
        y, mo, d = (g[0], g[1], g[2]) if g[1] else (None, g[3], g[4]) if g[3] else (None, g[5], g[6])
        mo_i, d_i = int(mo), int(d)
        if not (1 <= mo_i <= 12 and 1 <= d_i <= 31):
            continue
        after = re.split(r"[,;.\n(（]|\d", text[m.end(): m.end() + 16])[0]
        before = re.split(r"[,;\n)）]", text[max(0, m.start() - 16): m.start()])[-1]
        labels = _tokens(after) or _tokens(before)
        if labels:
            found.append((y, mo_i, d_i, labels))
    return found


def fill_known_dates(text: str, evidence: str) -> str:
    dates = known_dates(evidence)
    if not dates or "[" not in (text or ""):
        return text

    def repl(m: re.Match) -> str:
        y, mo = m.group(1), int(m.group(2))
        lead = re.split(r"[,;\n]|\[\s*\]", text[max(0, m.start() - 24): m.start()])[-1]
        ctx = _tokens(lead)
        days = {d for (yy, mm, d, labels) in dates
                if mm == mo and (not y or not yy or yy == y) and any(c.startswith(l) or l.startswith(c) for l in labels for c in ctx)}
        if len(days) != 1:
            return m.group(0)
        return m.group(0)[: m.group(0).index("[")] + f"{days.pop()}일"

    return _RX_BLANK.sub(repl, text)


_RX_LAW = re.compile(r"(?<![가-힣])([가-힣·]{2,}(?:법률|법))(?![가-힣])")


def _laws(s: str) -> list[str]:
    return [x for x in _RX_LAW.findall(s or "") if len(x) >= 4]


def restore_laws(target: str, replacement: str) -> str:
    """원문 법령 목록(쉼표로 이은 법령 셋 이상)의 법령이 수정 문구에서 빠졌으면, 원문 순서대로 앞 법령 뒤에 되살린다."""
    orig = _laws(target)
    if len(orig) < 3 or not re.search(r"법\s*,\s*[가-힣·]+법", target or ""):
        return replacement
    kept = [x for x in orig if x in replacement]
    if len(kept) < 2:
        return replacement   # 목록을 통째로 다시 쓴 경우는 손대지 않는다
    out = replacement
    for i, law in enumerate(orig):
        if law in out:
            continue
        prev = next((orig[j] for j in range(i - 1, -1, -1) if orig[j] in out), None)
        if prev:
            k = out.index(prev) + len(prev)
            out = out[:k] + ", " + law + out[k:]
        else:
            nxt = next((x for x in orig[i + 1:] if x in out), None)
            if nxt:
                k = out.index(nxt)
                out = out[:k] + law + ", " + out[k:]
    return out


def apply_fixed_points(out: dict[str, Any], evidence: str) -> dict[str, Any]:
    issues = []
    for it in out.get("issues") or []:
        rw = dict(it.get("rewrite") or {}) if isinstance(it, dict) else {}
        rep = str(rw.get("replacement_text") or "")
        if rep:
            new = restore_laws(str(rw.get("target_text") or ""), fill_known_dates(rep, evidence))
            if new != rep:
                it = {**it, "rewrite": {**rw, "replacement_text": new}}
        issues.append(it)
    return {**out, "issues": issues}


__all__ = ["apply_fixed_points", "fill_known_dates", "known_dates", "restore_laws"]
