"""수정안 방향 게이트 — 우리 측 권리를 줄이거나 의무를 늘리는 수정 문구를 생성 단계에서 차단한다(범용).

2026-11-27 실측: 구매자(우리)가 불량 수량을 잔금에서 공제하는 계약에 "공제/상계는 당사자 간 사전 서면합의가 있는
경우에 한한다", "갑은 정산서 및 증빙을 제공하고, 을은 이의제기할 수 있다" 를 추가하라는 수정안이 나왔다. 공제권자는
우리인데 우리 공제권을 묶고 우리 의무를 늘리는 문안이다. 템플릿이 "상대방이 공제하는 계약"만 가정했기 때문이다.

판정은 계약 유형·회사명과 무관하게 문장 구조로 한다.

1. **권리 축소** — 추가 문장이 권리 계열(공제·상계, 해지·해제, 청구·환급, 검수·거절)을 제한하는 표현("사전 서면합의가
   있는 경우에 한한다", "할 수 없다", "only with prior written consent" …)을 담고, 그 권리의 행사자가
   (a) 문장에서 우리 호칭이거나 (b) 문장에 행사자가 없으면 **계약 원문에서 그 권리를 행사하는 쪽이 우리**일 때.
2. **의무 확대** — 추가 문장의 주어가 우리 호칭이고 의무 동사(제공·부담·지급·배상·보증·이행·통지 …)로 끝나는데
   원문에 같은 의무가 없을 때. 상호 의무("각 당사자", "Each Party")는 제외한다.

차단하면 그 문장만 수정안에서 빼고, 남는 문장이 없으면 수정안을 거둔다. 지적(위험) 자체는 지우지 않는다 —
수정 문구가 잘못됐을 뿐 위험은 남기 때문이다. 무엇을 왜 뺐는지 `direction_blocked` 에 남긴다.
"""
from __future__ import annotations

import re
from typing import Any

#: 권리 계열 — 이름, 낱말.
RIGHT_FAMILIES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("공제·상계", re.compile(r"공제|차감|상계|set[- ]?off|deduct", re.I)),
    ("해지·해제", re.compile(r"해지|해제|terminat|rescind|rescission", re.I)),
    ("청구·환급", re.compile(r"청구|환급|refund|reimburs|claim", re.I)),
    ("검수·거절", re.compile(r"검수|거절|반송|reject|inspect", re.I)),
)

#: 권리를 묶는 표현.
RX_RESTRICT = re.compile(
    r"사전\s*(?:서면\s*)?(?:합의|동의|승인)(?:가|이|를)?\s*(?:있는|얻은|받은)?\s*(?:경우|때)?(?:에)?\s*(?:한한다|한하여|에\s*한)"
    r"|(?:합의|동의|승인)(?:가|이)?\s*있는\s*경우(?:에|로)?\s*(?:한|제한)"
    r"|경우로\s*제한|제한한다|할\s*수\s*없다|하지\s*못한다|에\s*한하여"
    r"|\bonly\s+(?:if|with|upon|after)\b|\bsubject\s+to\s+(?:the\s+)?(?:other\s+party'?s\s+)?(?:prior\s+)?(?:written\s+)?(?:consent|agreement|approval)"
    r"|\bshall\s+not\b|\bmay\s+not\b",
    re.I,
)

RX_OBLIGATION = re.compile(
    r"(?:제공|부담|지급|배상|보증|이행|통지|보고|협조|제출|보상|면책)(?:하여야|해야|하고|하며|한다|하기로|할\s*의무)"
    r"|\bshall\s+(?:provide|bear|pay|indemnify|compensate|guarantee|notify|report|submit|reimburse)",
    re.I,
)
RX_MUTUAL = re.compile(r"각\s*당사자|양\s*당사자|쌍방|상호|\b(?:each|either|both)\s+part(?:y|ies)\b", re.I)

