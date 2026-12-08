"""계약 성격의 단일 판정 — 계약 전체를 읽은 판단이 키워드보다 먼저다(2026-12-08).

실측: 브랜드 공간용 건물 **임대차계약서**에 사전질문 11개가 전부 광고매체 집행 질문(광고기간·송출 기준·미송출 환불)으로
나갔다. 계약 전문을 읽은 AI 질문 계획은 이 계약을 임대차로 보고 임대차 질문(전대·임대인 동의·철거·인도·원상복구)을
만들었는데, 그 뒤에 도는 키워드 모델(광고 거래모델)이 "간판, 광고물 등의 설치 금지"·"공급중단" 같은 부수 조항의
낱말과 담당자 설명의 "건물 노출도" 만으로 광고계약을 확정하고 질문을 통째로 갈아 끼웠다.

변호사는 계약서 몇 낱말로 계약 종류를 정하지 않는다. 제목·당사자·급부와 반대급부·대가 구조를 읽고 정한다. 그래서:

1. 계약 성격은 한 곳(`resolve_contract_nature`)에서 정한다. 우선순위는
   (a) 계약 전문을 읽은 AI 판단(`ContractQuestionPlan.contract_nature`, 급부·반대급부의 실질),
   (b) AI 판단이 없으면 계약서 제목·담당자가 고른 계약유형·검토가 확정한 canonical 유형.
2. 키워드로 켜지는 유형별 질문 묶음·체크리스트(광고매체·건설·위탁매매·비밀유지)는 **그 계약 성격에 해당할 때만**
   켜진다(`pack_allowed`). 성격을 모를 때만 종전처럼 각 모델이 스스로 판단한다.

회사명·계약명은 쓰지 않는다. 계약 종류 어휘만 쓴다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

#: 계약 종류 → 그 종류를 가리키는 말(제목·유형명·AI 의 '거래의 법적 성질' 에서 읽는다).
FAMILIES: dict[str, re.Pattern[str]] = {
    "lease": re.compile(r"임대차|전대차|임차|임대|렌탈|리스|lease|rental|tenancy", re.I),
    "advertising": re.compile(r"광고|홍보|협찬|매체\s*집행|캠페인\s*집행|인플루언서|브랜디드|advertis|sponsor|media\s*buy", re.I),
    "content_production": re.compile(r"콘텐츠\s*제작|영상\s*제작|촬영|제작\s*(?:대행|용역)|content\s*production", re.I),
    # '도급' 만으로는 건설이 아니다 — 콘텐츠 제작·소프트웨어 개발도 법적 성질은 도급이다.
    "construction": re.compile(r"공사|시공|인테리어|건설|construction", re.I),
    "nda": re.compile(r"비밀\s*유지|기밀\s*유지|\bnda\b|non[-_ ]?disclosure|confidentiality", re.I),
    "sales_consignment": re.compile(r"매매|위탁\s*판매|위탁매매|판매\s*(?:대행|위탁|지원)|대리점|유통|distribution|dealer|consign", re.I),
    "supply": re.compile(r"물품\s*공급|공급|구매|납품|supply|purchase", re.I),
    "employment": re.compile(r"고용|근로|employment", re.I),
    "license": re.compile(r"라이선스|사용\s*허락|이용\s*허락|license", re.I),
    "service": re.compile(r"용역|위임|자문|컨설팅|consult|service", re.I),
    "research": re.compile(r"연구|산학", re.I),
}

#: 법적 형식만 가리키는 종류 — 거래의 실질을 정하지 못하므로 질문 묶음을 막는 근거로 쓰지 않는다.
GENERIC_FAMILIES: frozenset[str] = frozenset({"service"})

#: 키워드 질문 묶음 → 그 묶음이 성립하는 계약 종류(하나라도 맞으면 켠다).
PACK_FAMILIES: dict[str, frozenset[str]] = {
    "advertising": frozenset({"advertising", "content_production"}),
    "construction": frozenset({"construction"}),
    "sales_consignment": frozenset({"sales_consignment", "supply"}),
    "nda": frozenset({"nda", "employment"}),
}

_RX_DOC_TITLE = re.compile(r"[가-힣A-Za-z·\s]{0,20}계약서|[A-Za-z ]{0,40}(?:AGREEMENT|CONTRACT)", re.I)


def families_of(text: str) -> set[str]:
    t = str(text or "")
    return {name for name, rx in FAMILIES.items() if rx.search(t)}


def document_title(contract_text: str) -> str:
    """계약서 첫머리의 제목("임대차계약서", "SUPPLY AGREEMENT" 등)."""
    head = re.sub(r"\[페이지\s*\d+\]", " ", str(contract_text or "")[:800])
    m = _RX_DOC_TITLE.search(head)
    return re.sub(r"\s+", " ", m.group(0)).strip() if m else ""


@dataclass
class ContractNature:
    families: set[str] = field(default_factory=set)
    source: str = ""        # "ai" | "document" | ""
    basis: str = ""

    @property
    def known(self) -> bool:
        return bool(self.families)

    def to_dict(self) -> dict[str, Any]:
        return {"families": sorted(self.families), "source": self.source, "basis": self.basis}

    @classmethod
    def from_dict(cls, d: Any) -> "ContractNature":
        if not isinstance(d, dict):
            return cls()
        return cls(families=set(d.get("families") or []), source=str(d.get("source") or ""), basis=str(d.get("basis") or ""))


def resolve_contract_nature(*, plan: Any = None, contract_text: str = "", contract_type_label: str = "",
                            contract_type_code: str = "") -> ContractNature:
    """계약 성격 하나를 정한다 — 계약 전문을 읽은 판단(AI) → 제목·고른 유형·canonical 유형 순."""
    nature = str(getattr(plan, "contract_nature", "") or "") if plan is not None else ""
    if plan is not None and getattr(plan, "status", "") == "ai" and nature:
        fams = families_of(nature)
        if fams:
            return ContractNature(fams, "ai", f"계약 전문을 읽은 판단: {nature[:120]}")
    title = document_title(contract_text)
    named = [x for x in (title, str(contract_type_label or ""), str(contract_type_code or "").replace("_", " ")) if x.strip()]
    fams: set[str] = set()
    for x in named:
        fams |= families_of(x)
    if fams:
        return ContractNature(fams, "document", "계약서 제목·계약유형: " + " / ".join(named)[:160])
    return ContractNature()


def pack_allowed(nature: ContractNature | None, pack: str) -> bool:
    """키워드 질문 묶음 `pack` 을 이 계약에 켜도 되는가. 성격을 모르면 막지 않는다(각 모델이 스스로 판단)."""
    if nature is None or not nature.known:
        return True
    specific = nature.families - GENERIC_FAMILIES
    if not specific:
        # '용역계약서' 처럼 법적 형식만 말하는 이름은 거래의 실질(판매 지원·광고 집행·공사)을 정하지 못한다 —
        # "영업지원 용역계약서" 의 실질은 위탁판매 지원이었다(2026-12-08 회귀 대조). 막지 않는다.
        return True
    return bool(specific & PACK_FAMILIES.get(pack, frozenset({pack})))


__all__ = ["ContractNature", "FAMILIES", "PACK_FAMILIES", "document_title", "families_of", "pack_allowed",
           "resolve_contract_nature"]
