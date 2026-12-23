"""주소 → 제1심 지방법원(본원) — "갑의 관할 법원" 을 특정 법원으로 바꿀 때 근거.

2026-12-21 실측: 엔진은 "갑의 관할 법원" 을 근거 없이 서울중앙지방법원으로 바꿨다. 법무팀은 우리 본점(서울 송파구) 소재지
관할인 서울동부지방법원으로 특정했다. 특정 법원은 우리 주소가 계약서나 사업부 답변에 있을 때만 쓰고, 없으면 원문을 둔다.
(각급 법원의 설치와 관할구역에 관한 법률 별표 — 서울과 광역시 본원만. 지원 관할은 다루지 않는다)
"""
from __future__ import annotations

import re

_SEOUL = {
    "서울동부지방법원": ("강동구", "광진구", "성동구", "송파구"),
    "서울남부지방법원": ("영등포구", "강서구", "양천구", "구로구", "금천구"),
    "서울북부지방법원": ("동대문구", "중랑구", "성북구", "도봉구", "강북구", "노원구"),
    "서울서부지방법원": ("서대문구", "마포구", "은평구", "용산구"),
    "서울중앙지방법원": ("종로구", "중구", "강남구", "서초구", "관악구", "동작구"),
}
_METRO = {
    "부산": "부산지방법원", "대구": "대구지방법원", "인천": "인천지방법원", "광주": "광주지방법원",
    "대전": "대전지방법원", "울산": "울산지방법원",
}

_RX_ADDR = re.compile(r"(서울(?:특별시)?|부산(?:광역시)?|대구(?:광역시)?|인천(?:광역시)?|광주(?:광역시)?|대전(?:광역시)?|울산(?:광역시)?)"
                      r"\s*([가-힣]{1,4}구)?")


def court_for_address(addr: str) -> str:
    """주소 문자열의 제1심 지방법원 본원(모르면 빈 문자열)."""
    m = _RX_ADDR.search(str(addr or ""))
    if not m:
        return ""
    city, gu = m.group(1)[:2], m.group(2) or ""
    if city == "서울":
        return next((court for court, gus in _SEOUL.items() if gu in gus), "") if gu else ""
    return _METRO.get(city, "")


def our_courts(evidence: str, ours: list[str], theirs: list[str] | None = None) -> set[str]:
    """계약서·사업부 답변에서 우리 주소의 관할 법원. 서명란처럼 당사자 표시("건축주(“갑”)" → 상호 → 주소) 뒤의 주소는 가장 가까운
    앞쪽 당사자 표시로 주인을 정한다 — 상대방 주소(서명란 "설계사(“을”)" 아래)를 우리 것으로 보지 않는다. 당사자 표시가 없으면
    '본점·본사·우리·당사' 가 가까이 있을 때만 우리 주소로 본다."""
    text = str(evidence or "")
    out: set[str] = set()

    def lab_rx(n: str) -> str:
        return rf"[“\"'‘]\s*{re.escape(n)}\s*[”\"'’]" if len(n) == 1 else re.escape(n)

    labels = [(n, True) for n in ours if n] + [(n, False) for n in (theirs or []) if n]
    for m in _RX_ADDR.finditer(text):
        before = text[max(0, m.start() - 200): m.start()]
        best, mine = -1, None
        for n, is_ours in labels:
            for lm in re.finditer(lab_rx(n), before):
                if lm.start() > best:
                    best, mine = lm.start(), is_ours
        if mine is None:
            mine = bool(re.search(r"본\s*점|본\s*사|우리|당사", text[max(0, m.start() - 60): m.start()]))
        if mine:
            c = court_for_address(m.group(0))
            if c:
                out.add(c)
    return out


__all__ = ["court_for_address", "our_courts"]