#: 정의어 묶음 — `구매자 (Buyer / 이하 "갑")`, `Buyer ("Party A")`, `구매자(이하 "갑")`.
_Q = r"[\"“”'‘’]"
RX_DEFINITION = re.compile(
    rf"(?P<a>[가-힣A-Za-z][가-힣A-Za-z ]{{0,20}}?)\s*[(（]\s*(?:(?P<b>[A-Za-z][A-Za-z ]{{0,20}}?)\s*/\s*)?(?:이하|hereinafter)?\s*{_Q}?\s*"
    rf"(?P<c>[가-힣A-Za-z][가-힣A-Za-z ]{{0,15}}?)\s*{_Q}?\s*(?:이라\s*한다|라\s*한다)?\s*[)）]"
)


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _ws(t: str) -> str:
    return re.sub(r"\s+", " ", _s(t)).strip()


def sentences(text: str) -> list[str]:
    t = _s(text).replace("[추가]", "\n")
    parts = re.split(r"(?<=[.。!?])\s+|\n+|(?<=다)\s*[,，]?\s+(?=[①-⑳]|\(\d+\)|\d+\.\s)|(?=[①-⑳])", t)
    return [p.strip() for p in parts if p and p.strip()]


def label_groups(contract_text: str) -> list[set[str]]:
    """계약 서두·당사자 표의 정의어 묶음."""
    groups: list[set[str]] = []
    for m in RX_DEFINITION.finditer(_s(contract_text)[:20000]):
        if not re.search(r"이하|hereinafter|[\"“”'‘’]", m.group(0), re.I):
            # "(주)퍼시스", "확보(…)" 처럼 정의가 아닌 괄호 — 묶으면 '주'·'과'·'확보' 가 상대방 호칭이 되어
            # "지급해 주는" 같은 문장을 상대방 주어로 읽었다(2026-12-16 실측)
            continue
        a = (m.group("a") or "").split()[-1:]   # 정의되는 낱말은 괄호 바로 앞 한 낱말("본 계약서는 구매자" → "구매자")
        names = {x.strip() for x in (*a, m.group("b"), m.group("c")) if x and x.strip()}
        names = {n for n in names if 1 <= len(n) <= 20 and not re.fullmatch(r"이하|hereinafter", n, re.I)
                 and not re.fullmatch(r"[가-힣]", n)}
        if len(names) < 2:
            continue
        for g in groups:
            if g & names:
                g |= names
                break
        else:
            groups.append(set(names))
    return groups


def resolve_party_label(label: str, contract_text: str) -> str:
    """엔진이 적은 당사자 이름을 계약서의 정의어로 — "(주)퍼시스" → "용역제공자", "주식회사 가나(가나)" → "가나".

    엔진은 호칭을 "용역제공자(퍼시스)", "(주)퍼시스", "주식회사 X(X)" 처럼 매번 다르게 쓴다. 정의어를 못 찾으면 우리·상대방
    문장을 가리지 못해 우리에게 유리한 수정이 걷히거나 안전망 점검이 통째로 건너뛰어졌다(2026-12-16 실측 두 번)."""
    raw, text = _s(label), _s(contract_text)
    cands = re.findall(r"[“\"]([^”\"]{1,20})[”\"]", raw)
    cleaned = re.sub(r"\(\s*주\s*\)|（\s*주\s*）|㈜|주식회사|유한회사|\bInc\.?|\bCo\.,?\s*Ltd\.?|\bLtd\.?", " ", raw)
    cands += [x.strip(" “”\"'‘’") for x in re.split(r"[()（）,/·—–]|\s-\s", cleaned)]
    # 한 글자 호칭(갑·을)은 계약서에 그대로 있을 때만
    cands = [c for c in dict.fromkeys(cands) if len(c) >= 2 or (c and re.search(rf"[“\"]?{re.escape(c)}[”\"]?\s*(?:은|는|이|가)\s", text))]
    if not cands:
        return ""
    groups = label_groups(text)
    best, score = "", 0
    for c in cands:
        pool = {c}
        for g in groups:
            if c in g:
                pool |= g
        for x in sorted(pool, key=len, reverse=True):
            n = text.count(f"“{x}”") + text.count(f'"{x}"')
            if n > score:
                best, score = x, n
    if best:
        return best
    return next((c for c in cands if c in text), cands[0])


