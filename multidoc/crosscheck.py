"""함께 올린 편입 문서(견적서·제안서 등)와 기본 계약서를 맞대어 본다 — 결정적 비교.

계약서가 "용역비 내역은 견적서로 갈음한다" 처럼 다른 문서를 끌어들이면, 그 문서의 지급조건·제외 범위도 계약 내용이 된다.
2026-12-21 실측(설계 용역계약 + 과업내용서 + 견적서): 견적서에는 '인허가·현장 감리 별도' 와 40/40/20 지급조건이 있는데
계약서는 인허가 업무·디자인 감리를 과업에 넣고 40/50/10 으로 정했다. 엔진은 이 충돌을 짚지 않았고, 견적서 금액이 계약금액과
같은지는 직접 계산하면 되는 것을 사업부에 물었다.

여기서 찾은 차이는 검토 요청(사업부 요청 칸)에 덧붙인다 — 엔진은 요청에 반드시 답하므로 쟁점으로 다뤄진다.
"""
from __future__ import annotations

import re

from multidoc.bundle import MAIN_ROLE, DocPart

#: 편입 문서 역할
_INCORPORATED = ("견적서", "제안서")
_PAY_LINE = re.compile(r"지불|지급|선급|선금|중도금|잔금|계약\s*시|승인\s*시|납품\s*시|payment", re.I)
_PCT = re.compile(r"(\d{1,2})\s*%")
_AMOUNT = re.compile(r"(?:₩|￦|KRW)\s*([\d,]{7,})|([\d,]{7,})\s*원")
_TOTAL_LINE = re.compile(r"grand\s*total|총\s*(?:금액|합계)|합\s*계|계약\s*금액|total", re.I)


def _split_pcts(text: str) -> list[int]:
    """지급 비율 — 지급·지불 문맥의 줄에 나온 % 를 순서대로(같은 줄 중복 제외, 합계 100 이 되는 첫 묶음)."""
    seq: list[int] = []
    for line in (text or "").splitlines():
        if not _PAY_LINE.search(line):
            continue
        for m in _PCT.finditer(line):
            v = int(m.group(1))
            if 0 < v < 100:
                seq.append(v)
    # 표·본문에 같은 비율이 되풀이되므로, 앞에서부터 더해 100 이 되는 첫 묶음을 지급조건으로 본다
    for i in range(len(seq)):
        tot, grp = 0, []
        for v in seq[i:]:
            tot += v
            grp.append(v)
            if tot == 100:
                return grp
            if tot > 100:
                break
    return []


def _amounts(text: str) -> list[int]:
    out = []
    lines = (text or "").splitlines()
    for i, line in enumerate(lines):
        if not _TOTAL_LINE.search(line):
            continue
        # 표에서 뽑은 글은 금액이 다음 줄로 떨어지기도 한다("GRAND TOTAL" ↵ "₩70,000,000")
        for m in _AMOUNT.finditer(" ".join(lines[i:i + 3])):
            try:
                out.append(int((m.group(1) or m.group(2)).replace(",", "")))
            except ValueError:
                pass
    return out


def _excluded_terms(text: str) -> list[str]:
    """견적서가 '별도' 로 뺀 항목 — "시공·전문설계·인허가·현장 감리 별도" → [시공, 전문설계, 인허가, 현장 감리]."""
    terms: list[str] = []
    for line in (text or "").splitlines():
        for m in re.finditer(r"([^\n•*]{2,80}?)\s*(?:은|는)?\s*별도", line):
            chunk = re.sub(r"^[\s•*\-·]+", "", m.group(1))
            for t in re.split(r"[·,/ㆍ]|\s및\s", chunk):
                t = t.strip(" ()[]")
                if 2 <= len(t) <= 12 and re.search(r"[가-힣]", t):
                    terms.append(t)
    return list(dict.fromkeys(terms))


def _included_in_main(term: str, main: str) -> str:
    """기본 계약서가 그 항목을 과업에 넣었는가 — 넣었으면 그 줄(별도·제외·발주처 부담 줄은 빼고)."""
    key = re.sub(r"\s+", "", term)
    if len(key) < 3:
        return ""   # "시공"·"인쇄" 같은 두 글자 낱말은 다른 문맥("시공 중에", "인쇄·제작 비용은 포함하지 않으며")에도 흔하다
    lines = (main or "").splitlines()
    for i, line in enumerate(lines):
        flat = re.sub(r"\s+", "", line)
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        # 낱말 일부("시공" ⊂ "시공사")가 아니라 그 항목이어야 하고, 상대방 업무로 넣는 문맥(진행·포함·수행·작성·제출)이어야 한다
        if not re.search(re.escape(key) + r"(?![사자])", flat) or not re.search(r"진행|포함|수행|작성|제출|협업|담당", line):
            continue
        if not re.search(r"별도|제외|포함하지\s*않|갑\s*”?\s*부담|발주처\s*부담|전문업체(?:의|가)\s*(?:업무|수행)", line + " " + nxt[:30]):
            return re.sub(r"\s+", " ", line).strip()[:80]
    return ""


def cross_check(parts: list[DocPart]) -> list[str]:
    """기본 계약서와 편입 문서의 차이(사업부 요청 문장으로)."""
    main = next((p for p in parts if p.role == MAIN_ROLE), None)
    if main is None:
        return []
    notes: list[str] = []
    for p in parts:
        if p is main or p.role not in _INCORPORATED:
            continue
        name = p.label
        a, b = _split_pcts(main.text), _split_pcts(p.text)
        if a and b and a != b:
            notes.append(f"{name}의 지급조건({'/'.join(map(str, b))})이 계약서({'/'.join(map(str, a))})와 다릅니다. 계약서가 "
                         f"{name}를 끌어들이므로 어느 쪽이 적용되는지 다툼이 됩니다 — 계약서가 우선한다고 정하거나 {name}의 해당 "
                         f"부분을 적용하지 않는다고 적어야 하는지 답해 주세요.")
        clash = []
        for t in _excluded_terms(p.text):
            line = _included_in_main(t, main.text)
            if line:
                clash.append(f"'{t}'(계약서: {line})")
        if clash:
            notes.append(f"{name}가 '별도'로 뺀 항목을 계약서는 과업에 넣었습니다: {'; '.join(clash[:4])}. {name}가 계약 내용으로 "
                         f"편입되면 이 항목이 계약금액 밖이라고 상대방이 주장할 수 있습니다 — 정리 방법을 답해 주세요.")
        # 금액은 직접 대조한다 — 같으면 사업부에 묻지 않게 알려 주고, 계약서의 어떤 금액과도 다르면 확정 항목으로
        am = [int(x.replace(",", "")) for x in re.findall(r"(?:₩|￦)\s*([\d,]{7,})", main.text)]
        bm = _amounts(p.text)
        if am and bm:
            # 할인 전 합계(TOTAL)와 최종 합계(GRAND TOTAL)가 함께 있다 — 계약서 금액과 같은 합계가 하나라도 있으면 그것이 최종
            hit = [x for x in bm if x in am]
            tot = max(hit) if hit else bm[-1]
            if hit:
                notes.append(f"{name} 최종 금액({tot:,}원)은 계약금액과 같습니다(직접 대조함 — 사업부에 다시 묻지 마세요).")
            elif max(am) != tot:
                notes.append(f"{name} 최종 금액({tot:,}원)이 계약서 금액({max(am):,}원)과 다릅니다 — 어느 금액이 맞는지 확정해야 합니다.")
    return notes


__all__ = ["cross_check"]
