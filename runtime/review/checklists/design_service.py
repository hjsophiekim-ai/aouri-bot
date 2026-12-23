"""설계·디자인·인테리어·BI 용역(우리가 발주)에서 사내변호사가 두는 장치 — 엔진이 놓치면 보완 호출로 다시 맡긴다.

2026-12-21 법무팀 수정본(카페·베이커리 BI·인테리어 설계 용역계약)과 엔진 재검토 결과를 맞대어, 엔진이 지침(원칙 32)을 받고도
문구로 넣지 않은 항목만 골랐다. 계약서에 이미 있거나 엔진 수정 문구에 있으면 묻지 않는다. 문구는 엔진이 쓴다(여기서는 지시만).
"""
from __future__ import annotations

import re
from typing import Any

_I = re.IGNORECASE
_DESIGN = re.compile(r"설계|디자인|인테리어|감리|\bBI\b|브랜드\s*아이덴티티|design|interior", _I)


def is_design_service(text: str) -> bool:
    return len(_DESIGN.findall(text or "")) >= 8


def design_gaps(out: dict[str, Any], text: str, handled: list[str]) -> list[dict[str, str]]:
    from runtime.review.checklists.deal_operations import _our_names, _repl_has, we_pay

    t = text or ""
    if not is_design_service(t) or not we_pay(out, t):
        return []
    gaps: list[dict[str, str]] = []

    def need(when: bool, key: str, label: str, ask: str, *rxs: str) -> None:
        if not when:
            return
        hid = _repl_has(out, *rxs)
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": key, "label": label, "ask": ask})

    pub = re.search(r"(?:홍보|광고|포트폴리오)[^.\n]{0,40}사용할\s*수\s*있", t)
    need(bool(pub) and not re.search(r"(?:오픈|공개|출시)\s*(?:후|이후)[^.\n]{0,60}(?:홍보|광고|포트폴리오)", t),
         "DS-PUBLICITY", "상대방의 성과물 홍보 사용이 우리 공개 전에도, 협의만으로 가능함",
         "상대방의 홍보·포트폴리오 사용 문장을 고쳐, 우리 매장·브랜드 공개(오픈) 후에, 우리가 사전에 서면으로 승인한 자료에 한해 "
         "사용하게 하라(원문 문장을 target_text 로).",
         r"(?:오픈|공개)\s*(?:후|이후|전)", r"서면")
    need(not re.search(r"SNS|공개하기\s*전|공개\s*전까지", t),
         "DS-PREDISCLOSE", "우리 공개 전 BI·콘셉트·일정의 SNS·포트폴리오 노출 금지가 없음",
         "비밀유지 조에 항을 더해, 우리가 공개하기 전까지 BI·매장 콘셉트·메뉴·오픈 일정 등 사업 정보를 SNS·포트폴리오 등 어떤 "
         "방법으로도 공개하지 않게 하고, 협력업체·전문업체에 비밀정보를 줄 때 같은 수준의 의무를 서면으로 지우며(위반은 상대방 책임), "
         "계약 종료 시 우리 요청에 따라 자료를 반환·파기하고 서면으로 확인하게 하라.",
         r"SNS|공개하기\s*전|공개\s*전까지")
    unpaid = re.search(r"(?:대금|대가|댓가)[^.\n]{0,15}(?:미지급|지급이\s*이루어\s*지지\s*않)", t)
    need(bool(unpaid) and not re.search(r"미지급\s*(?:이란|이라\s*함은)|미지급의\s*의미", t),
         "DS-UNPAID", "'대금 미지급 성과물' 사용 제한의 '미지급' 정의가 없음",
         "미지급 성과물 문장을 고쳐 '미지급' 을 지급기일이 지난 뒤에도 정당한 사유 없이 지급하지 않은 경우로만 정의하고, 우리가 "
         "지체상금·감액·손해배상·하자를 이유로 공제·유보한 금액은 미지급이 아니며, 시공사 견적·입찰, 인허가, 공사 목적의 사용은 "
         "지급 여부와 관계없이 허용한다고 적어라. 일부 대금만 예외로 두는 문구는 '지급기일이 도래하지 않은 대금' 으로 넓힌다.",
         r"미지급", r"지급기일|정당한\s*사유")
    sub = re.search(r"협력\s*업체|재위탁|하도급|외주", t)
    need(bool(sub) and not re.search(r"(?:협력\s*업체|하도급|재위탁)[^.]{0,80}(?:행위로\s*보|책임을\s*진|책임을\s*부담)", t),
         "DS-SUBCON", "협력업체 활용의 사전 서면 승인과 상대방 책임이 없음",
         "양도·하도급 조(또는 과업내용서가 허용한 협력업체 문장)에 '협력업체를 활용하려면 사전에 우리 서면 승인을 받고, 협력업체의 "
         "행위는 상대방의 행위로 보아 상대방이 책임진다' 를 넣어라.",
         r"협력\s*업체|하도급|재위탁", r"서면", r"책임")
    need(bool(re.search(r"감리|자재|시공사", t)) and not re.search(r"청렴|금품|향응|리베이트", t),
         "DS-INTEGRITY", "감리·자재 검토를 맡는 상대방의 이해충돌·금품 수수 금지(청렴)가 없음",
         "특약에 항을 더해, 상대방은 이 공사의 시공에 직접 또는 특수관계인을 통해 참여하지 않고, 시공사·자재업체 등으로부터 이 계약과 "
         "관련한 금품·향응·수수료 등 이익을 받지 않으며, 위반 시 우리가 즉시 해지할 수 있게 하라. 그룹 청렴계약 이행 특약을 "
         "별첨으로 붙인다고 적는다(별첨 번호는 붙임 목록에 맞춘다).",
         r"금품|청렴|리베이트|향응")
    need(bool(re.search(r"착수\s*전\s*(?:협의|확정)", t)),
         "DS-DEFER", "수량·범위가 '착수 전 협의/확정' 으로 미뤄져 정해지지 않음",
         "계약서와 과업내용서가 서로 미루는 문장(착수 전 협의·확정)을 체결 시 붙일 목록(예: [별첨N] 어플리케이션·성과품 목록)에 "
         "따르게 고치고, 붙임 목록에 그 별첨을 더하라. 과업내용서의 같은 문장도 함께 고친다.",
         r"별첨|목록")
    need(bool(re.search(r"설계\s*단계에\s*(?:의하여|의해|따라)\s*산정", t)),
         "DS-RATIO", "중도 해지 정산 기준('설계단계에 의하여')으로는 수행분 금액을 계산할 수 없음",
         "중도 정산 문장을 '[별첨N] 단계별 대가 비율표에 따라 산정한다' 로 고치고 붙임 목록에 별첨을 더하라. '대가를 지불하여야 "
         "한다' 는 '정산한다' 로 바꾼다.",
         r"비율")
    need(bool(re.search(r"검토\s*및\s*승인", t)) and bool(re.search(r"최종[^.\n]{0,20}승인은", t)),
         "DS-ROLE", "상대방의 '검토 및 승인' 이 같은 항의 '최종 승인은 우리·시공사' 와 부딪힘",
         "상대방 역할을 '디자인 적합성 검토 및 의견 제공' 으로 고쳐라(최종 발주·시공 승인은 우리와 시공사). 현장 방문 의견은 "
         "'방문일부터 [5]영업일 이내 서면 제출' 로 기한을 둔다. 과업내용서의 같은 문장도 함께 고친다.",
         r"의견")
    need(bool(re.search(r"환불|환급", t)) and not re.search(r"(?:환불|환급)[^.\n]{0,50}\d+\s*일", t),
         "DS-REFUND", "상대방 귀책 중단 시 환급 기한이 없음",
         "정산·환급 문장에 '상대방은 우리의 서면 요구일부터 [14]일 이내에 환급액을 지급한다' 를 붙여라.",
         r"(?:환급|환불|반환)[^.]{0,60}\d+\]?\s*일")
    need(bool(re.search(r"실측\s*후\s*확정", t)) and not re.search(r"실측[^.]{0,60}(?:계약금액|금액)[^.]{0,20}(?:변경|영향)", t),
         "DS-AREA", "'실측 후 확정' 면적이 달라질 때 계약금액이 바뀌는지 정함이 없음",
         "면적 문장(표지와 본문 모두)에 '실측 결과에 따라 면적이 달라지더라도 계약금액은 변경되지 않는다' 를 붙여라(총액 확정 "
         "계약일 때). 표지는 괄호 안 짧은 문구로.",
         r"실측", r"계약금액")
    # 하자담보책임기간이 준공(완료) 시까지로 끝나 준공 뒤 드러난 설계 하자를 물을 기간이 없다(법무팀: 준공 후 [1]년)
    need(bool(re.search(r"하자\s*(?:담보)?\s*(?:책임)?\s*기간[^.\n]{0,40}?(?:준공|완료|종료|납품)[^.\n]{0,10}?(?:시|때)\s*까지", t))
         and not re.search(r"(?:준공|완료)[^.\n]{0,10}(?:후|부터)\s*\[?\s*\d*\s*\]?\s*년", t),
         "DS-DEFECT", "하자담보책임기간이 준공(완료) 때 끝나 준공 뒤 드러난 설계 하자를 물을 수 없음",
         "하자담보책임기간 문장을 '준공일부터 [1]년' 으로 고쳐라(설계상 오류·누락으로 인한 하자는 그 기간 안에 통지한 것에 책임). "
         "표지 요약과 본문이 다르면 둘 다 고친다.",
         r"하자", r"(?:준공|완료)[^.]{0,12}(?:후|부터)")
    # 계약서·과업내용서·견적서를 함께 묶는데 서로 다를 때 무엇이 앞서는지 정함이 없다
    docs = {d for d in ("과업내용서", "과업지시서", "과업내역서", "견적서", "제안서", "별첨", "부속서") if d in t}
    need(len(docs) >= 2 and not re.search(r"우선\s*순위|(?:계약서|본\s*계약)[^.\n]{0,60}(?:순서로|순으로)\s*우선|"
                                          r"(?:상충|불일치|다른\s*경우)[^.\n]{0,40}(?:계약서|본\s*계약)[^.\n]{0,20}우선", t),
         "DS-PRIORITY", "계약서·과업내용서·견적서가 서로 다를 때 우선순위가 없음",
         "계약서 끝 조(또는 총칙)에 '이 계약의 문서는 계약서, 과업내용서, 그 밖의 별첨, 견적서의 순서로 우선한다' 를 넣어라. "
         "새 조로 넣을 때는 기본 계약서의 마지막 조 뒤에 둔다.",
         r"우선")
    # 관할 — "갑의 관할 법원" 처럼 우리 쪽이지만 어느 법원인지 모호하고, 계약서·답변에 우리 본점 주소가 있으면 그 법원으로 특정
    ours = _our_names(out, t, short=True)
    forum = any(re.search(rf"[“\"']?{re.escape(n)}[”\"']?\s*의\s*관할\s*법원", t) for n in ours)
    if forum:
        from runtime.review.court_venue import our_courts

        from runtime.review.direction_gate import resolve_party_label

        th = str(out.get("counterparty_label") or "")
        theirs = [x for x in {th, resolve_party_label(th, t), re.sub(r"\s*[(（].*$", "", th).strip(" “”\"'")} if x]
        courts = our_courts(t, ours, theirs)
        if len(courts) == 1:
            court = next(iter(courts))
            need(True, "DS-COURT", f"'우리 관할 법원' 이 어느 법원인지 모호함(우리 본점 소재지 관할: {court})",
                 f"관할 문장을 '{court}을 제1심 관할법원으로 한다' 로 특정하라(계약서에 적힌 우리 본점 주소의 관할 법원). "
                 "다른 법원으로 바꾸지 마라.", re.escape(court))
    return gaps


__all__ = ["design_gaps", "is_design_service"]