def expand_labels(labels: list[str], contract_text: str) -> list[str]:
    out = {x for x in labels if x}
    for g in label_groups(contract_text):
        if g & out:
            out |= g
    return sorted(out, key=len, reverse=True)


def _subject_rx(labels: list[str]) -> re.Pattern[str] | None:
    """주어로 쓰인 호칭 — 소유격("갑의 요청")은 주어가 아니다."""
    labs = [re.escape(x) for x in labels if x]
    if not labs:
        return None
    return re.compile(rf"(?:{_Q})?(?:{'|'.join(labs)})(?:{_Q})?\s*(?:은|는|이|가)(?![가-힣])|\b(?:the\s+)?(?:{'|'.join(labs)})\s+(?:shall|may|will|must)\b", re.I)


RX_RIGHT = re.compile(r"할\s*수\s*있(?:다|으며|고)|청구할\s*수|이의\s*(?:를\s*)?제기|\bmay\b(?!\s+not)|is\s+entitled|shall\s+have\s+the\s+right", re.I)


def _first_subject(clause: str, o_rx: re.Pattern[str], t_rx: re.Pattern[str] | None) -> str:
    """절의 첫 주어가 누구인가 — 'ours' / 'theirs' / ''."""
    mo = o_rx.search(clause)
    mt = t_rx.search(clause) if t_rx is not None else None
    if mo and (not mt or mo.start() < mt.start()):
        return "ours"
    if mt:
        return "theirs"
    return ""


def _topic_rx(labels: list[str]) -> re.Pattern[str] | None:
    labs = [re.escape(x) for x in labels if x]
    if not labs:
        return None
    return re.compile(rf"(?:{_Q})?(?:{'|'.join(labs)})(?:{_Q})?\s*(?:은|는)(?![가-힣])")


def _actor(clause: str, ours: list[str], theirs: list[str]) -> str:
    """절의 행위자 — 주제어(…은/는)를 먼저 본다. "“을”이 위반하는 경우, “갑”은 해지할 수 있다" 의 행위자는 갑이다
    (2026-12-16: 조건절의 '…이/가' 를 주어로 읽어 상대방 해지권을 우리 권리로 봄)."""
    o, t = _topic_rx(ours), _topic_rx(theirs)
    mo = o.search(clause) if o else None
    mt = t.search(clause) if t else None
    if mo or mt:
        if mo and (not mt or mo.start() < mt.start()):
            return "ours"
        return "theirs"
    o_rx, t_rx = _subject_rx(ours), _subject_rx(theirs)
    return _first_subject(clause, o_rx, t_rx) if o_rx is not None else ""


def _right_holder(family_rx: re.Pattern[str], contract_text: str, ours: re.Pattern[str] | None,
                  theirs: re.Pattern[str] | None) -> str:
    """계약 원문에서 그 권리 계열을 행사하는 쪽 — 'ours' / 'theirs' / ''(둘 다·불명)."""
    o = t = 0
    for s in sentences(contract_text):
        if not family_rx.search(s):
            continue
        for clause in re.split(r"(?<=[며고])\s*,\s*|,\s+(?=[가-힣\"“])", s):
            if not family_rx.search(clause):
                continue
            if ours is not None and ours.search(clause):
                o += 1
            if theirs is not None and theirs.search(clause):
                t += 1
    if o and not t:
        return "ours"
    if t and not o:
        return "theirs"
    if o >= 2 * max(1, t):
        return "ours"
    return ""


def _swap_structure(text: str, o_rx: re.Pattern[str], t_rx: re.Pattern[str] | None) -> bool:
    """한 문장 안에 '우리 의무 절' 과 '상대방 권리 절' 이 함께 있는가."""
    for sent in sentences(text):
        clauses = [c for c in re.split(r"(?<=[며고])\s*,\s*|;\s*|,\s+and\s+", sent) if c.strip()]
        if any(_first_subject(c, o_rx, t_rx) == "ours" and RX_OBLIGED.search(c) for c in clauses) \
                and any(_first_subject(c, o_rx, t_rx) == "theirs" and RX_RIGHT.search(c) for c in clauses):
            return True
    return False


