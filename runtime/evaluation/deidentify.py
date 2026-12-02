"""평가용 계약 원문 비식별화(2026-12-02) — 외부 API 로 보내기 전에 개인정보·상대방 식별 정보를 가린다.

가리는 것: 주민등록번호·법인등록번호, 휴대폰·전화번호, 사업자등록번호, 계좌번호(계좌·은행 문맥), 이메일, 도로명·지번 주소,
대표자·성명 표기 뒤의 이름, 호출자가 넘긴 상대방 이름(회사명·개인 이름)과 그 변형.
우리 회사(검토 의뢰 법인) 이름은 검토에 필요하므로 가리지 않는다. 특정 회사명은 코드에 두지 않고 인자로만 받는다.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

_RRN = re.compile(r"(?<!\d)\d{6}\s?-\s?\d{7}(?!\d)")
_BIZ = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{5}(?!\d)")
_MOBILE = re.compile(r"(?<!\d)01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)")
_PHONE = re.compile(r"(?<![\d-])0\d{1,2}\)?[-.\s]\d{3,4}[-.\s]\d{4}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_ACCOUNT_CTX = re.compile(r"(계좌|은행|예금주|입금|account|bank)", re.I)
_ACCOUNT = re.compile(r"(?<![\d-])\d{2,6}(?:-\d{2,8}){1,3}(?![\d-])")
_SIDO = (r"(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청북|충청남|충북|충남|전라북|전라남|전북|전남|"
         r"경상북|경상남|경북|경남|제주)[가-힣]*")
_ADDR = re.compile(_SIDO + r"\s+[가-힣0-9]+(?:시|군|구)(?:\s+[가-힣0-9]+(?:구|시|군|읍|면|동|가|리))*"
                   r"(?:\s+[가-힣0-9.]+(?:로|길|번길|대로)\s*\d+(?:-\d+)?|\s+[가-힣0-9]+(?:동|리|가)\s*\d+(?:-\d+)?(?:번지)?)?"
                   r"(?:\s*,?\s*[가-힣A-Za-z0-9\- ]{0,30}?(?:층|호|동)\b)?")
# 시·도 없이 '○○구 ○○로 12' 이거나, 시·도 바로 뒤 도로명인 주소
_ADDR_ROAD = re.compile(r"(?:" + _SIDO + r"\s+)?(?:[가-힣]+(?:시|군|구)\s+)*[가-힣0-9.]+(?:로|길|번길|대로)\s*\d+(?:-\d+)?"
                        r"(?:\s*,?\s*[가-힣A-Za-z0-9\- ]{0,30}?(?:층|호|동)\b)?")
_ADDR_ROAD_CTX = re.compile(_SIDO + r"|[가-힣]+(?:시|군|구)\s")
_ADDR_LOT = re.compile(r"(?:[가-힣]+(?:시|군|구)\s+(?:[가-힣]+(?:읍|면)\s+)?)?[가-힣0-9]+(?:동|리|가)\s*\d+-\d+(?:번지)?|[가-힣]+(?:시|군|구)\s+(?:[가-힣]+(?:읍|면)\s+)?[가-힣0-9]+(?:동|리|가)\s*\d+(?:번지)?")
_ADDR_EN = re.compile(r"\b\d{1,6}[A-Za-z]?\s+(?:[A-Z0-9][A-Za-z0-9.'-]*\s+){1,4}(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|"
                      r"Drive|Dr\.?|Lane|Ln\.?|Way|Parkway|Pkwy\.?|Place|Pl\.?|Court|Ct\.?)\b(?:,?\s*(?:Suite|Ste\.?|Floor|Fl\.?|Unit|#)\s*[\w-]+)?")
_NAME_LABEL =re.compile(r"((?:대표\s*이사|대표자|대\s*표|성\s*명|이\s*름|담당자)\s*[:：]\s*)([가-힣]{2,4}|[A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})")
_NAME_SIGN = re.compile(r"((?:대표\s*이사|대표자)\s+)([가-힣]{2,4})(\s*(?:\(인\)|\(서명\)|\(날인\)|\(印\)|\(직인\)|\n|$))")

_CORP_AFFIX = re.compile(r"\(주\)|㈜|주식회사|유한회사|\(유\)|Co\.,?\s*Ltd\.?|Inc\.?|Corp\.?|LLC|Ltd\.?", re.I)


def name_variants(name: str) -> list[str]:
    """상대방 이름 변형: 원형·법인 표기 뺀 핵심·공백 뺀 형태. 두 글자 미만 핵심은 쓰지 않는다(일반 낱말 과잉 마스킹 방지)."""
    out: set[str] = set()
    n = (name or "").strip()
    if not n:
        return []
    out.add(n)
    core = _CORP_AFFIX.sub(" ", n)
    core = re.sub(r"\s+", " ", core).strip(" ,.-")
    if len(core.replace(" ", "")) >= 2:
        out.add(core)
        out.add(core.replace(" ", ""))
    return sorted(out, key=len, reverse=True)


def mask(text: str, *, counterparty_names: Iterable[str] = (), person_names: Iterable[str] = ()) -> tuple[str, Counter]:
    """(가린 원문, 종류별 가린 수). 자리표시는 괄호 없는 낱말로 둔다 — 대괄호는 출력 품질 게이트가 공란으로 읽는다."""
    c: Counter = Counter()

    def sub(rx: re.Pattern, rep, s: str, kind: str) -> str:
        s2, n = rx.subn(rep, s)
        c[kind] += n
        return s2

    t = text
    t = sub(_EMAIL, "비식별이메일", t, "email")
    t = sub(_RRN, "비식별등록번호", t, "rrn")
    t = sub(_BIZ, "비식별사업자번호", t, "biz")
    t = sub(_MOBILE, "비식별휴대폰번호", t, "mobile")
    t = sub(_PHONE, "비식별전화번호", t, "phone")

    def acct(m: re.Match) -> str:
        ctx = t[max(0, m.start() - 40): m.end() + 20]
        if _ACCOUNT_CTX.search(ctx) and sum(ch.isdigit() for ch in m.group(0)) >= 9:
            c["account"] += 1
            return "비식별계좌번호"
        return m.group(0)

    t = _ACCOUNT.sub(acct, t)
    t = sub(_ADDR, "비식별주소", t, "address")
    t = sub(_ADDR_LOT, "비식별주소", t, "address")
    t = sub(_ADDR_EN, "비식별주소", t, "address")

    def road(m: re.Match) -> str:
        # '제3조 ... 로 5' 같은 오탐을 막기 위해 시·도나 시·군·구가 함께 있을 때만 가린다
        if _ADDR_ROAD_CTX.match(m.group(0)):
            c["address"] += 1
            return "비식별주소"
        return m.group(0)

    t = _ADDR_ROAD.sub(road, t)
    t = sub(_NAME_LABEL, lambda m: m.group(1) + "비식별성명", t, "name_label")
    t = sub(_NAME_SIGN, lambda m: m.group(1) + "비식별성명" + m.group(3), t, "name_sign")
    for nm in person_names:
        for v in name_variants(nm):
            if len(v) >= 2:
                t = sub(re.compile(re.escape(v)), "개인상대방", t, "person")
    for nm in counterparty_names:
        for v in name_variants(nm):
            t = sub(re.compile(re.escape(v), re.I), "상대방회사", t, "counterparty")
    return t, c


def residual(text: str) -> Counter:
    """가린 뒤에도 남은 의심 패턴 수(0이어야 API 로 보낸다)."""
    c: Counter = Counter()
    for kind, rx in (("rrn", _RRN), ("biz", _BIZ), ("mobile", _MOBILE), ("email", _EMAIL), ("address", _ADDR_LOT),
                     ("address_en", _ADDR_EN)):
        c[kind] = len(rx.findall(text))
    return +c


__all__ = ["mask", "name_variants", "residual"]
