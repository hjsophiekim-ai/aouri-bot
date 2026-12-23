"""교육·행사·캠프 위탁(우리가 발주) — 사내변호사가 두는 장치를 엔진이 놓치면 보완 호출로 다시 맡긴다.

2026-12-21 교육위탁계약(장학캠프, 고등학생 참가, 연수원 숙박) 실측: 법무 검토자는 인원 감소 시 할인 소멸, 선급금-보증 순서,
잔금 증빙·유보, 산출물 제출 기한, 강사 교체 기준을 고쳤고 엔진은 놓쳤다. 엔진은 연수원 계약·초상 동의·외부 인력을 잡았다.
둘을 합친 것을 매번 점검한다. 계약서에 이미 있거나 엔진 수정 문구에 있으면 묻지 않는다.
"""
from __future__ import annotations

import re
from typing import Any

_EVENT = re.compile(r"교육|연수|캠프|행사|워크숍|세미나|강의|강사|참가자|교육생|수강생", re.I)


def is_event_service(text: str) -> bool:
    return len(_EVENT.findall(text or "")) >= 8


def event_gaps(out: dict[str, Any], text: str, handled: list[str]) -> list[dict[str, str]]:
    from runtime.review.checklists.deal_operations import _repl_has, we_pay

    t = text or ""
    if not is_event_service(t) or not we_pay(out, t):
        return []
    gaps: list[dict[str, str]] = []

    def need(when: bool, key: str, label: str, ask: str, *rxs: str) -> None:
        if not when:
            return
        hid = _repl_has(out, *rxs) if rxs else ""
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": key, "label": label, "ask": ask})

    minors = bool(re.search(r"학생|미성년|청소년|아동|장학생", t))
    stay = bool(re.search(r"숙박|숙식|박\s*\d\s*일|캠프|연수원", t))
    need((minors or stay) and not re.search(r"안전\s*관리\s*계획", t),
         "EV-SAFETY", "참가자(학생) 안전관리·사고 대응 의무가 없음",
         "상대방 의무 조(계약당사자의 책임)에 항을 더해: 이동·교육·숙식·자유시간 전 과정의 안전 확보, 안전관리계획을 교육 "
         "[30]일 전까지 제출해 우리 승인, 간호·야간당직 인력 배치, 참가자 전원 단체상해보험과 배상책임보험 가입 증명 제출, "
         "사고 시 즉시 응급조치·이송과 우리 및 (미성년자면) 보호자 통지, [24]시간 내 서면 보고를 적어라. 상대방·그 사용인 귀책 "
         "손해는 상대방이 해결·배상하고 우리를 면책시키게 한다.",
         r"안전\s*관리\s*계획")
    film = bool(re.search(r"촬영|사진|영상", t))
    need(film and not re.search(r"초상", t),
         "EV-PORTRAIT", "촬영물에 나오는 참가자의 초상 이용 동의 절차가 없음",
         "촬영물 조항에 '상대방은 출연 참가자의 초상 이용 동의(미성년자는 법정대리인 동의 포함)를 우리 양식으로 받아 제출한다' "
         "를 넣고, 촬영물을 우리가 쓸 수 있는 범위(사업부가 정한 소유·이용 범위)를 함께 적어라.",
         r"초상")
    need(bool(re.search(r"개인정보", t)) and (minors or bool(re.search(r"참가자|교육생|명단", t)))
         and not re.search(r"처리\s*(?:를\s*)?위탁|재위탁|파기", t),
         "EV-PRIVACY", "참가자 개인정보를 상대방이 처리하는데 처리위탁 조건(목적 외 이용·재위탁 금지·파기)이 없음",
         "개인정보 조에 항을 더해: 교육 목적 외 이용 금지, 우리 서면 동의 없는 제3자 제공·재위탁 금지, 안전성 확보조치, 유출 시 "
         "즉시 통지, 종료 후 반환·파기와 확인서 제출, 업무 수행자에게 같은 의무 부과를 적어라(개인정보 보호법 제26조).",
         r"재위탁|목적\s*외", r"파기")
    venue = bool(re.search(r"연수원|대관|숙박|교육\s*장소|행사장", t))
    need(venue and not re.search(r"(?:대관|숙박)[^.\n]{0,40}(?:계약서?\s*사본|사본)", t),
         "EV-VENUE", "상대방이 맺는 장소(연수원) 계약의 위약금·해제 위험을 우리가 모름",
         "교육장소 조에 항을 더해: 장소 대관·숙박 계약 사본(위약금·취소 조건 포함)을 체결 후 [7]일 이내 제출, 우리 승인 없이 변경·"
         "해제 금지, 장소를 못 쓰게 되면 즉시 통지하고 우리가 승인하는 대체 장소를 상대방 비용으로 확보, 장소 변경은 우리 사전 "
         "서면 동의를 적어라.",
         r"사본|대체\s*장소")
    need(bool(re.search(r"강사[^.\n]{0,20}교체", t)) and not re.search(r"동등\s*(?:이상|수준)", t),
         "EV-INSTRUCTOR", "강사 교체 시 대체 강사의 자격 기준이 없음",
         "강사 교체 문장을 '사전 서면 동의를 얻어 기존 강사와 동등 이상의 자격·경력을 갖춘 강사로 교체한다' 로 고쳐라.",
         r"동등")
    report = re.search(r"(?:운영\s*)?보고서|산출물|결과\s*보고", t)
    need(bool(report) and not re.search(r"(?:보고서|산출물)[^.\n]{0,60}\d+\s*일\s*(?:이내|내|까지)|"
                                       r"\d+\s*일\s*(?:이내|내)[^.\n]{0,40}(?:보고서|산출물)", t),
         "EV-REPORT-DUE", "산출물(운영보고서·사진·영상) 제출 기한이 없음",
         "산출물을 정한 별첨(또는 본문)에 '교육 종료일부터 [14]일 이내에 운영보고서, 현장 사진, 편집 완료 영상을 전자파일로 "
         "제출한다' 를 넣고, 잔금은 산출물 제출·검수 뒤 지급(또는 그때까지 유보)으로 대금 조와 맞춰라.",
         r"(?:보고서|산출물)[^.]{0,60}\d+\]?\s*일\s*이내|종료일?(?:로)?부터\s*\[?\d+\]?\s*일\s*이내[^.]{0,60}(?:보고서|산출물|영상)")
    actual = re.search(r"실비|실제\s*(?:인원|참여|참가)", t)
    need(bool(actual) and not re.search(r"증빙|영수증|명단", t),
         "EV-PROOF", "실비·인원 정산을 하는데 정산 증빙과 잔금 유보가 없음",
         "대금 조에 항을 더해: 잔금 청구 시 참석자 명단·영수증·거래명세서 등 증빙 제출, 미비하면 보완 요구와 보완까지 잔금 유보, "
         "산출물 제출·검수 완료 전까지 잔금 유보를 적어라. 사업부가 정액으로 합의한 항목은 증빙 대상에서 뺀다.",
         r"잔금[^.]{0,80}(?:증빙|명단|영수증)|(?:증빙|명단|영수증)[^.]{0,80}잔금")
    return gaps