_RX_DUTY_TERM = re.compile(r"(\d+)\s*(?:영업)?일\s*이내")
_RX_DUTY_VERB = re.compile(r"(통지|통보|회신|지급|제출|승인|검수|확인|반환)")


def _restates_duty(clause: str, original: str) -> bool:
    """원문이 이미 같은 기한·같은 행위를 우리에게 걸어 둔 경우("3일 이내 승인 여부를 통지하지 않으면 승인 간주")
    그 기한을 문장으로 다시 적은 것은 새 의무가 아니다 — 2026-12-23 숏폼 계약 '게시 전 서면 승인' 수정이 걷어내진 사례."""
    if not original:
        return False
    terms = set(_RX_DUTY_TERM.findall(clause))
    verbs = set(_RX_DUTY_VERB.findall(clause))
    return bool(terms and verbs and terms <= set(_RX_DUTY_TERM.findall(original))
                and verbs & set(_RX_DUTY_VERB.findall(original)))


def check_added_text(added: str, *, contract_text: str, ours: list[str], theirs: list[str],
                     original: str = "") -> list[dict[str, str]]:
    """추가되는 문장 중 우리 권리를 줄이거나 우리 의무를 늘리는 것.

    `original` 은 바꾸는 원문 문장 — 원문이 이미 '상대방 해제권 + 우리 반환·배상 의무' 구조면 그 구조를 좁혀 다시 쓴
    문장은 의무 확대가 아니다(2026-12-16 실측: 무통지 해제·전액 반환을 '서면 통지·귀책 시·해제분 반환' 으로 좁힌 수정이 걷힘)."""
    o_rx, t_rx = _subject_rx(ours), _subject_rx(theirs)
    if o_rx is None:
        return []
    original = _ws(contract_text)
    out: list[dict[str, str]] = []
    for sent in sentences(added):
        if RX_MUTUAL.search(sent):
            continue
        bare = re.sub(r"\([^()]*\)|（[^（）]*）", "", sent)   # "사전 서면합의(사유·금액 포함)가 있는 경우" — 괄호가 표현을 끊는다
        # 1. 권리 축소
        if RX_RESTRICT.search(bare):
            for name, frx in RIGHT_FAMILIES:
                if not frx.search(bare):
                    continue
                if o_rx.search(sent) and not (t_rx is not None and t_rx.search(sent)):
                    holder = "ours"
                elif t_rx is not None and t_rx.search(sent) and not o_rx.search(sent):
                    holder = "theirs"
                else:
                    holder = _right_holder(frx, contract_text, o_rx, t_rx)
                if holder == "ours":
                    out.append({"kind": "우리 권리 축소", "family": name, "sentence": sent})
                    break
            else:
                pass
            if out and out[-1]["sentence"] == sent:
                continue
        # 2. 의무 확대 — 같은 문장에서 우리에게 새 의무를 지우고 **그 대가로 상대방에게 권리**를 주는 구조
        #    ("갑은 정산서를 제공하고, 을은 이의제기할 수 있다"). 우리 의무만 있는 절차·법정 의무 문장(통지 절차,
        #    개인정보 안전조치 등)은 수정 취지상 필요할 수 있어 여기서 막지 않는다.
        clauses = [c for c in re.split(r"(?<=[며고])\s*,\s*|;\s*|,\s+and\s+", sent) if c.strip()]
        ours_obl = any(_first_subject(c, o_rx, t_rx) == "ours" and RX_OBLIGATION.search(c) and _ws(c) not in original
                       and not _restates_duty(c, original) for c in clauses)
        theirs_right = any(_first_subject(c, o_rx, t_rx) == "theirs" and RX_RIGHT.search(c) for c in clauses)
        if ours_obl and theirs_right and not (original and _swap_structure(original, o_rx, t_rx)):
            out.append({"kind": "우리 의무 확대", "family": "", "sentence": sent})
    return out


