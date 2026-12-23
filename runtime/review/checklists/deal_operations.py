"""거래 운영 장치 점검과 우선순위 정리 — 사내변호사처럼 계약을 처음부터 끝까지 굴려 본다(2026-12-17 지시).

실측(해외 디자인 에이전시 계약): 엔진은 조항별 쟁점(면책·지식재산·홍보)을 잘 찾았지만, 실무 사내변호사가 먼저 거는 장치 —
중도금·잔금의 검수·승인 연동, 확정 납기와 지체상금, 하자 보완 절차, 해외 송금을 고려한 지급기한, 예비비·실비 한도,
상대방 본국법·본국 법원 대신 중립 중재 — 를 빠뜨렸고, 쟁점 21개를 비슷한 무게로 늘어놓았다.

여기서 하는 일(결정적):
  1) `operations_gaps` — 우리가 대금을 내는 계약에서 장치가 계약서에 없고 엔진 쟁점도 다루지 않은 것을 찾는다.
     엔진에 다시 맡길 보완 지시(`ops_followup_focus`)를 만든다 — 문구는 엔진이 계약서 표현에 맞춰 쓴다.
  2) `prioritize` — 필수·권장 수정이 많으면 1순위(돈·권리·일정·사업부 요청)가 아닌 권장수정을 '기타 정리'(LOW)로 내리고,
     확인 질문을 서명 전에 꼭 필요한 5개로 줄인다. 지우지 않는다 — 변경추적본에는 그대로 남는다.
"""
from __future__ import annotations

import re
from typing import Any

MAX_NEGOTIATION_ITEMS = 10
MAX_MINOR_ITEMS = 4
MAX_CONFIRM_QUESTIONS = 5

_I = re.I


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def we_pay(out: dict[str, Any], contract_text: str) -> bool:
    """우리가 상대방에게 대금을 내는 거래인가 — 엔진이 정리한 돈의 흐름(payer/payee)으로 본다(언어 무관)."""
    from runtime.review.direction_gate import resolve_party_label

    o = _s((out.get("our_party") or {}).get("label"))
    role = _s((out.get("our_party") or {}).get("role"))
    if re.search(r"공급자|제공자|수급인|수탁자|판매자|매도인|라이선서|licensor|supplier|vendor|agency|contractor", role, _I) \
            and not re.search(r"고객|이용자|발주|구매|위탁자|client|customer|buyer|licensee", role, _I):
        return False
    names = {x for x in (o, resolve_party_label(o, contract_text)) if x}
    bare = {re.sub(r"\s*[(（].*$", "", n).strip(" “”\"'") for n in names}
    names |= {b for b in bare if b}
    flows = [f for f in out.get("money_flows") or [] if isinstance(f, dict) and not f.get("pass_through")]
    ours_pay = sum(1 for f in flows if any(n and n in _s(f.get("payer")) for n in names))
    ours_get = sum(1 for f in flows if any(n and n in _s(f.get("payee")) for n in names))
    if ours_pay or ours_get:
        return ours_pay > ours_get
    return bool(re.search(r"고객|이용자|발주|구매|위탁자|도급인|client|customer|buyer|licensee", role, _I))


# ── 장치별 판정: (있는가, 엔진이 다뤘는가) ─────────────────────────────────────────

_PAY_SENT = re.compile(r"[^.\n。]*(?:invoice|instal(?:l)?ment|payment|pay\b|청구|지급|선급금|착수금|중도금|잔금)[^.\n。]*"
                       r"(?:\d+\s*%|EUR|USD|KRW|원|€|\$)[^.\n。]*", _I)
_SCHED_HEAD = re.compile(r"(?:invoic\w*|payment|billing)\s+(?:schedule|plan|terms)|(?:지급|청구|대금)\s*(?:일정|조건|방법)", _I)
_ACCEPT = re.compile(r"accept|approv|sign[- ]?off|검수|승인|합격|인수", _I)
_SOFT_DUE = re.compile(r"\b(?:indicative(?:ly)?|approximately|approx\.|estimated|tentative(?:ly)?|target(?:ed)?)\b[^.\n]{0,80}"
                       r"(?:deliver|complet|launch|deadline|end of)"
                       r"|(?:deliver\w*|completion|delivery date)[^.\n]{0,60}\b(?:indicative(?:ly)?|approximately|estimated|tentative)"
                       r"|(?:납품|완료|준공|인도)\s*(?:일|기한|시기)?[^.\n]{0,30}(?:예정|목표|잠정|약\s*\d)", _I)
_LD = re.compile(r"liquidated damages|delay (?:penalt|damages)|late delivery (?:penalt|charge)|service credit|"
                 r"지체\s*상금|지연\s*배상|지체\s*배상|지연\s*손해금", _I)
_DELIVERY = re.compile(r"deliver|milestone|deadline|납품|납기|인도|완료\s*기한", _I)
_DEFECT_BAR = re.compile(r"cannot\s+make\s+any\s+claims?\s+based\s+on\s+defects|no\s+(?:obligation|liability)\s+as\s+to\s+(?:results|defects)|"
                         r"하자[^.\n]{0,20}(?:청구할 수 없|책임을 지지 않)", _I)
_NOTICE_SHORT = re.compile(r"within\s+(?:one|two|three|four|five|six|seven|[1-7])\s+(?:\(\d\)\s*)?(?:business\s+|working\s+)?days?"
                           r"[\s\S]{0,200}?(?:forfeit|lose|waive)|"
                           r"(?:[1-7])\s*일\s*(?:이내|내)[^.\n]{0,60}(?:상실|청구할 수 없)", _I)
_COSTS = re.compile(r"expenses?|travel|accommodation|buffer|contingenc|out[- ]of[- ]pocket|실비|출장비|여비|예비비|추가\s*비용", _I)
#: 상대방이 우리에게 청구·정산하는 비용임을 보이는 말
_COST_CLAIM = re.compile(r"청구|정산|상환|변제|지급(?:받|을\s*요청)|reimburs|invoice|charg|bill(?:ed|able)|recharg", _I)
#: 우리가 제3자(전문업체·관공서)에게 직접 내는 실비 — 상대방 청구 대상이 아니다
_COST_THIRD = re.compile(r"관공서|납부비|공과금|수수료\s*등\s*실비|전문업체\s*비용|third[- ]party\s+(?:fees|costs)|paid\s+directly", _I)
_CAP = re.compile(r"\bcap(?:ped)?\b|not (?:to )?exceed|maximum|up to (?:EUR|USD|€|\$)|한도|초과하지|상한", _I)
_NET = re.compile(r"net\s+(\d{1,2})\s+days|within\s+(\d{1,2})\s+(?:calendar\s+)?days\s+(?:of|after|from)[^.\n]{0,30}invoice|"
                  r"(?:청구서|세금계산서)[^.\n]{0,30}?(\d{1,2})\s*일\s*(?:이내|내)", _I)
_NO_REFUND = re.compile(r"(?:will|shall) not be refunded|non-refundable|no refund|환불하지\s*않|반환하지\s*않|반환\s*청구할\s*수\s*없", _I)
#: 준거법 — "subject to Danish Law", "governed by the laws of Denmark", "준거법은 독일법" (법 이름이 있어야 한다:
#: "subject to the Client's approval" 을 준거법으로 읽지 않게)
_LAW = re.compile(r"(?:subject to|governed by|construed in accordance with)\s+(?:the\s+)?([A-Z][a-z]+)\s+[Ll]aws?\b"
                  r"|(?:governed by|subject to|construed in accordance with)\s+the\s+laws?\s+of\s+(?:the\s+)?([A-Z][A-Za-z]+(?:\s+[A-Z][a-z]+)*)"
                  r"|준거법은\s*([가-힣]+?)\s*법")
_KOREA = re.compile(r"Korea|Republic of Korea|대한민국|한국", _I)
_NEUTRAL = re.compile(r"Singapore|Hong Kong|SIAC|HKIAC|ICC|arbitration", _I)