#: 금액이 바뀌는 공식 — 인원·수량 감소, 실비 정산, 할인, 재산정, 단가 적용
_FORMULA = re.compile(r"(?:미달|감소|줄어|초과)[^.\n]{0,80}(?:산정|정산|적용|조정|차감|감액)|재산정|다시\s*산정|할인\s*전|할인을\s*적용|"
                      r"단가[^.\n]{0,30}(?:곱|적용)|실비[^.\n]{0,20}(?:정산|적용)")
#: 인원이 줄면 할인 전 금액을 적용 — 우리가 받기로 한 할인이 사라지는 공식
_DISCOUNT_LOSS = re.compile(r"(?:미달|감소|줄어)[^.]{0,200}?할인\s*전[^.]{0,40}(?:적용|산정)|할인\s*전[^.]{0,60}(?:적용|산정)[^.]{0,120}(?:미달|감소)")


def scenario_gaps(out: dict[str, Any], text: str, handled: list[str]) -> list[dict[str, str]]:
    """금액 공식은 숫자를 넣어 굴려 봐야 함정이 보인다(2026-12-21: 인원 60→50명이면 할인이 사라지는 공식을 엔진이 그대로 둠)."""
    from runtime.review.checklists.deal_operations import _repl_has, _sentences_with, we_pay

    t = text or ""
    if not we_pay(out, t):
        return []
    gaps: list[dict[str, str]] = []
    if _DISCOUNT_LOSS.search(t):
        hid = _repl_has(out, r"할인", r"유지|그대로|차감")
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": "SC-DISCOUNT", "label": "수량·인원이 줄면 '할인 전 금액' 을 적용해 합의한 할인이 사라짐",
                         "ask": "그 공식 문장을 숫자로 굴려 보라(예: 기준 인원의 80%만 참가). 할인 전 금액을 다시 적용해 우리가 받기로 한 "
                                "할인이 사라지거나 줄면, '줄어든 항목의 실비 감소분을 계약금액에서 차감하고 기존 할인은 그대로 유지한다' 로 "
                                "고쳐라. current 에 계산 결과(할인 소멸액)를 적는다."})
    if re.search(r"견적", t) and _FORMULA.search(t) and not re.search(r"별\s*첨[^\n]{0,15}견적|견적서[^\n]{0,20}(?:별첨|첨부)", t):
        hid = _repl_has(out, r"견적", r"별\s*첨|첨부")
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": "SC-QUOTE", "label": "금액 재산정의 근거인 견적서(항목별 금액)가 계약서에 붙어 있지 않음",
                         "ask": "재산정·정산 문장이 기대는 견적서를 '[별첨N] 견적서(항목별 금액·인원 변동 항목 구분)' 로 붙이고 붙임 "
                                "목록에 더하라. 견적서 총액(부가세 포함)이 대금 조의 금액과 맞는지 확인 사항으로 남긴다."})
    sents = _sentences_with(_FORMULA, t)
    if sents and not gaps:
        hid = _repl_has(out, r"(?:정산|산정|차감|조정)")
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": "SC-FORMULA", "label": "금액이 바뀌는 공식을 숫자로 굴려 보지 않음",
                         "ask": "대금이 바뀌는 문장(" + " / ".join(s[:60] for s in sents[:3]) + ")에 숫자를 넣어 두세 경우(수량·인원 "
                                "감소, 증가, 중도 취소)를 계산하라. 우리가 원래 합의보다 더 내거나, 할인·공제가 사라지거나, 이중 공제·이중 "
                                "청구가 생기거나, 차액을 돌려받을 기한이 없으면 그 문장을 고친다. 문제가 없으면 issues 에 쓰지 말고 "
                                "checklist 에 '금액 공식 시나리오 — 문제 없음' 과 계산을 남긴다."})
    return gaps


__all__ = ["event_gaps", "is_event_service", "scenario_gaps"]