RX_CONDITION = re.compile(
    r"시정|최고|유예|경과\s*(?:후|한\s*때|하였음에도|하여도)|중대한|현저한|소명|치유|사전\s*(?:서면\s*)?통지\s*후"
    r"|\bcure\b|\bremed(?:y|ied)\b|\bmaterial(?:ly)?\b|\bafter\s+.{0,40}notice\b|\bfail(?:s|ed)?\s+to\s+cure\b",
    re.I,
)
RX_OBLIGED = re.compile(RX_OBLIGATION.pattern + r"|하여야\s*한다|해야\s*한다|할\s*의무|\bshall\b(?!\s+not)", re.I)


def _overlap(a: str, b: str) -> float:
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    return len(A & B) / max(1, len(A))


def check_weakening(target: str, replacement: str, *, ours: list[str], theirs: list[str]) -> list[dict[str, str]]:
    """수정 문구가 원문보다 우리 보호를 약하게 만드는가(2026-12-02).

    원문 문장 중 '우리가 주어인 권리' 또는 '상대방이 주어인 의무'마다, 수정 문구에서 가장 비슷한 문장을 찾아
      · 없으면(삭제) · 권리/의무 표현이 사라졌으면 · 우리 권리에 시정·최고·중대성 같은 요건이 새로 붙었으면
      · 상대방 의무가 '상호'로 바뀌었으면
    약화로 본다. 원문 대상이 없는 새 조항 삽입은 여기서 보지 않는다(check_added_text 가 본다).
    """
    o_rx, t_rx = _subject_rx(ours), _subject_rx(theirs)
    if o_rx is None or not _s(target).strip():
        return []
    new_sents = [_ws(x) for x in sentences(replacement)]
    out: list[dict[str, str]] = []
    for s in sentences(target):
        sw = _ws(s)
        if sw in new_sents:
            continue
        # 절마다 주어를 본다 — "“갑”은 … 해지할 수 있고, … 부담하지 않으며, “을”은 … 반환해야 한다" 의 '반환' 은 을의 의무다
        #  (2026-12-16 실측: 문장 첫 주어만 보고 우리 반환 의무를 '상대방 의무' 로 읽어 축소 수정을 걷어 냄)
        clauses = [c for c in re.split(r"(?<=[며고])\s*,\s*|;\s*", s) if c.strip()] or [s]
        our_right = any(_actor(c, ours, theirs) == "ours" and RX_RIGHT.search(c) for c in clauses)
        their_duty = any(_actor(c, ours, theirs) == "theirs" and RX_OBLIGED.search(c)
                         and not re.search(r"(?:하지|아니|않)\s*(?:않|아니)?(?:으며|고|는다|한다)?$", c.strip()) for c in clauses) \
            and not RX_MUTUAL.search(s)
        if not (our_right or their_duty):
            continue
        best = max(new_sents, key=lambda n: _overlap(sw, n), default="")
        if not best or _overlap(sw, best) < 0.35:
            out.append({"kind": "우리 보호 삭제", "sentence": s})
        elif our_right and not RX_RIGHT.search(best):
            out.append({"kind": "우리 권리 삭제", "sentence": s})
        elif our_right and RX_CONDITION.search(best) and not RX_CONDITION.search(s):
            out.append({"kind": "우리 권리에 요건 추가", "sentence": best})
        elif their_duty and RX_MUTUAL.search(best):
            out.append({"kind": "상대방 의무를 상호로 전환", "sentence": best})
        elif their_duty and not RX_OBLIGED.search(best):
            out.append({"kind": "상대방 의무 삭제", "sentence": s})
    return out


def _added_part(original: str, new: str) -> str:
    """수정안에서 원문에 없던 문장만."""
    orig_n = {_ws(s) for s in sentences(original)}
    return "\n".join(s for s in sentences(new) if _ws(s) not in orig_n)