def _key(v: Any) -> str:
    return re.sub(r"[\W_]+", "", _s(v)).lower()


def _sentences_with(rx: re.Pattern[str], text: str) -> list[str]:
    """rx 가 든 문장. 조항 번호·소수("4.3", "5.4.")의 점에서는 문장을 끊지 않는다."""
    masked = re.sub(r"(?<=\d)\.(?=\d)|(?<=\b\d)\.(?=\s)|(?<=\b\d\d)\.(?=\s)", "\x00", text)
    # PDF 추출문은 문장 중간에 줄바꿈이 있다("cannot make any\nclaims") — 빈 줄만 문장 경계로 본다(길이는 그대로)
    masked = re.sub(r"(?<!\n)\n(?!\n)", " ", masked)
    out = []
    for m in re.finditer(rf"[^.\n。]*(?:{rx.pattern})[^.\n。]*", masked, rx.flags):
        out.append(text[m.start():m.end()])
    return out


def _handled(out: dict[str, Any], repl_rx: str, anchors: list[str] | None = None) -> str:
    """엔진 수정 문구가 그 장치를 넣었는가 — 수정 문구(replacement)에 장치가 있고, 고칠 문장이 정해진 장치면 그 문장을 고칠 때만.
    제목·설명에 낱말이 있다는 것만으로는 다룬 것으로 보지 않는다(2026-12-17: '30일'·'Korea' 가 다른 쟁점에 있어 놓쳤다)."""
    # 짧은 기준 문장(청구 일정표의 "January 8, 2027: 50%")도 그 줄을 고쳐야 다룬 것이다
    akeys = [k for k in (_key(a) for a in anchors or []) if len(k) >= 8]
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        repl = _s(rw.get("replacement_text"))
        if not repl.strip() or not re.search(repl_rx, repl, _I):
            continue
        if anchors is None:
            return _s(it.get("id")) or "?"
        tk = re.sub(r"^\d+", "", _key(rw.get("target_text")))
        if tk and any(a[:30] in tk or tk[:30] in a for a in (re.sub(r"^\d+", "", k) for k in akeys)):
            return _s(it.get("id")) or "?"
    return ""