def apply_direction_gate(clause_results: list[dict[str, Any]], *, contract_text: str, ours: list[str],
                         theirs: list[str]) -> list[dict[str, Any]]:
    """수정안(suggested_rewrite·addition_text·redline replacement)에서 방향이 틀린 문장을 뺀다. 뺀 기록을 돌려준다."""
    ours = expand_labels([x for x in ours if x], contract_text)
    theirs = [x for x in expand_labels([x for x in theirs if x], contract_text) if x not in ours]
    if not ours:
        return []
    report: list[dict[str, Any]] = []
    for cr in clause_results or []:
        if not isinstance(cr, dict):
            continue
        orig = _s(cr.get("original_text"))
        blocked: list[dict[str, str]] = []
        for field in ("suggested_rewrite", "addition_text"):
            val = _s(cr.get(field))
            if not val.strip():
                continue
            bad = check_added_text(_added_part(orig, val), contract_text=contract_text, ours=ours, theirs=theirs)
            if not bad:
                continue
            blocked.extend(bad)
            bad_s = {_ws(b["sentence"]) for b in bad}
            kept = [s for s in sentences(val) if _ws(s) not in bad_s]
            added_left = [s for s in kept if _ws(s) not in {_ws(x) for x in sentences(orig)}]
            if not added_left or not [s for s in added_left if not re.fullmatch(r"\[추가\]", s)]:
                cr[field] = None
            else:
                cr[field] = "\n".join(kept)
        ri = cr.get("redline_instruction")
        if isinstance(ri, dict) and _s(ri.get("replacement_text")).strip():
            bad = check_added_text(_added_part(_s(ri.get("target_text")) or orig, _s(ri.get("replacement_text"))),
                                   contract_text=contract_text, ours=ours, theirs=theirs)
            if bad:
                blocked.extend(bad)
                ri["held"] = True
                ri["hold_reason"] = "수정 문구가 우리 측 권리를 줄이거나 의무를 늘림 — 방향 게이트 차단"
        if blocked:
            if not _s(cr.get("suggested_rewrite")).strip() and not _s(cr.get("addition_text")).strip():
                cr["has_rewrite_change"] = False
                cr["has_addition"] = False
            cr["direction_blocked"] = blocked
            report.append({"clause_id": _s(cr.get("clause_id")), "blocked": blocked})
    return report


_RX_NARROW = re.compile(r"통상\s*손해|직접\s*손해|간접\s*손해[^.。]{0,30}(?:배제|제외|지지\s*않|아니)|특별\s*손해[^.。]{0,30}(?:배제|제외|지지\s*않|아니)"
                        r"|(?:책임|배상)[^.。]{0,40}(?:한도|상한)|초과하여\s*(?:배상|책임)")
_RX_MUTUAL = re.compile(r"위반\s*당사자|위반한\s*당사자|각\s*당사자|양\s*당사자|당사자\s*일방|어느\s*당사자|상대방에게\s*발생한")


def narrows_their_liability(target: str, replacement: str, *, ours: list[str], theirs: list[str]) -> bool:
    """수정 문구가 상대방(또는 양쪽)의 손해배상 범위·한도를 새로 줄이는가.

    서비스·물품을 받는 쪽인 우리가 상호 손해배상 조항을 '통상손해'·'한도' 로 줄이면, 실제로 손해를 입을 가능성이 큰
    우리가 받을 배상이 줄어든다(2026-12-17 실측: 데이터 서비스 이용 계약의 비밀유지 위반 배상을 통상손해로 제한).
    우리만 주어인 제한("고객사의 책임은 … 한도")은 해당하지 않는다."""
    tgt = str(target or "")
    for sent in sentences(str(replacement or "")):
        m = _RX_NARROW.search(sent)
        if not m or _RX_NARROW.search(tgt) and m.group(0) in tgt:
            continue
        if _RX_MUTUAL.search(sent) or _actor(sent, ours, theirs) == "theirs":
            return True
    return False