def operations_gaps(out: dict[str, Any], contract_text: str) -> list[dict[str, str]]:
    """계약서에 없거나 약한데 엔진이 문구로 다루지 않은 장치. [{key, label, ask}]
    ① 엔진이 스스로 그린 뼈대(연결·구조·의무 줄)에서 문구가 빠진 것 — 계약 유형·우리 역할과 무관하게 모든 계약
    ② 연결 계약 종료 연동·우리 약속·대납 비용 상환 — 모든 계약의 안전망
    ③ 우리가 대금을 내는 계약의 운영 장치(아래)"""
    text = _s(contract_text)
    if not text.strip():
        return []
    gaps: list[dict[str, str]] = []
    handled: list[str] = []
    # 뼈대·안전망으로 다룬 쟁점은 우선순위에서 가산만 한다 — 운영 장치(ops_handled)처럼 분량 제한에서 모두 빼면 쟁점이 24건까지
    # 불었다(2026-12-18 실측: 건설 도급)
    frame: list[str] = []
    gaps += structure_gaps(out, frame)
    gaps += linked_and_promise_gaps(out, text, frame)
    gaps += agency_gaps(out, text, frame)
    # 설계·디자인·인테리어 용역 — 법무팀 수정본에서 일반화한 장치(2026-12-21)
    from runtime.review.checklists.design_service import design_gaps

    gaps += design_gaps(out, text, frame)
    # 교육·행사·캠프 위탁과 금액 공식 시나리오(2026-12-21 교육계약 실측)
    from runtime.review.checklists.event_service import event_gaps, scenario_gaps

    gaps += event_gaps(out, text, frame)
    # 영상·광고 콘텐츠 제작(생성형 AI 포함) — 2026-12-21 캠페인 영상 제작계약 실측
    from runtime.review.checklists.content_ai import content_gaps

    gaps += content_gaps(out, text, frame)
    # 크리에이터 게시형 광고와 대금 계약의 배상·지연 정리 — 2026-12-23 숏폼 광고 계약 실측
    from runtime.review.checklists.influencer import influencer_gaps

    gaps += influencer_gaps(out, text, frame)
    gaps += scenario_gaps(out, text, frame)
    if frame:
        out["frame_handled"] = sorted(set(frame))
    gaps += promised_edit_gaps(out, text)
    if not we_pay(out, text):
        if handled:
            out["ops_handled"] = sorted(set(handled))
        return gaps

    def add(key: str, label: str, ask: str, repl_rx: str, anchors: list[str] | None = None) -> None:
        hid = _handled(out, repl_rx, anchors)
        if hid:
            handled.append(hid)   # 엔진이 이미 넣은 운영 장치 — 우선순위 정리에서 보완 쟁점(OP)처럼 남긴다
        else:
            gaps.append({"key": key, "label": label, "ask": ask})

    pay = [m.group(0) for m in _PAY_SENT.finditer(text)]
    # 표 형태의 청구 일정("INVOICING SCHEDULE" 아래 "January 8, 2027: 50%") — 머리글 아래 줄도 대금 문장이다
    for h in _SCHED_HEAD.finditer(text):
        for ln in text[h.end():h.end() + 600].split("\n")[:9]:
            if re.search(r"\d+\s*%|(?:EUR|USD|KRW|€|\$)\s*[\d,]+|[\d,]+\s*원", ln):
                pay.append(ln.strip())
    unlinked = [p for p in pay if not _ACCEPT.search(p)]
    # 본문 대금 조가 이미 중도금·잔금을 검수와 묶었으면 표지 요약표("선급금 40%: ₩… (계약 시)")에 검수 낱말이 없어도 보완하지
    # 않는다 — 요약표만 보고 대금 조 전체를 다시 써 합의된 지급기한(10일)을 [30]일로 바꾸고 새 서류(착수 신고서)를 지급 조건에
    # 넣었다(2026-12-21 실측: 법무팀은 기한을 그대로 두고 보증서·세금계산서만 전제로 함)
    linked_body = any(_ACCEPT.search(p) and re.search(r"중도금|잔금|instal|milestone|balance|final\s+payment", p, _I)
                      for p in _sentences_with(re.compile(r"중도금|잔금|instal|milestone|balance|final\s+payment", _I), text))
    if pay and len(unlinked) >= max(1, len(pay) // 2) and not linked_body:
        add("ACCEPT-PAY", "대금 청구가 날짜·착수만 기준이고 우리 검수·승인과 연결되지 않음",
            "중도금·잔금은 해당 산출물을 우리가 검수·승인한 뒤에만 청구하고, 착수금은 서명·실제 착수 후 청구하게 하라. "
            "승인 대상 산출물이 납품 목록에 없으면 함께 넣고, 청구서에 증빙을 붙이게 하라. 청구 일정표의 각 줄을 고친다. "
            "합의된 지급 비율·지급기한(일수)은 바꾸지 말고, 지급 조건에 계약에 없던 서류를 새로 더하지 마라.",
            r"accept|approv|검수|승인", unlinked)
    soft = _sentences_with(_SOFT_DUE, text)
    if soft:
        add("FIRM-DUE", "납기가 '예정·indicatively' 로만 적혀 지연 여부를 판단할 수 없음",
            "예정 납기를 확정일로 바꾸고, 변경은 양측 사전 서면 합의로만 하게 하라(날짜가 계약서·일정표에 있으면 그 날짜를 쓴다).",
            r"shall (?:deliver|complete)|no later than|deadline|by \d{1,2} [A-Z][a-z]+ \d{4}|by [A-Z][a-z]+ \d{1,2},? \d{4}|"
            r"written agreement|확정|서면\s*합의|까지\s*(?:납품|완료|인도)", soft)
    if _DELIVERY.search(text) and not _LD.search(text):
        add("DELAY-LD", "상대방 귀책 지연에 대한 배상(지체상금) 장치가 없음",
            "상대방 귀책으로 최종 납품이 늦어지면 지체상금(일 비율·상한은 정해지지 않았으면 [ ])을 내고, 미지급 대금에서 공제할 수 있게 "
            "하는 조항을 넣어라. 우리 귀책·불가항력 기간은 뺀다.",
            r"liquidated|지체\s*상금|delay[^.]{0,30}damages|per (?:calendar |business )?(?:day|week) of delay|"
            r"reduc\w*[^.]{0,80}\bdelay|delay[^.]{0,80}\breduc|지연[^.]{0,40}감액")
    bars = _sentences_with(_DEFECT_BAR, text) + _sentences_with(_NOTICE_SHORT, text)
    if bars:
        add("DEFECT-REMEDY", "하자 청구 배제·짧은 통지 실권으로 결과물 품질을 다툴 수 없음",
            "합의한 요건에 못 미치면 무상 보완을 요구할 수 있게 하고, 보완 기한을 넘기면 감액·제3자 보완 비용 청구·해지를 할 수 있게 하라. "
            "통지 기간은 검수에 필요한 기간으로 늘려라.",
            r"remed|correct|claim|보완|청구", bars)
    # 상대방이 우리에게 청구하는 비용일 때만 본다. "전문업체 비용 및 관공서 납부비 등 실비는 갑 부담" 처럼 우리가 제3자에게
    # 직접 내는 돈까지 잡아 "을은 실비·예비비를 한도 안에서 청구할 수 있다" 를 넣으면, 없던 청구권을 상대방에게 만들어 준다
    # (2026-12-21 실측: 설계 용역계약 — 예비비 조항이 없는데 '예비비' 청구 근거를 새로 넣음).
    costs = [c for c in _sentences_with(_COSTS, text) if not _CAP.search(c)
             and _COST_CLAIM.search(c) and not _COST_THIRD.search(c)]
    if costs and not any(_CAP.search(c) for c in _sentences_with(_COSTS, text)):
        kinds = [k for k, rx in (("실비", r"실비|expense|out[- ]of[- ]pocket"), ("출장비", r"출장비|여비|travel|accommodation"),
                                 ("예비비", r"예비비|buffer|contingenc"), ("추가 비용", r"추가\s*비용"))
                 if re.search(rx, " ".join(costs), _I)] or ["추가 비용"]
        kname = "·".join(kinds)
        add("COST-CAP", f"상대방이 청구하는 {kname}에 사전 승인 한도가 없음",
            f"상대방이 청구하는 {kname}은 우리 사전 서면 승인분만, 총한도(값이 정해지지 않았으면 [ ])와 영수증 정산으로 청구하게 하라. "
            "상대방 귀책 지연·오류 수정 비용은 청구할 수 없게 하라. 계약에 없는 비용 항목(예비비 등)을 새로 만들거나, 우리가 제3자에게 "
            "직접 내는 비용을 상대방 청구 대상으로 바꾸지 마라.",
            r"\bcap|한도|not (?:to )?exceed|초과", costs)
    for m in _NET.finditer(text):
        days = next((int(g) for g in m.groups() if g), 0)
        if 0 < days < 30:
            add("PAY-TERM", f"지급기한이 {days}일로 짧아 내부 결재·해외 송금 시간이 부족함",
                f"지급기한을 정확한 청구서와 증빙을 받은 날부터 30일로 늘리고(원문 '{m.group(0)}'), 이 기한과 맞지 않는 독촉 수수료·지연 가산금 "
                "문구를 함께 정리하라.",
                r"\b(?:30|thirty)\b|30\s*일", _sentences_with(re.compile(re.escape(m.group(0)), _I), text))
            break
    norefund = _sentences_with(_NO_REFUND, text)
    if norefund:
        add("TERM-SETTLE", "중도 종료 시 이미 낸 돈을 돌려받지 못함",
            "우리 임의해지 시 수행분만 합의 예산에 비례해 정산하고 초과분은 반환하게 하라. 상대방 위반으로 해지하면 우리가 승인한 부분만 "
            "정산하고 초과분 반환, 미완성 작업물 인도와 무상 사용권, 손해배상 청구권 유지를 넣어라.",
            r"refund|반환|pro rata|비례", norefund)
    law = _LAW.search(text)
    lname = next((g for g in law.groups() if g), "") if law else ""
    if law and not _KOREA.search(lname) and not _NEUTRAL.search(text):
        add("DISPUTE", f"상대방 쪽 준거법({lname})·법원으로 분쟁을 해결하게 되어 있음",
            "준거법·분쟁 해결을 중립적인 방식(예: 싱가포르법·SIAC 중재, 중재지·언어·중재인 수 명시)이나 우리 쪽 관할로 바꾸고, "
            "한쪽만 관할을 고를 수 있는 문구를 지워라.",
            r"arbitrat|중재|Singapore|싱가포르|laws? of (?:the )?(?:Republic of )?Korea|대한민국\s*법",
            _sentences_with(re.compile(re.escape(law.group(0))), text)
            + _sentences_with(re.compile(r"\bcourts?\b|venue|jurisdiction|법원|관할", _I), text))
    if handled:
        out["ops_handled"] = sorted(set(handled))
    return gaps


def ops_followup_focus(review_focus: str, gaps: list[dict[str, str]]) -> str:
    lines = "\n".join(f"- [{g['key']}] {g['label']} → {g['ask']}" for g in gaps)
    return ((review_focus or "").rstrip() + "\n\n" if review_focus else "") + (
        "[거래 구조·운영 장치 보완 지시 — 절차 지침 뼈대·원칙 26] 앞선 검토는 조항별 쟁점은 다뤘지만, 이 거래 전체(연결 계약 "
        "맞물림, 단계별 안전장치, 우리가 지는 의무)를 볼 때 아래 항목이 계약서에 없거나 약한데 수정 문구로 다루지 않았다. "
        "이번에는 아래 항목만 쟁점으로 써라. 법령(강행법규) 범위 안에서 우리 쪽을 지키는 문구로 쓰고, action 에 우리 영향을 적는다. 각 쟁점은 계약서의 해당 문장을 "
        "`target_text` 로 그대로 복사해 고치거나(없으면 `location` 에 넣을 조·항을 적고 새 항으로), 계약서 언어로 바로 넣을 완성 문구를 쓴다. "
        "앞선 검토가 이미 고친 문장은 다시 고치지 말고, 같은 문장을 고쳐야 하면 그 쟁점과 합칠 수 있도록 같은 문장 전체를 다시 쓴다. "
        "정해지지 않은 상업 조건 값은 [ ] 로 둔다. 질문 답변과 다른 조의 쟁점은 다시 쓰지 않는다(answers·clause_sweep 은 빈 배열). "
        "각 쟁점의 `id` 에는 아래 항목 표시(예: DELAY-LD)를 그대로 쓰고, 한 항목을 여러 문장에서 고치면 같은 표시를 쓴 쟁점을 "
        "문장마다 둔다.\n"
        + lines)


def ops_issue_ids(issues: list[dict[str, Any]], gaps: list[dict[str, str]]) -> list[dict[str, Any]]:
    """보완 쟁점 번호: 항목마다 OP{n}, 한 항목의 여러 문장 수정은 OP{n}a·OP{n}b — 앞선 쟁점 번호와 겹치지 않고, 전달본에서
    한 쟁점으로 묶인다(group_for_brief)."""
    keys = [g["key"] for g in gaps]
    by_key: dict[int, list[dict[str, Any]]] = {}
    extra: list[dict[str, Any]] = []
    for it in issues:
        iid = _s(it.get("id")).upper()
        k = next((n for n, key in enumerate(keys, 1) if re.search(rf"{re.escape(key)}(?![0-9])", iid)), 0)
        (by_key.setdefault(k, []) if k else extra).append(dict(it))
    out: list[dict[str, Any]] = []
    for k in sorted(by_key):
        grp = by_key[k]
        for j, it in enumerate(grp):
            it["id"] = f"OP{k}" + ("abcdefghij"[j] if len(grp) > 1 else "")
            out.append(it)
    for j, it in enumerate(extra, 1):
        it["id"] = f"OP{len(keys) + j}"
        out.append(it)
    return out


# ── 뼈대 점검(연결·구조·의무) — 엔진이 스스로 판정한 줄을 코드가 끝까지 챙긴다 ──────────────────────────

_FRAME = ("연결", "구조", "의무")


def _rw_ids(out: dict[str, Any]) -> set[str]:
    return {_s(i.get("id")) for i in out.get("issues") or []
            if _s((i.get("rewrite") or {}).get("replacement_text")).strip()}


def frame_rows(out: dict[str, Any]) -> list[dict[str, Any]]:
    """checklist 의 "연결 | 항목 | 상태 | 쟁점id" 줄."""
    rows = []
    for r in out.get("checklist") or []:
        if isinstance(r, dict):
            parts = [_s(r.get("type")), _s(r.get("item")), _s(r.get("status")), ",".join(r.get("issue_ids") or [])]
        else:
            parts = [x.strip() for x in _s(r).split("|")] + ["", "", "", ""]
        typ = re.sub(r"\s+", "", parts[0])
        if typ not in _FRAME:
            continue
        ids = [x.strip() for x in re.split(r"[,\s]+", parts[3]) if x.strip()]
        rows.append({"type": typ, "item": parts[1].strip(), "status": re.sub(r"\s+", "", parts[2]), "ids": ids})
    return rows


def structure_gaps(out: dict[str, Any], handled: list[str]) -> list[dict[str, str]]:
    """엔진이 '없음·불충분'(연결·구조) 또는 '한정·삭제'(의무)로 판정하고도 고치는 문구를 달지 않은 줄(2026-12-18 실측: 전대차에서
    원임대차 종료 연동·우리 양수 보장 의무를 놓침). 판정만 하고 문구가 없으면 다시 맡긴다."""
    have = _rw_ids(out)
    gaps: list[dict[str, str]] = []
    for r in frame_rows(out):
        need = ("한정" in r["status"] or "삭제" in r["status"]) if r["type"] == "의무" \
            else ("없음" in r["status"] or "불충분" in r["status"]) and "해당" not in r["status"]
        if not need or not r["item"]:
            continue
        done = [i for i in r["ids"] if i in have]
        if done:
            handled += done
            continue
        ask = {"연결": "원계약과 맞물리도록 이 계약에 장치를 넣어라(원계약이 끝나면 이 계약도 끝남, 원계약 비용 변동 반영, 같은 의무 범위 등). "
                       "없으면 그 주제 조에 항을 신설한다.",
               "구조": "이 안전장치를 넣거나 보강하는 문구를 써라(법령 범위 안에서).",
               "의무": f"우리가 지는 이 의무를 {'삭제' if '삭제' in r['status'] else '한정'}하는 문구로 고쳐라 — 보장은 우선 협의로, "
                       "확정 의무는 노력 의무로, 원계약·우리 통제 범위 밖의 약속은 삭제."}[r["type"]]
        gaps.append({"key": f"FR{len(gaps) + 1:02d}", "label": f"{r['type']} — {r['item']}", "ask": ask})
    return gaps


#: 이 계약이 다른 계약(원임대차·원도급·기본계약 등)에 물려 있다는 표시
_UPSTREAM = re.compile(r"원\s*임대차|원\s*도급|원\s*계약|모\s*계약|소유자와의\s*임대차|부동산\s*소유자|임대인의\s*동의|"
                       r"head\s+lease|superior\s+lease|prime\s+contract|main\s+contract", _I)
#: 이 계약 자체가 하위 계약인가 — 당사자 정의어로 본다(일반 임대차의 "임대인 동의 없이 전대 금지" 는 해당 없음)
_SUB_DEAL = re.compile(r"전대인|전차인|하수급인|재수탁자|sub-?less(?:or|ee)|subcontractor|sub-?licensee", _I)
_END_LINK = re.compile(r"(?:원\s*임대차|원\s*도급|원\s*계약|임대차\s*계약|head\s+lease|prime\s+contract|main\s+contract)"
                       r"[^.\n]{0,80}(?:종료|해지|해제|만료|소멸|terminat|expir)[^.\n]{0,120}"
                       r"(?:본\s*계약|이\s*계약|전대차|this\s+(?:agreement|contract|sub))[^.\n]{0,40}(?:종료|해지|소멸|끝|terminat)", _I)
_PROMISE = re.compile(r"보장한다|보장하여야|우선권을\s*부여|우선권을\s*준다|보증한다|책임진다|손실을\s*보전|"
                      r"\bguarantee[sd]?\b|\bshall\s+ensure\b|\bundertakes?\s+to\b", _I)
_BAN = re.compile(r"(?:양도|전전대|전대|재위탁|재하도급|하도급|담보로\s*제공)[^.\n]{0,40}(?:할\s*수\s*없|하여서는\s*아니|하지\s*못한|(?:을|를|는)\s*금지|금지(?:한다|하며|된다|되며|되어))", _I)
_ADVANCE = re.compile(r"(?:납부|지급|대납|부담)하고[^.\n]{0,40}청구", _I)
_DEADLINE = re.compile(r"\d+\s*(?:일|영업일|days?)\s*(?:이내|안에|내|within)|within\s+\d+|즉시\s*(?:지급|상환|반환)", _I)


def _our_names(out: dict[str, Any], text: str, short: bool = False) -> list[str]:
    """우리 호칭. short=True 면 "갑"·"을" 같은 한 글자 호칭도(주어 판정 정규식 subject_rx 로만 쓴다 — 낱말 포함 검사에 쓰면
    조사 '을' 이 모두 걸린다)."""
    from runtime.review.direction_gate import resolve_party_label

    o = _s((out.get("our_party") or {}).get("label"))
    names = {x for x in (o, resolve_party_label(o, text)) if x}
    names |= {re.sub(r"\s*[(（].*$", "", n).strip(" “”\"'") for n in list(names)}
    return [n for n in names if n and (short or len(n) >= 2)]


def subject_rx(names: list[str]) -> re.Pattern[str] | None:
    """그 호칭이 주어로 쓰였는가 — “을”은 / 을은 / 전대인이 (한 글자 호칭은 앞뒤가 한글이 아니어야)."""
    alts = [rf"(?<![가-힣])[“\"'‘]?{re.escape(n)}[”\"'’]?\s*(?:은|는|이|가|측은|측이)(?![가-힣])" if len(n) == 1
            else rf"{re.escape(n)}[”\"'’]?\s*(?:은|는|이|가|측은|측이)\b" for n in names if n]
    return re.compile("|".join(alts)) if alts else None


def _touched(out: dict[str, Any], sentence: str, still: re.Pattern[str] | None = None) -> str:
    """그 문장을 고치는 엔진 수정이 있으면 쟁점 id. still: 수정 문구에 이 표현이 그대로 남아 있으면 고친 것으로 보지 않는다
    (2026-12-18 실측: "우선권을 부여한다" 문장의 조항 번호만 고치고 우리 약속은 그대로 둔 수정을 '다룸' 으로 셈)."""
    k = _key(sentence)
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        tk = _key(rw.get("target_text"))
        repl = _s(rw.get("replacement_text"))
        if repl.strip() and tk and len(tk) >= 8 and (tk[:30] in k or k[:30] in tk):
            # 약속 표현을 바꿀 문장에 넣지 않았거나(번호만 고침) 수정 문구에 그대로 남겼으면 약속은 다루지 않은 것이다
            if still is not None and (still.search(repl) or not still.search(_s(rw.get("target_text")))):
                continue
            return _s(it.get("id")) or "?"
    return ""


def linked_and_promise_gaps(out: dict[str, Any], text: str, handled: list[str]) -> list[dict[str, str]]:
    """모든 계약의 안전망 — 엔진이 뼈대 줄을 빠뜨려도 코드가 본다.
    · 연결 계약에 물린 하위 계약인데 원계약이 끝날 때 이 계약도 끝나는 장치가 없음
    · 우리가 주어인 '보장·우선권·보증' 약속(원계약·통제 범위를 넘는지)
    · 우리가 대신 낸 비용을 상대방에게 청구하는데 상환 기한이 없음"""
    gaps: list[dict[str, str]] = []
    ours = _our_names(out, text)
    o_rx = subject_rx(_our_names(out, text, short=True))
    if _UPSTREAM.search(text) and _SUB_DEAL.search(text[:1500]) \
            and not _END_LINK.search(text):
        if any(_END_LINK.search(_s((i.get("rewrite") or {}).get("replacement_text"))) for i in out.get("issues") or []):
            handled += [_s(i.get("id")) for i in out.get("issues") or []
                        if _END_LINK.search(_s((i.get("rewrite") or {}).get("replacement_text")))]
        else:
            gaps.append({"key": "LINK-END", "label": "연결 계약 — 원계약이 중도에 끝나도 이 계약은 계속됨",
                         "ask": "원계약이 기간 만료 전에 해지·기타 사유로 끝나면 이 계약도 함께 끝나게 하고, 그때 서로 손해배상을 "
                                "청구하지 않거나 원계약 종료에 귀책이 있는 쪽이 부담하게 하는 항을 계약기간 조에 신설하라."})
    for sent in _sentences_with(_PROMISE, text):
        # 우리가 주어(…인은/는/이/가 … 보장한다)인 약속만 — 상대방이 우리에게 하는 보증은 우리에게 유리하다
        if not (o_rx and o_rx.search(sent)):
            continue
        hid = _touched(out, sent, _PROMISE)
        if hid:
            handled.append(hid)
            continue
        sent = re.sub(r"\[\s*페이지\s*\d+\s*\]", " ", sent)
        sent = re.sub(r"\s+", " ", sent)
        gaps.append({"key": f"OUR{len([g for g in gaps if g['key'].startswith('OUR')]) + 1}",
                     "label": f"우리 약속 — {sent.strip()[:70]}",
                     "ask": "우리가 지는 이 약속이 꼭 필요한지, 원계약·우리 통제 범위 안인지 판단해 한정하거나 삭제하는 문구를 써라 "
                            "(보장 → 우선 협의·별도 합의, 확정 의무 → 노력 의무). 유지가 맞으면 그 이유를 쟁점 action 에 적는다."})
    # 상대방의 양도·전전대·재위탁 금지는 있는데 위반을 해지 사유로 두지 않음(2026-12-18 실측: 전대차 제12조 무단 전전대)
    o_rx = subject_rx(_our_names(out, text, short=True))
    ban = [x for x in _sentences_with(_BAN, text) if not (o_rx and o_rx.search(x))]
    if ban:
        term = " ".join(_sentences_with(re.compile(r"해지|해제|terminat", _I), text))
        # 해지 조의 호("2. 을이 갑의 승낙없이 … 양도, 하도급한 경우")에는 '해지' 낱말이 없다 — 해지·해제 조 전체를 함께 본다
        for hm in re.finditer(r"(?m)^\s*제\s*\d+\s*조[^\n]*(?:해지|해제)[^\n]*", text):
            nx = re.search(r"(?m)^\s*제\s*\d+\s*조", text[hm.end():])
            term += " " + text[hm.start(): hm.end() + (nx.start() if nx else len(text) - hm.end())]
        # 금지 조항의 조 번호 — 그 문장 안, 없으면 바로 앞 조 머리글
        arts = set()
        for b in ban:
            m = re.search(r"제\s*(\d+)\s*조", b) or (list(re.finditer(r"(?m)^\s*제\s*(\d+)\s*조", text[:max(0, text.find(b.strip()[:20]))])) or [None])[-1]
            if m:
                arts.add(m.group(1))
        # "채무변제를 목적으로 하는 재산양도"(도산 사유) 같은 낱말 일치는 금지 위반 해지가 아니다
        # "상대방의 승낙없이 … 양도, 하도급한 경우" 도 이미 해지 사유다 — '승낙' 을 몰라 같은 사유의 호를 또 넣었다(2026-12-21 실측)
        covered = re.search(r"(?:무단|(?:승인|동의|승낙)\s*(?:을\s*받지\s*)?(?:없이|않고))[^.\n]{0,40}(?:양도|전전대|전대|재위탁|하도급)|"
                            r"(?:양도|전전대|재위탁|하도급)\s*(?:한|하거나|하는)\s*경우|"
                            r"(?:양도|전전대|재위탁|하도급)[^.\n]{0,20}(?:금지|위반)|assign\w*\s+without|without\s+\w+\s+consent", term, _I) \
            or any(re.search(rf"제\s*{a}\s*조", term) for a in arts)
        fixed = any(re.search(r"해지", _s((i.get("rewrite") or {}).get("replacement_text")))
                    and re.search(r"양도|전전대|재위탁|하도급|제\s*(?:" + "|".join(arts or {"0"}) + r")\s*조",
                                  _s((i.get("rewrite") or {}).get("replacement_text"))) for i in out.get("issues") or [])
        if not covered and not fixed:
            gaps.append({"key": "BAN-TERM", "label": "상대방의 무단 양도·전전대·재위탁 금지 위반이 해지 사유에 없음",
                         "ask": "상대방이 금지 조항(무단 양도·전전대·재위탁 등)을 위반하면 우리가 서면 통지로 즉시 해지할 수 있게 "
                                "해지 사유 조에 호를 더하라(기존 호 번호는 바꾸지 말고 마지막 호 뒤에)."})
    for sent in _sentences_with(_ADVANCE, text):
        if o_rx and o_rx.search(sent) and not _DEADLINE.search(sent):
            hid = _touched(out, sent)
            if hid:
                handled.append(hid)
                continue
            gaps.append({"key": "REPAY", "label": "우리가 대신 낸 비용의 상환 기한이 없음",
                         "ask": "우리가 대신 낸 비용을 청구하면 상대방이 청구일부터 [7]일 이내에 지급하고, 늦으면 지연이자 조항을 "
                                "적용하게 하는 문구로 그 문장을 고쳐라."})
            break
    return gaps


# ── 대행·중개 구조 — 우리가 돈을 내는 상대방과 실제 이행자가 다르다 ─────────────────────────────────────
#: 상대방이 제3자(아티스트·출연자·제작사·하수급인 등)와 맺는 하위 계약을 이 계약이 정의하거나 예정한다
#: 하위 계약 정의("“모델 계약”이란 … 체결하는 계약") — 계약서 자신의 정의("“본 계약”이라 한다)을 체결")는 아니다(2026-12-21 영상 제작
#: 계약 실측: 그 정의를 하위 계약으로 읽어 대행 구조 장치(확약서·직접 지급)가 붙었다)
_DOWNSTREAM_DEF = re.compile(r"“(?!\s*(?:본|이|당해)\s*계약)[^”]{1,20}계약”\s*(?:이란|이라\s*함은|은|이라\s*한다)[^.\n]{0,160}(?:체결|맺)", _I)
_PERFORMER = re.compile(r"아티스트|출연자|출연진|모델|인플루언서|크리에이터|가수|배우|연예인|실연자|소속사|매니지먼트|에이전시|"
                        r"talent|artist|influencer|performer", _I)
_ADVANCE_PAY = re.compile(r"선금|선급금|착수금|계약금|advance\s+payment|upfront|down\s*payment", _I)


def _repl_has(out: dict[str, Any], *rxs: str) -> str:
    """수정 문구 하나에 모든 표현이 함께 든 쟁점 id."""
    for it in out.get("issues") or []:
        r = _s((it.get("rewrite") or {}).get("replacement_text"))
        if r.strip() and all(re.search(x, r, _I) for x in rxs):
            return _s(it.get("id")) or "?"
    return ""


def is_agency_structure(text: str) -> bool:
    """우리가 돈을 내는 상대방이 직접 이행하지 않고 제3자(아티스트 등)에게 이행시키는 구조 — 하위 계약 정의가 있거나
    이행자 낱말이 본문에 여러 번 나온다."""
    t = _s(text)
    return bool(_DOWNSTREAM_DEF.search(t)) or len(_PERFORMER.findall(t)) >= 5


def we_contract_performers(out: dict[str, Any], text: str) -> bool:
    """출연자·아티스트 계약을 우리가 직접 맺는 구조("모델 계약은 “일룸”이 출연자 측과 직접 체결한다") — 상대방은 제작만 하므로
    대행 구조 장치(이행자 확약서·하위 대가 직접 지급)를 붙이지 않는다(2026-12-21 영상 제작 계약: 법무 검토자는 넣지 않음)."""
    for n in _our_names(out, text, short=True):
        if re.search(rf"(?:모델|출연|아티스트|인플루언서)[^.\n]{{0,15}}계약은\s*[“\"']?{re.escape(n)}[”\"']?\s*(?:이|가)?[^.\n]{{0,30}}직접\s*체결", text):
            return True
    return False


def agency_gaps(out: dict[str, Any], text: str, handled: list[str]) -> list[dict[str, str]]:
    """대행 구조에서 사내변호사가 반드시 두는 장치(2026-12-18 실측: 마케팅 대행사를 통한 아티스트 협업 계약 — 법무팀은 이행자 직접
    확약서·선금 선행조건·하위 대가 직접 지급을 넣었고 엔진은 놓치거나 한 문장으로 끝냈다). 엔진 문구에 없을 때만 다시 맡긴다."""
    if not is_agency_structure(text) or not we_pay(out, text) or we_contract_performers(out, text):
        return []
    # 비례: 소액 게시형 광고(크리에이터 몇 팀, 수백만 원)에는 별지 확약서·선금 선행 서류를 붙이지 않는다 — 크리에이터 교체 동의와
    # 동일 책임(IF-CHANGE)으로 다룬다(2026-12-23 숏폼 계약 630만원: 엔진은 10개 항 확약서와 경쟁 제한을 넣었고 법무팀은 넣지 않음)
    from runtime.review.checklists.influencer import SMALL_DEAL_WON, contract_amount, is_posting_deal

    _amt = contract_amount(text)
    small = is_posting_deal(text) and 0 < _amt < SMALL_DEAL_WON
    gaps: list[dict[str, str]] = []

    def need(key: str, label: str, ask: str, *rxs: str) -> None:
        hid = _repl_has(out, *rxs)
        if hid:
            handled.append(hid)
        else:
            gaps.append({"key": key, "label": label, "ask": ask})

    if not small:
      need("AG-UNDERTAKE", "대행 구조 — 실제 이행자가 우리에게 직접 의무를 지는 장치(확약서)가 없음",
         "실제 이행자(구성원 전원)와 그 소속사가 우리에게 직접 의무를 지는 확약서를 계약서 끝에 '[별지] … 확약서' 서식 전문으로 "
         "신설하고(rewrite 하나: target_text 는 빈 문자열, location 은 '계약서 끝(서명란 뒤) [별지] 신설', replacement_text 는 "
         "'[별지] … 확약서' 제목·수신·확약 문장·번호 항목·날짜·서명란까지 서식 전문), 본문에는 상대방이 하위 계약 체결과 동시에 그 확약서를 제출할 의무와, 이행자가 확약서에 따라 우리에게 직접 의무를 "
         "지되 상대방의 의무·책임은 줄지 않는다는 문장을 둔다. 확약서에는 이용 동의(이 계약의 이용 범위), 핵심 이행 의무, 진술·보장"
         "(권한, 전속계약 등 지위의 존속 기간, 진행 중인 분쟁·수사 없음, 제3자 계약과 저촉 없음), 경쟁 제한, 사유 발생 시 통지, "
         "상대방과의 정산 분쟁을 이유로 이행·이용을 제한하지 않음, 비밀유지, 위반 시 상대방과 연대 배상, 관할을 넣는다. "
         "결론·outside_actions 에는 가능하면 이행자(또는 소속사)와 직접 계약하는 방안을 먼저 제안한다고 적는다. "
         "위약벌은 넣지 않는다.",
         r"확약", r"^\s*\[?\s*별\s*지")   # 본문의 "별지 서식에 따라" 만으로는 서식이 생기지 않는다 — 별지 전문이 있어야 한다
    if _ADVANCE_PAY.search(text) and not small:
        need("AG-PRECOND", "대행 구조 — 선금을 이행자 확보 서류 없이 지급함",
             "선금 지급 조건 칸(또는 문장)을 고쳐, 하위 계약 사본·이행자 확약서·선급금 보증증권을 모두 제출받고 세금계산서를 받은 뒤에 "
             "지급하게 하라. 사업부가 '선금 전에는 확인할 수 없다' 고 했어도 안전장치를 지급 뒤로 미루지 말고, 서류를 낼 확정 기한"
             "([ ]년 [ ]월 [ ]일)과 그때까지 못 내면 우리가 해지하고 받은 돈 전액을 돌려받는 문장을 함께 둔다.",
             r"선금|선급금|착수금|계약금|지급", r"사본|확약|보증", r"제출(?:받|한\s*뒤|한\s*후|하여야|한\s*때)|모두\s*제출")
    need("AG-PAYDOWN", "대행 구조 — 상대방이 이행자에게 대가를 안 주면 이행·이용이 막힐 수 있음",
         "상대방이 하위 계약에 따른 대가를 기한 안에 지급하고 우리가 요청하면 증빙을 내게 하고, 미지급으로 이행자 측이 이행·이용을 "
         "제한하거나 제한할 우려가 있으면 우리가 그 대가를 이행자 측에 직접 지급하고 그 금액을 미지급 대금에서 공제하거나 상대방에게 "
         "청구할 수 있게 하는 항을 계약금액(또는 대금 지급) 조에 신설하라.",
         r"직접\s*지급", r"공제|청구")
    return gaps


_VERB_FIX = re.compile(r"정정|바로잡|고친다|고치고|고쳐|수정한다|수정하고|바꾼다|바꾸고|삭제한다|삭제하고|신설한다|신설하고|넣는다")


def _article_at(text: str, target: str) -> str:
    """원문에서 그 문장이 들어 있는 조 번호."""
    k = _s(target).strip()[:40]
    pos = text.find(k) if k else -1
    if pos < 0:
        return ""
    heads = list(re.finditer(r"(?m)^\s*제\s*(\d+)\s*조", text[:pos]))
    return heads[-1].group(1) if heads else ""


def promised_edit_gaps(out: dict[str, Any], text: str) -> list[dict[str, str]]:
    """쟁점이 "제14조 ②의 인용을 제15조로 정정한다" 처럼 고친다고 한 조에 수정 문구가 하나도 없으면(2026-12-18 실측) 문구를 받는다."""
    fixed = {_article_at(text, _s((i.get("rewrite") or {}).get("target_text"))) for i in out.get("issues") or []
             if _s((i.get("rewrite") or {}).get("replacement_text")).strip()}
    fixed |= {m.group(1) for i in out.get("issues") or [] if _s((i.get("rewrite") or {}).get("replacement_text")).strip()
              and not _s((i.get("rewrite") or {}).get("target_text")).strip()
              for m in [re.search(r"제\s*(\d+)\s*조", _s((i.get("rewrite") or {}).get("location")))] if m}
    gaps: list[dict[str, str]] = []
    for it in out.get("issues") or []:
        if _s(it.get("risk")) == "LOW" or _s(it.get("action_type")) not in ("필수수정", "권장수정"):
            continue
        main = re.split(r"실익\s*[:：]|우리\s*영향\s*[:：]", _s(it.get("action")))[0]
        promised = set()
        for sent in re.split(r"(?<=[.다])\s+", main):
            if _VERB_FIX.search(sent):
                promised |= set(re.findall(r"제\s*(\d+)\s*조", sent))
        missing = sorted(a for a in promised - fixed if a and re.search(rf"(?m)^\s*제\s*{a}\s*조", text))
        if missing:
            gaps.append({"key": f"PR{len(gaps) + 1:02d}",
                         "label": f"쟁점 {_s(it.get('id'))} 이 고친다고 한 {', '.join('제' + a + '조' for a in missing)} 에 수정 문구가 없음",
                         "ask": f"쟁점 {_s(it.get('id'))}({_s(it.get('title'))[:40]})의 조치대로 "
                                f"{', '.join('제' + a + '조' for a in missing)} 의 해당 문장을 고치는 문구를 써라."})
    return gaps


# ── 우선순위 ─────────────────────────────────────────────────────────────────────

_P1 = re.compile(r"대금|지급|청구|검수|승인|정산|환불|반환|책임|배상|면책|한도|상한|지식재산|저작권|소유|귀속|이용|사용권|해지|종료|"
                 r"납기|납품|지체|지연|비밀|홍보|경업|경쟁|침해|보증|당사자|법인|"
                 r"pay|invoice|accept|liab|indemn|cap|intellectual|copyright|own|licen|terminat|deliver|delay|confiden|infring", _I)


def _base(iid: str) -> str:
    """같은 쟁점의 나뉜 수정("I-06a"·"I-06b") — 한 쟁점으로 센다."""
    return re.sub(r"(?<=\d)[a-z]$", "", _s(iid))


_RX_PARTY_FIX = re.compile(r"당사자|법인|legal entity|party name", _I)


def _always(iid: str, requested: set[str], title: str = "") -> bool:
    """분량과 관계없이 남기는 쟁점: 사업부 요청과 연결된 것(나뉜 수정 포함), 체결 전 필수 정정(당사자·별첨),
    거래 운영 장치 보완(원칙 26 — 실무에서 실제로 다투는 지점이라 검토 지시로 반드시 다룬다)."""
    return (_base(iid) in requested or iid in requested or iid.startswith(("ENT-", "ATT-", "ANS-", "OP"))
            or bool(_RX_PARTY_FIX.search(title)))


def _score(it: dict[str, Any], requested: set[str]) -> int:
    """실무상 실제로 문제될 순서 — 돈·권리·일정의 HIGH > 그 밖의 HIGH > 돈·권리·일정의 MEDIUM > 그 밖."""
    head = " ".join(_s(it.get(k)) for k in ("title", "clause_title"))
    risk = _s(it.get("risk"))
    if _always(_s(it.get("id")), requested, head):
        return 100
    p1 = bool(_P1.search(head))
    if risk == "HIGH" and p1:
        return 80
    if risk == "HIGH":
        return 60
    if p1:
        return 50
    return 30


MAX_AFFILIATE_ITEMS = 5
_AFFILIATE = re.compile(r"계열사|계열\s*회사|관계\s*회사|그룹사|같은\s*그룹|affiliate", _I)


def is_affiliate_deal(*texts: str) -> bool:
    """사업부가 계열사·관계회사 거래라고 한 계약 — 분쟁 가능성이 낮아 수정 요구를 적게(원칙 27, 2026-12-18 실측: 계열사 전대차 17건)."""
    return any(_AFFILIATE.search(_s(t)) for t in texts)


def prioritize(out: dict[str, Any], affiliate: bool = False) -> dict[str, Any]:
    """사내변호사의 선별(2026-12-17 지시: "사업부 요청은 반드시, 나머지는 실무상 실제로 문제될 것만").

    - 사업부 요청과 연결된 쟁점(나뉜 수정 포함)·당사자 정정·운영 장치 보완은 항상 남긴다.
    - 그 밖의 협상 요구(HIGH·MEDIUM 의 필수·권장수정)는 쟁점 단위(나뉜 수정은 하나)로 실무 순위를 매겨, 전체가
      MAX_NEGOTIATION_ITEMS 쟁점을 넘으면 낮은 것부터 '기타 정리'(LOW)로 내린다 — 변경추적본에는 남는다.
    - 엔진이 처음부터 LOW 로 본 정리 항목은 MAX_MINOR_ITEMS 건까지만 보내고 나머지는 뺀다(법무 기록 triage).
    - 확인 질문은 서명 전에 꼭 필요한 MAX_CONFIRM_QUESTIONS 개.
    """
    issues = [dict(it) for it in out.get("issues") or []]
    # 사업부의 구체 요청에 답한 쟁점만 — "체결해도 되는가" 같은 포괄 질문의 답은 쟁점을 거의 다 가리켜, 모두 분량 제한에서 빠졌다
    # (2026-12-18 실측: 계열사 전대차 15건). 한 답이 4건 이상을 가리키면 포괄 답으로 보고 보호하지 않는다.
    requested = {_s(i) for a in out.get("answers") or [] if isinstance(a, dict) and len(a.get("issue_ids") or []) <= 3
                 for i in a.get("issue_ids") or []}
    # 조를 콕 집은 요청("아티스트 계약 구조(제7조·제12조)")은 건수와 관계없이 그 조의 쟁점을 남긴다(2026-12-18 실측: 답이 5건을
    # 가리켜 포괄 답으로 보는 바람에 사업부가 요청한 제12조 품위 유지 쟁점이 '기타 정리(낮음)' 로 접힘)
    by_id = {_s(it.get("id")): it for it in issues}
    for a in out.get("answers") or []:
        if not isinstance(a, dict):
            continue
        arts = set(re.findall(r"제\s*(\d+)\s*조", _s(a.get("question"))))
        if not arts:
            continue
        for i in a.get("issue_ids") or []:
            it = by_id.get(_s(i)) or {}
            where = " ".join(_s(x) for x in (it.get("clause_path"), (it.get("rewrite") or {}).get("location")))
            if set(re.findall(r"제\s*(\d+)\s*조", where)) & arts:
                requested.add(_s(i))
    requested |= {_base(i) for i in requested}
    # 엔진이 스스로 넣은 운영 장치(납기 확정·지체상금 등) — 보완 호출 대신 이것으로 다뤘으니 같은 대접으로 남긴다
    requested |= {_s(i) for i in out.get("ops_handled") or []}
    frame = {_s(i) for i in out.get("frame_handled") or []}
    orig_low = {id(it) for it in issues if _s(it.get("risk")) == "LOW"}

    def negotiable(it: dict[str, Any]) -> bool:
        return _s(it.get("risk")) in ("HIGH", "MEDIUM") and _s(it.get("action_type")) in ("필수수정", "권장수정")

    groups: dict[str, list[dict[str, Any]]] = {}
    for it in issues:
        if negotiable(it):
            groups.setdefault(_base(_s(it.get("id"))), []).append(it)
    fixed = [g for g in groups if any(_always(_s(it.get("id")), requested, _s(it.get("title"))) for it in groups[g])]
    rest = [g for g in groups if g not in fixed]
    # 뼈대 점검(연결·구조·의무)으로 다룬 쟁점은 같은 등급 안에서 먼저 남긴다
    rest.sort(key=lambda g: -max(_score(it, requested) + (15 if _s(it.get("id")) in frame else 0) for it in groups[g]))
    room = max(0, (MAX_AFFILIATE_ITEMS if affiliate else MAX_NEGOTIATION_ITEMS) - len(fixed))
    demoted: list[str] = []
    for g in rest[room:]:
        for it in groups[g]:
            it["risk"] = "LOW"
            demoted.append(_s(it.get("id")))
    # 남는 본문 수정이 "별지 서식" 을 가리키면 그 별지 전문도 함께 남긴다 — 낮음으로 내리면 신설 서식이 변경추적본에 들어가지 않아
    # 본문이 없는 별지를 가리키게 된다(2026-12-18 실측: 확약서 별지가 분량 제한에 걸려 빠짐)
    kept_txt = " ".join(_s((it.get("rewrite") or {}).get("replacement_text")) for it in issues
                        if _s(it.get("risk")) in ("HIGH", "MEDIUM") and not re.match(r"\s*\[?\s*별\s*지", _s((it.get("rewrite") or {}).get("replacement_text"))))
    if re.search(r"별\s*지", kept_txt):
        for it in issues:
            if re.match(r"\s*\[?\s*별\s*지", _s((it.get("rewrite") or {}).get("replacement_text"))) and _s(it.get("risk")) == "LOW":
                it["risk"] = "MEDIUM"
                orig_low.discard(id(it))
                if _s(it.get("id")) in demoted:
                    demoted.remove(_s(it.get("id")))
    # 엔진이 처음부터 정리 수준으로 본 항목은 몇 건만 — 실익이 작은 수정을 상대방에게 줄줄이 보내지 않는다
    minor = [it for it in issues if id(it) in orig_low and _s(it.get("action_type")) in ("필수수정", "권장수정")
             and not _always(_s(it.get("id")), requested, _s(it.get("title")))]
    if affiliate:
        # 계열사 거래에 보증금·담보 같은 새 채권 확보 요구는 보내지 않는다 — 사업부 결정·수용 가능한 위험으로 둔 것도 정리 대상에서 뺀다
        issues = [it for it in issues if not (_s(it.get("action_type")) in ("사업부 결정", "수용 가능한 위험")
                                              and re.search(r"보증금|담보|보증보험", _s(it.get("title"))))]
    drop = {id(it) for it in minor[MAX_MINOR_ITEMS:]}
    dropped = [_s(it.get("id")) for it in issues if id(it) in drop]
    issues = [it for it in issues if id(it) not in drop]
    qs = [q for q in out.get("confirm_questions") or [] if _s(q).strip()]
    res = {**out, "issues": issues, "confirm_questions": qs[:MAX_CONFIRM_QUESTIONS]}
    if demoted or dropped or len(qs) > MAX_CONFIRM_QUESTIONS:
        res["triage"] = {"demoted_to_low": demoted, "dropped_minor": dropped,
                         "questions_dropped": qs[MAX_CONFIRM_QUESTIONS:]}
    return res


def group_for_brief(clause_results: list[dict[str, Any]]) -> list[str]:
    """한 쟁점을 여러 문장에서 고친 수정("I-08a"·"I-08b"·"I-08c")은 사업팀 전달본에서 한 쟁점으로 묶는다 — 쟁점 수가 문장 수만큼
    늘어 26건처럼 보이던 문제(2026-12-17 실측). 대표 항목 아래 수정 문구로 함께 싣고(translation_ids / brief_merge_into),
    변경추적본에는 각 수정이 그대로 들어간다. 협상 대상(HIGH·MEDIUM)끼리만 묶고, 기타 정리(LOW)는 한 줄씩 둔다."""
    rank = {"HIGH": 0, "MEDIUM": 1}
    groups: dict[str, list[dict[str, Any]]] = {}
    for cr in clause_results:
        if not isinstance(cr, dict) or _s(cr.get("risk_tier")) not in rank or cr.get("brief_merge_into"):
            continue
        cid = _s(cr.get("clause_id"))
        # "I-01"·"I-01b" 처럼 첫 항목에 글자가 없는 나뉜 수정도 같은 쟁점이다(2026-12-18 실측)
        groups.setdefault(_base(cid), []).append(cr)
    merged: list[str] = []
    for base, crs in groups.items():
        if len(crs) < 2:
            continue
        crs.sort(key=lambda c: (rank[_s(c.get("risk_tier"))], _s(c.get("clause_id"))))
        main, subs = crs[0], crs[1:]
        titles = list(dict.fromkeys(_s(c.get("issue_title")).strip() for c in crs if _s(c.get("issue_title")).strip()))
        if len(titles) > 1:
            main["issue_title"] = " · ".join(titles[:3]) + (f" 외 {len(titles) - 3}건" if len(titles) > 3 else "")
        main["translation_ids"] = list(dict.fromkeys([*(main.get("translation_ids") or []),
                                                      *(_s(c.get("clause_id")) for c in subs)]))
        for c in subs:
            c["brief_merge_into"] = _s(main.get("clause_id"))
        merged.append(f"{base}: {_s(main.get('clause_id'))} ← {', '.join(_s(c.get('clause_id')) for c in subs)}")
    merged += _merge_ops_into_engine(clause_results)
    return merged


#: 운영 장치 보완(OP)과 엔진 쟁점이 같은 주제인지 — 대금 청구·납기·지체·비용·분쟁 해결
_TOPICS = [r"대금|invoice|청구서|청구\s*일정|착수금|중도금|잔금|지급\s*기한",
           r"납기|납품일|delivery date|착수일",
           r"지체\s*상금|지연\s*배상|liquidated",
           r"실비|expense|예비비|buffer|비용\s*한도",
           r"준거법|관할|중재|법원|분쟁|governing law|jurisdiction|arbitration"]


def _topics(text: str) -> set[int]:
    return {n for n, rx in enumerate(_TOPICS) if re.search(rx, text, _I)}


def _articles(path: str) -> set[str]:
    """'제8조 8.1'·'제12.1항, 제12.2항' → {'8'}·{'12'} — 표지·일정표('1페이지'·'1회차')는 조로 보지 않는다."""
    return {m.group(1) or m.group(2) for m in re.finditer(r"제\s*(\d{1,2})\s*(?:조|\.\d)|(?<![\d.])(\d{1,2})\.\d", _s(path))}


def _merge_ops_into_engine(clause_results: list[dict[str, Any]]) -> list[str]:
    """보완 호출(OP)이 엔진이 이미 짚은 쟁점과 같은 조·같은 주제를 다시 다루면 전달본에서 한 쟁점으로 묶는다(2026-12-18 실측:
    대금 청구 I-09 ↔ OP1, 관할 I-10 ↔ OP5 가 두 번씩 실렸다). 수정 문구는 모두 대표 항목 아래 그대로 싣고 변경추적본도 그대로다 —
    내용은 지우지 않는다. 대표는 위험도가 높은 쪽(같으면 엔진 쟁점)."""
    rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    by_id = {_s(c.get("clause_id")): c for c in clause_results if isinstance(c, dict)}
    live = [c for c in by_id.values() if _s(c.get("risk_tier")) in rank and not c.get("brief_merge_into")]
    ops = [c for c in live if _s(c.get("clause_id")).startswith("OP")]
    engine = [c for c in live if re.match(r"(?:I|R|S)-?\d", _s(c.get("clause_id")))]
    done: list[str] = []
    for om in ops:
        members = [om] + [by_id[i] for i in om.get("translation_ids") or [] if i in by_id]
        text = " ".join(_s(m.get(k)) for m in members for k in ("issue_title", "clause_title", "display_path"))
        arts = set().union(*(_articles(_s(m.get("display_path"))) for m in members))
        tops = _topics(text)
        cands = [e for e in engine if not e.get("brief_merge_into")
                 and tops & _topics(_s(e.get("issue_title")) + " " + _s(e.get("clause_title")))
                 and arts & _articles(_s(e.get("display_path")))]
        if not cands:
            continue
        eng = min(cands, key=lambda e: rank[_s(e.get("risk_tier"))])
        main, sub_members = ((eng, members) if rank[_s(eng.get("risk_tier"))] <= rank[_s(om.get("risk_tier"))]
                             else (om, [eng]))
        mid = _s(main.get("clause_id"))
        for m in sub_members:
            m["brief_merge_into"] = mid
            m.pop("translation_ids", None) if m is not main else None
        if main is om:
            for m in members[1:]:
                m["brief_merge_into"] = mid
        main["translation_ids"] = list(dict.fromkeys([*(main.get("translation_ids") or []),
                                                      *(_s(m.get("clause_id")) for m in sub_members if m is not main)]))
        sub_title = _s((om if main is eng else eng).get("issue_title")).split(" · ")[0].strip()
        if sub_title and sub_title not in _s(main.get("issue_title")):
            main["issue_title"] = f"{_s(main.get('issue_title'))} · {sub_title}"
        done.append(f"{mid} ← {', '.join(_s(m.get('clause_id')) for m in sub_members if m is not main)}")
    return done
