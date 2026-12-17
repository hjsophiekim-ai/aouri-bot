"""우리가 지는 금전 노출(위약벌·무제한 손해·열린 하자기간·기보유 지식재산 상실·과업과 맞지 않는 보증·보험) — 결정적 안전망.

2026-12-16 실측(상대방 표준 양식의 외주 컨설팅 용역계약, 우리 = 용역제공자): 법무팀은 ① 손해배상과 별도의 위약벌 2천만 원
② "특별손해·간접손해·예측 여부 불문" 일체 배상 ③ 우리 기존 디자인·도면·데이터까지 상대방 귀속 ④ "하자를 발견한 날부터"
기산하는 하자기간 ⑤ 문서 용역인데 계약이행·하자보증보험·배상책임보험 의무 ⑥ 책임 상한의 예외를 고의·중과실로 한정 — 을
모두 고쳤다. 엔진은 일부를 찾았지만 수정 문구가 걷히거나 보류되었고, 책임 상한에는 상대방에게 유리한 예외(제3자 지식재산 침해·
비밀유지 위반·인명 피해)를 붙였다.

여기서는 엔진 결과를 본 뒤, 엔진 수정 문구가 다루지 않은 문장에만 쟁점을 더한다(엔진 출력과 같은 형식). 문장 구조로만
판정하고 회사명·계약 유형 이름에 기대지 않는다.
"""
from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any

from runtime.review.checklists.one_sided_termination import _bare
from runtime.review.checklists.one_sided_termination import _j as _j_bare


def _j(word: str, pair: str) -> str:
    """조사 — 따옴표로 감싼 호칭(“용역제공자”)도 안쪽 낱말의 받침으로 고른다."""
    w = str(word or "")
    inner = w.strip("“”\"'‘’")
    return w + _j_bare(inner, pair)[len(inner):] if inner else w


def _requote(text: str, pairs: list[tuple[str, str]]) -> str:
    """수정 문구 안의 맨 호칭(용역제공자가)을 계약서 표기(“용역제공자”가)로 — 이미 따옴표 안에 있는 것은 두다."""
    for bare, q in pairs:
        if q != bare:
            text = re.sub(rf"(?<![“\"'‘]){re.escape(bare)}(?![”\"'’]|\s*등”)", q, text)
    return text


_PAIRS: ContextVar[list[tuple[str, str]]] = ContextVar("exposure_label_pairs", default=[])


def _REQ(text: str) -> str:   # noqa: N802 - 짧은 표기
    return _requote(text, _PAIRS.get())


def _quoted(label: str, contract_text: str) -> str:
    """계약서가 “호칭” 으로 쓰면 수정 문구도 같게 쓴다."""
    for a, b in (("“", "”"), ('"', '"')):
        if f"{a}{label}{b}" in (contract_text or ""):
            return f"{a}{label}{b}"
    return label

_Q = r"[“”\"'‘’]?"
_RX_PAGE = re.compile(r"^\s*\[\s*페이지\s*\d+\s*\]\s*$")
_RX_PARA_START = re.compile(r"^\s*(?:[①-⑳]|제\s*\d+\s*조|\d{1,2}\s*[.)]\s|[가-하]\s*[.)]\s|\[)")
_RX_HEAD = re.compile(r"^\s*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?\s*[\[(（【]\s*([^\])）】\n]{0,30}?)\s*[\])）】]")

_RX_PENALTY = re.compile(r"위약벌|손해배상과\s*별도로[^.。]{0,40}(?:원|금액)")
_RX_EXPANSIVE = re.compile(
    r"특별손해|간접손해|직\s*[·ㆍ]?\s*간접\s*손해|기대이익|일실이익|예측할\s*수\s*있었는지|명예|명성|모든\s*종류의\s*손해"
    r"|일체의\s*손해|모든\s*손해|손해에\s*대한\s*모든\s*책임")
_RX_SEVERE = re.compile(r"특별손해|간접손해|기대이익|일실이익|예측할\s*수\s*있었는지|명예|명성")
_RX_OPEN_START = re.compile(r"(?:발견한|안)\s*(?:날|때)\s*(?:부터|로부터)\s*기산")
_RX_SECURITY = re.compile(r"보증보험증권|이행보증(?!기간)|계약보증|하자보증(?:보험|금|서)|보증서|보험(?:에)?\s*가입|배상책임보험")
_RX_DOC_SCOPE = re.compile(r"컨설팅|자문|가이드|기준\s*수립|보고서|리포트|기획안|조사|연구|교육|시안|설계안|제안서|레이아웃|전략|분석")
_RX_FIELD_SCOPE = re.compile(r"시공|공사|설치\s*(?:작업|공사)?|현장\s*작업|제작\s*[·ㆍ]?\s*설치|생산|운송|배송|시설\s*운영")
_RX_SCOPE_HEAD = re.compile(r"과업\s*지시서|과업지시서|과업\s*내용|업무\s*범위|용역\s*범위|과업\s*범위|Scope\s+of\s+Work", re.I)


def _s(v: Any) -> str:
    return str(v or "")


def _ws(t: str) -> str:
    return re.sub(r"\s+", " ", _s(t)).strip()


def _key(t: str) -> str:
    return re.sub(r"\s+", "", _s(t)).replace("“", '"').replace("”", '"')


# ── 원문 구조 ─────────────────────────────────────────────────────────────

def paragraphs(contract_text: str) -> list[dict[str, Any]]:
    """원문을 항 단위로 묶는다 — {"article": "22", "title": "품위 유지", "mark": "③", "text": "…"}.
    PDF 추출의 줄바꿈은 공백으로 잇고 "[페이지 N]" 줄은 버린다."""
    out: list[dict[str, Any]] = []
    art, title = "", ""
    cur: dict[str, Any] | None = None
    for raw in _s(contract_text).splitlines():
        if _RX_PAGE.match(raw) or not raw.strip():
            continue
        h = _RX_HEAD.match(raw)
        if h:
            art = h.group(1) + (f"의{h.group(2)}" if h.group(2) else "")
            title = h.group(3).strip()
            rest = raw[h.end():].strip()
            cur = {"article": art, "title": title, "mark": "", "text": rest}
            out.append(cur)
            continue
        if cur is None or _RX_PARA_START.match(raw):
            m = re.match(r"^\s*([①-⑳])", raw)
            cur = {"article": art, "title": title, "mark": m.group(1) if m else "", "text": raw.strip()}
            out.append(cur)
        else:
            cur["text"] = (cur["text"] + " " + raw.strip()).strip()
    return [p for p in out if p["text"]]


def _sentences(text: str) -> list[str]:
    body = re.sub(r"^\s*[①-⑳]\s*", "", _s(text))
    return [x.strip() for x in re.split(r"(?<=다\.)\s+|(?<=[.。])\s+(?=[“\"가-힣A-Z])", body) if x.strip()]


def _path(p: dict[str, Any]) -> str:
    return f"제{p['article']}조" + (f" {p['mark']}" if p.get("mark") else "") if p.get("article") else "본문"


def _topic(sent: str, labels: list[str], marks: str = "은|는") -> int:
    """그 호칭이 주제어로 처음 나오는 위치(없으면 -1)."""
    best = -1
    for lab in labels:
        for m in re.finditer(rf"{_Q}{re.escape(lab)}{_Q}\s*(?:{marks})\s", sent):
            if best < 0 or m.start() < best:
                best = m.start()
            break
    return best


def _ours_first(sent: str, ours: list[str], theirs: list[str]) -> bool:
    """문장의 주제어가 우리인가 — '…은/는' 을 먼저 보고("“갑”이 요청하는 경우, “을”은 …" 은 을), 없으면 '…이/가'."""
    for marks in ("은|는", "이|가"):
        o, t = _topic(sent, ours, marks), _topic(sent, theirs, marks)
        if o >= 0 or t >= 0:
            return o >= 0 and (t < 0 or o < t)
    return False


def we_are_provider(contract_text: str, ours: str, theirs: str) -> bool:
    """상대방이 우리에게 대금·대가를 지급하는 계약인가(우리 = 용역·물품 제공자)."""
    t = _s(contract_text)
    o, th = re.escape(ours), re.escape(theirs)
    pay = r"(?:용역\s*)?(?:대금|대가|보수|수수료|용역료|사용료)"
    to_us = len(re.findall(rf"{_Q}{th}{_Q}\s*(?:은|는|이|가)\s[^.。]{{0,120}}?{_Q}{o}{_Q}\s*(?:에게|에)\s*(?:[^.。]{{0,30}}?)?{pay}[^.。]{{0,20}}지급", t))
    to_them = len(re.findall(rf"{_Q}{o}{_Q}\s*(?:은|는|이|가)\s[^.。]{{0,120}}?{_Q}{th}{_Q}\s*(?:에게|에)\s*(?:[^.。]{{0,30}}?)?{pay}[^.。]{{0,20}}지급", t))
    return to_us > to_them


def we_are_customer(contract_text: str, ours: str, theirs: str, role: str = "") -> bool:
    """우리가 대금·이용료를 내고 서비스·물품·데이터를 받는 쪽인가(상대방 = 제공자)."""
    if re.search(r"고객|이용자|구매|매수|발주|도급인|위탁자|수요|라이선시|licensee", _s(role), re.I):
        return True
    if re.search(r"공급|제공자|수급|판매|매도|수탁|라이선서|licensor", _s(role), re.I):
        return False
    t = _s(contract_text)
    o, th = re.escape(ours), re.escape(theirs)
    pay = r"(?:대금|대가|보수|수수료|용역료|사용료|이용료|요금|정산\s*금액|구독료|라이선스료)"
    verb = r"(?:지급|입금|납부|송금)"
    mine = len(re.findall(rf"{_Q}{o}{_Q}\s*(?:은|는)\s[^.。]{{0,160}}?{pay}[^.。]{{0,60}}?{verb}", t))
    theirs_n = len(re.findall(rf"{_Q}{th}{_Q}\s*(?:은|는)\s[^.。]{{0,160}}?{pay}[^.。]{{0,60}}?{verb}", t))
    return mine > theirs_n and not we_are_provider(t, ours, theirs)


def _targets(out: dict[str, Any]) -> list[str]:
    """엔진 수정이 바꾸는 원문 — 수정 문구가 비어 있어도 필수·권장수정이면 문장 삭제다."""
    return [_key((it.get("rewrite") or {}).get("target_text")) for it in out.get("issues") or []
            if _s((it.get("rewrite") or {}).get("target_text")).strip()
            and (_s((it.get("rewrite") or {}).get("replacement_text")).strip()
                 or _s(it.get("action_type")) in ("필수수정", "권장수정"))]


def _targeted(out: dict[str, Any], sent: str) -> bool:
    """엔진 수정 문구가 이미 그 문장을 고치는가(겹치는 바꿀 문장)."""
    k = _key(sent)
    if len(k) < 10:
        return False
    for t in _targets(out):
        if t and (t in k or k in t or (len(t) >= 20 and t[:20] in k) or (len(k) >= 20 and k[-20:] in t)):
            return True
    return False


def _damages_article(paras: list[dict[str, Any]]) -> str:
    for p in paras:
        if re.search(r"손해\s*배상", p.get("title") or ""):
            return p["article"]
    return ""


def _issue(**kw: Any) -> dict[str, Any]:
    base = {"clause_title": "", "missing_clause": False, "outside_actions": [], "compliance_basis": "", "current": ""}
    base.update(kw)
    return base


# ── 1. 위약벌 ────────────────────────────────────────────────────────────

def penalty_issues(out: dict[str, Any], paras: list[dict[str, Any]], ours: list[str], theirs: list[str],
                   o: str, t: str) -> list[dict[str, Any]]:
    res: list[dict[str, Any]] = []
    dmg = _damages_article(paras)
    for p in paras:
        sents = _sentences(p["text"])
        for i, s in enumerate(sents):
            if not _RX_PENALTY.search(s) or re.search(r"각\s*당사자|양\s*당사자|상대방에게", s):
                continue
            if not (_ours_first(s, ours, theirs) or re.search(rf"위약벌을?\s*{_Q}(?:{'|'.join(map(re.escape, theirs))}){_Q}\s*(?:에게|에)\s*지급", s)):
                continue
            if _targeted(out, s):
                continue
            if i > 0 and re.match(r"(?:또한|아울러|그리고|이\s*경우)", s):
                target, repl = sents[i - 1] + " " + s, sents[i - 1]
            else:
                target = s
                repl = (f"{_j(o, '은는')} 이를 위반하여 {t}에게 손해가 발생한 경우 "
                        + (f"제{dmg}조에 따라 " if dmg else "") + "그 손해를 배상한다.")
            res.append(_issue(
                id=f"PEN-{len(res) + 1}", title=f"{o}에게만 부과된 위약벌(손해배상과 별도)",
                clause_path=_path(p), clause_title=p.get("title") or "", risk="HIGH", action_type="필수수정",
                quote=s, current=f"{_path(p)}는 {_j(o, '이가')} 위반하면 손해배상과 별도로 위약벌을 {t}에게 지급하게 한다.",
                problem=("위약벌은 손해배상액의 예정과 달리 법원이 감액할 수 없고(민법 제398조 제2항 적용 없음), 실제 손해가 없어도 "
                         "전액을 내야 하며 손해배상도 따로 청구된다. 사유가 넓거나 고의·과실을 묻지 않으면 사소한 위반에도 "
                         "계약 금액에 맞먹는 돈을 잃을 수 있다."),
                action=(f"위약벌 문장을 삭제하고 {o}의 책임은 " + (f"제{dmg}조(손해배상)" if dmg else "손해배상")
                        + "에 따르게 한다. 실익: 손해 입증 없는 고정 금액 지급과 이중 배상을 막음 — 사유가 넓어 실제로 문제될 "
                          "가능성 있음. 수용 가능성: 보통 — 손해배상 조항이 따로 있어 상대방 보호는 남음. "
                          "양보안: 삭제가 어려우면 손해배상액의 예정으로 바꾸고 고의·중과실 위반에 한정하며 금액을 [ ]원 이하로 낮춘다. "
                          "상대방 사유: 손해배상 조항으로 손해가 전보되므로 별도의 위약벌은 이중 부담이 되어 삭제를 요청드립니다."),
                rewrite={"target_text": target, "replacement_text": repl, "location": _path(p)},
            ))
    return res


# ── 2. 무제한·확대 손해배상 ──────────────────────────────────────────────

_SUBS: tuple[tuple[str, str], ...] = (
    (r"그\s*일체의\s*손해\s*\([^()]*\)", "그 통상손해"),
    (r"일체의\s*손해\s*\([^()]*\)", "통상손해"),
    (r"모든\s*직\s*[·ㆍ]?\s*간접\s*손해", "통상손해"),
    (r"직\s*[·ㆍ]?\s*간접\s*손해", "통상손해"),
    (r"모든\s*종류의\s*손해", "통상손해"),
    (r"일체의\s*손해", "통상손해"),
    (r"모든\s*손해", "통상손해"),
    (r"(?:해당\s*)?손해에\s*대한\s*모든\s*책임을\s*부담", "자신의 귀책사유로 인한 손해에 대하여 책임을 부담"),
)


def _narrow(sent: str) -> str:
    out = sent
    for rx, rep in _SUBS:
        out = re.sub(rx, rep, out)
    out = re.sub(r"이\s*계약의\s*다른\s*(?:규정|조항)에도\s*불구하고\s*,?\s*", "", out)
    return out


def damages_issues(out: dict[str, Any], paras: list[dict[str, Any]], ours: list[str], theirs: list[str],
                   o: str, t: str) -> list[dict[str, Any]]:
    res: list[dict[str, Any]] = []
    dmg = _damages_article(paras)
    for p in paras:
        if dmg and p["article"] == dmg:
            continue   # 손해배상 조 자체는 책임 상한 쟁점(cap_issue)이 다룬다
        for s in _sentences(p["text"]):
            if not _RX_EXPANSIVE.search(s) or not re.search(r"배상|책임", s) or re.search(r"각\s*당사자|양\s*당사자", s):
                continue
            if not _ours_first(s, ours, theirs) or _RX_PENALTY.search(s) or _targeted(out, s):
                continue
            new = _narrow(s)
            if _key(new) == _key(s):
                continue
            severe = bool(_RX_SEVERE.search(s))
            res.append(_issue(
                id=f"DMG-{len(res) + 1}", title=f"{o}의 손해배상 범위가 " + ("특별·간접손해까지 무제한" if severe else "직간접 모든 손해로 확대"),
                clause_path=_path(p), clause_title=p.get("title") or "", risk="HIGH" if severe else "MEDIUM",
                action_type="필수수정" if severe else "권장수정", quote=s,
                current=f"{_path(p)}는 {_j(o, '이가')} 통상손해를 넘어 " + ("특별손해·간접손해·기대이익까지" if severe else "직간접 모든 손해를")
                        + " 배상하게 한다.",
                problem=("민법은 통상손해를 배상하고 특별손해는 알았거나 알 수 있었을 때만 배상하게 한다(민법 제393조). 이 문장은 그 "
                         "제한을 계약으로 없애 상대방의 평판·매출 감소처럼 금액을 가늠할 수 없는 손해까지 우리가 지게 하고, "
                         "손해배상 조의 제한보다 앞설 수 있다."),
                action=("배상 범위를 통상손해로 좁히고 '이 계약의 다른 규정에도 불구하고' 같은 우선 적용 문구를 지운다. "
                        + (f"책임 총액은 제{dmg}조의 한도를 따른다. " if dmg else "")
                        + "실익: 예측할 수 없는 손해 청구를 막음. 수용 가능성: 보통 — 민법의 원칙으로 돌아가는 것. "
                          "양보안: 고의·중과실로 인한 경우에만 특별손해까지 배상한다. "
                          "상대방 사유: 손해배상의 범위를 민법상 통상손해 원칙에 맞추어 예측 가능하게 하고자 합니다."),
                rewrite={"target_text": s, "replacement_text": new, "location": _path(p)},
            ))
            if len(res) >= 4:
                return res
    return res


_RX_CAP = re.compile(r"한도로\s*한다|한도로\s*하|을\s*초과하지\s*(?:아니|않)|를\s*초과하지\s*(?:아니|않)|초과할\s*수\s*없")
_RX_CARVE = re.compile(r"(?P<lead>다만\s*,?\s*)(?P<body>[^.。]{4,200}?)(?:로|으로)?\s*인한\s*(?:경우|손해)(?:에는|에\s*대하여는|는)?\s*"
                       r"(?:위|제\d+항의?|이)?\s*(?:책임\s*)?한도(?:를)?\s*적용하지\s*(?:아니|않)[^.。]*[.。]")


def fix_cap_carveouts(out: dict[str, Any], provider: bool) -> dict[str, Any]:
    """우리가 주로 배상할 쪽(제공자)인데 책임 상한의 예외에 고의·중과실 밖의 사유(제3자 권리 침해·비밀유지 위반·인명 피해 …)를
    넣은 수정 문구 — 예외는 상한을 무력화하는 쪽(상대방)에 유리하므로 고의·중과실로 줄인다."""
    if not provider:
        return out
    issues = []
    for it in out.get("issues") or []:
        rw = dict(it.get("rewrite") or {})
        repl = _s(rw.get("replacement_text"))
        m = _RX_CARVE.search(repl) if _RX_CAP.search(repl) or "한도" in repl else None
        if m and re.search(r"지식재산|비밀|인명|신체|재산|개인정보|제3자|법령", m.group("body")):
            fixed = repl[:m.start()] + "다만, 고의 또는 중대한 과실로 인한 손해에는 위 한도를 적용하지 아니한다." + repl[m.end():]
            rw["replacement_text"] = fixed
            it = {**it, "rewrite": rw,
                  "action": _s(it.get("action")).replace("실익:", "책임 상한의 예외는 고의·중과실로만 둔다(예외가 넓으면 "
                                                          "상한이 무력해진다). 실익:", 1) if "실익:" in _s(it.get("action"))
                  else _s(it.get("action"))}
        issues.append(it)
    return {**out, "issues": issues}


def _amount_word(contract_text: str) -> str:
    for w in ("용역대금", "계약금액", "계약대금", "총 대금", "대금"):
        if w in _s(contract_text):
            return w
    return "계약금액"


def cap_issue(out: dict[str, Any], paras: list[dict[str, Any]], contract_text: str, ours: list[str], o: str, t: str,
              provider: bool) -> dict[str, Any] | None:
    """제공자인 우리 책임에 상한이 없으면 손해배상 조에 상호 상한·간접손해 배제를 붙인다."""
    if not provider or _RX_CAP.search(re.sub(r"지체상금[^.。]{0,80}", "", _s(contract_text))):
        return None
    if any(_RX_CAP.search(_s((it.get("rewrite") or {}).get("replacement_text"))) and "손해" in
           _s((it.get("rewrite") or {}).get("replacement_text")) for it in out.get("issues") or []):
        return None
    dmg = _damages_article(paras)
    first = next((p for p in paras if dmg and p["article"] == dmg and re.search(r"배상", p["text"])), None)
    if first is None:
        return None
    sent = next((s for s in _sentences(first["text"]) if re.search(r"배상", s)), "")
    if not sent or _targeted(out, sent):
        return None
    add = ("이 계약의 다른 규정에도 불구하고, 고의 또는 중대한 과실로 인한 경우를 제외하고 각 당사자는 상대방에게 간접손해, "
           "특별손해 및 일실이익에 대하여 책임을 지지 아니하며, 이 계약과 관련하여 각 당사자가 부담하는 손해배상책임"
           f"(지체상금을 포함한다)의 총액은 {_amount_word(contract_text)}을 한도로 한다.")
    return _issue(
        id="CAP-1", title=f"{o}의 손해배상 책임에 상한이 없음", clause_path=_path(first), clause_title=first.get("title") or "",
        risk="HIGH", action_type="필수수정", quote=sent,
        current=f"제{dmg}조는 손해 전부를 배상하게 하고, 계약 어디에도 책임 총액의 한도가 없다.",
        problem=(f"{_j(o, '은는')} 용역·물품을 제공하는 쪽이라 배상할 일이 생기면 주로 우리가 배상한다. 상한이 없으면 받는 대금보다 "
                 "훨씬 큰 금액(상대방 영업 손실·평판 손해 등)을 물 수 있다. (회사 기준: 책임 무제한)"),
        action=("손해배상 조에 상호 책임 상한(계약금액)과 간접·특별손해·일실이익 배제를 붙이고, 예외는 고의·중과실로만 둔다. "
                "법무 승인 필요. 실익: 최대 노출을 계약금액으로 고정. 수용 가능성: 보통 — 상호 조건이며 업계 통상. "
                "양보안: 한도를 계약금액의 [ ]배로 올리되 간접손해 배제는 유지한다. "
                "상대방 사유: 양 당사자의 책임 범위를 예측 가능하게 하기 위해 통상적인 상호 책임 한도를 두고자 합니다."),
        rewrite={"target_text": sent, "replacement_text": sent + " " + add, "location": _path(first)},
    )


# ── 3. 기보유 지식재산 ───────────────────────────────────────────────────

def _carved(text: str, o: str) -> bool:
    """기보유 지식재산을 이미 빼 두었는가 — "…은 {우리}에게 귀속" 또는 "체결 전부터 보유하거나 … 개발한 …(이하 …)을 제외하고"."""
    if re.search(r"(?:보유|개발)[^.。]{0,200}?(?:을|를)\s*제외하고|기보유\s*(?:지식재산|자산)|용역제공자\s*기보유", text):
        return True
    return bool(re.search(rf"(?:기존|기보유|이미\s*보유|사전에\s*보유|체결\s*전(?:부터)?\s*보유|무관하게\s*개발)[^.。]{{0,160}}"
                          rf"{_Q}{re.escape(o)}{_Q}\s*(?:에게|에)\s*(?:귀속|유보|남)", text))


def preexisting_ip_issue(out: dict[str, Any], paras: list[dict[str, Any]], ours: list[str], theirs: list[str],
                         o: str, t: str, provider: bool) -> dict[str, Any] | None:
    if not provider:
        return None
    ip = [p for p in paras if re.search(r"지식재산|저작권|권리의\s*귀속|산출물|결과물", p.get("title") or "")]
    th = "|".join(map(re.escape, theirs))
    own = None
    for p in ip:
        for s in _sentences(p["text"]):
            if re.search(r"지식재산권|저작권|소유권|일체의\s*권리", s) and re.search(rf"{_Q}(?:{th}){_Q}\s*(?:에게|에)\s*(?:모두\s*)?귀속", s):
                own = (p, s)
                break
        if own:
            break
    if own is None:
        return None
    p, s = own
    if _carved(_s(p["text"]), o):
        return None
    pk = _key(p["text"])
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        tk = _key(rw.get("target_text"))
        if tk and tk in pk and _carved(_s(rw.get("replacement_text")), o):
            return None   # 엔진이 같은 항의 다른 문장에 이미 유보 단서를 넣었다
    term_m = re.search(r"\(이하\s*([“\"][^”\"]{1,15}[”\"])\s*\)", s)
    term = term_m.group(1) if term_m else "결과물"
    add = _REQ(f" 다만, {_j(o, '이가')} 이 계약 체결 전부터 보유하거나 이 계약과 무관하게 개발한 디자인, 도면, 데이터, 소프트웨어, "
           f"노하우, 상표 등 지식재산(이하 “기보유 지식재산”)은 {term}에 포함되더라도 {o}에게 귀속되며, {_j(t, '은는')} 이 계약의 "
           f"목적 범위에서 이를 비독점적으로 이용할 수 있다. 또한 {_j(o, '이가')} 과업 수행 과정에서 습득한 일반적인 지식, 경험 및 "
           f"노하우를 {t}의 비밀정보를 사용하지 않는 범위에서 다른 업무에 이용하는 것은 제한되지 아니한다.")
    # 엔진이 같은 문장을 이미 고쳤으면 그 수정 문구에 단서를 붙인다(같은 문장을 두 수정이 바꾸면 하나가 빠진다)
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        if _s(rw.get("target_text")).strip() and _targeted({"issues": [it]}, s):
            if not _carved(_s(rw.get("replacement_text")), o):
                rw["replacement_text"] = _s(rw.get("replacement_text")).rstrip() + add
            return None
    return _issue(
        id="IP-PRE", title=f"{o}의 기존 디자인·도면·데이터까지 {t}에게 귀속될 수 있음", clause_path=_path(p),
        clause_title=p.get("title") or "", risk="HIGH", action_type="필수수정", quote=s,
        current=f"{_path(p)}는 납품물에 대한 일체의 지식재산권을 {t}에게 귀속시키고, {o}가 원래 가진 자산을 따로 빼지 않는다.",
        problem=(f"납품물에 {o}의 기존 표준 디자인·도면·데이터·템플릿이 들어가면 그 권리까지 {t}에게 넘어가 다른 고객 업무에 "
                 "쓰지 못하거나 침해 주장을 받을 수 있다. 과업에서 얻은 일반 노하우의 사용도 다툼이 된다. (회사 기준: 지식재산권 상실)"),
        action=("귀속 조항에 기보유 지식재산 유보와 비독점 이용 허락, 일반 노하우 사용 자유를 단서로 붙인다. 법무 승인 필요. "
                "실익: 핵심 자산(디자인·도면·데이터)과 영업 자유 보전. 수용 가능성: 높음 — 용역 계약의 통상 단서. "
                "양보안: 기보유 지식재산의 목록을 별첨으로 특정한다. "
                "상대방 사유: 과업 결과물의 권리는 그대로 귀속시키되, 계약 전부터 보유한 자산의 귀속을 명확히 하고자 합니다."),
        rewrite={"target_text": s, "replacement_text": s + add, "location": _path(p)},
    )


# ── 4. 발견한 날부터 기산하는 하자기간 ───────────────────────────────────

def open_warranty_issue(out: dict[str, Any], paras: list[dict[str, Any]], o: str, t: str,
                        provider: bool) -> dict[str, Any] | None:
    if not provider:
        return None
    for p in paras:
        for s in _sentences(p["text"]):
            if not (_RX_OPEN_START.search(s) and re.search(r"하자|보증|담보", s)) or _targeted(out, s):
                continue
            period = "하자보증기간" if "하자보증기간" in p["text"] or "하자보증기간" in s else "보증기간"
            repl = (f"목적물의 하자가 그 성질상 검사 당시 발견하기 어려운 것인 경우에도, {_j(o, '은는')} {period} 내에 "
                    f"{_j(t, '이가')} 서면으로 통지한 하자에 대하여만 책임을 진다.")
            return _issue(
                id="WAR-OPEN", title="하자보증기간이 '하자를 발견한 날부터' 시작해 끝나지 않음", clause_path=_path(p),
                clause_title=p.get("title") or "", risk="HIGH", action_type="필수수정", quote=s,
                current=f"{_path(p)}는 숨은 하자의 보증기간을 {_j(t, '이가')} 하자를 발견한 날부터 센다.",
                problem=("발견한 날이 기준이면 납품 후 몇 년이 지나도 그때부터 다시 보증기간이 시작돼 책임 기간이 사실상 "
                         "끝나지 않는다. 보증기간을 정한 의미가 없어진다."),
                action=("발견일 기산을 지우고 정해진 보증기간 내에 통지된 하자만 책임지게 한다. 실익: 책임 기간 확정. "
                        "수용 가능성: 높음 — 보증기간 조항과 맞추는 것. 양보안: 숨은 하자에 한해 보증기간을 [ ]개월 연장한다. "
                        "상대방 사유: 하자보증기간 조항과 기산점을 일치시켜 책임 기간을 명확히 하고자 합니다."),
                rewrite={"target_text": s, "replacement_text": repl, "location": _path(p)},
            )
    return None


# ── 5. 과업 성격과 맞지 않는 보증·보험 ──────────────────────────────────

def _doc_scope(contract_text: str) -> bool:
    text = _s(contract_text)
    m = _RX_SCOPE_HEAD.search(text)
    region = text[m.start():] if m else text
    pos = {x.group(0) for x in _RX_DOC_SCOPE.finditer(region)}
    return len(pos) >= 2 and not _RX_FIELD_SCOPE.search(region)


def security_scope_issue(out: dict[str, Any], paras: list[dict[str, Any]], contract_text: str, ours: list[str],
                         theirs: list[str], o: str, t: str, provider: bool) -> dict[str, Any] | None:
    if not provider or not _doc_scope(contract_text):
        return None
    hits: list[str] = []
    for p in paras:
        if any(_RX_SECURITY.search(s) and _ours_first(s, ours, theirs) and re.search(r"제공|가입|제출", s)
               for s in _sentences(p["text"])):
            whole = re.search(r"보증|보험", p.get("title") or "")
            path = f"제{p['article']}조" if whole else (f"제{p['article']}조 제{'①②③④⑤⑥⑦⑧⑨⑩'.index(p['mark']) + 1}항"
                                                       if p.get("mark") in "①②③④⑤⑥⑦⑧⑨⑩" and p.get("mark") else f"제{p['article']}조")
            if path not in hits and not any(h == f"제{p['article']}조" for h in hits):
                hits.append(path)
    if not hits:
        return None
    for it in out.get("issues") or []:
        repl = _s((it.get("rewrite") or {}).get("replacement_text"))
        if re.search(r"보증|보험", repl) and re.search(r"적용하지\s*(?:아니|않)|면제|제공하지\s*아니", repl):
            return None
    nums = [int(p["article"]) for p in paras if re.fullmatch(r"\d+", _s(p.get("article")))]
    if not nums:
        return None
    last = max(nums)
    listed = ", ".join(hits)
    repl = (f"이 계약의 과업은 시공·설치 등 현장 작업을 포함하지 아니하는 용역이므로 {_j(listed, '은는')} 적용하지 아니한다. "
            f"{_j(t, '은는')} 이를 이유로 대금의 지급을 보류하지 아니한다.")
    return _issue(
        id="SEC-SCOPE", title="과업 성격(문서·자문형 용역)과 맞지 않는 보증보험·보험 가입 의무", clause_path=f"제{last + 1}조",
        clause_title="특약", risk="MEDIUM", action_type="권장수정", missing_clause=True, quote="",
        current=f"{_j(listed, '은는')} {_j(o, '이가')} 계약이행·하자 보증보험증권이나 배상책임보험을 내도록 하고, 일부는 미제공 시 대금 지급 보류 사유다.",
        problem=("상대방 표준 양식이 공사·제조형 거래를 전제로 둔 조항이다. 현장 작업이 없는 용역에서는 보험료·발급 비용만 들고, "
                 "제공하지 않으면 대금 지급이 보류되거나 계약 위반이 될 수 있다."),
        action=(f"특약으로 {listed}를 적용 제외하고 이를 이유로 한 지급 보류를 막는다. 과업에 현장 작업이 들어가면 이 쟁점은 "
                "빼고 보험 범위만 확인한다. 실익: 불필요한 비용과 지급 보류 사유 제거. 수용 가능성: 높음 — 과업 성격상 실익 "
                "없는 조항. 양보안: 보증보험은 상대방이 서면으로 요청한 경우에만 내고 발급 수수료는 대금에 가산한다. "
                "상대방 사유: 본 과업은 현장 작업이 없는 문서 형태의 용역이어서 공사·제조형 보증·보험 조항의 적용을 제외하고자 합니다."),
        rewrite={"target_text": "", "replacement_text": repl, "location": f"제{last}조 뒤에 제{last + 1}조 신설"},
    )


# ── 6. 우리만 지는 비밀유지·실적 표시 금지 ────────────────────────────

def confidentiality_issues(out: dict[str, Any], paras: list[dict[str, Any]], ours: list[str], theirs: list[str],
                           o: str, t: str, provider: bool) -> list[dict[str, Any]]:
    res: list[dict[str, Any]] = []
    conf = [p for p in paras if re.search(r"비밀", p.get("title") or "")]
    if not conf:
        return res
    th = "|".join(map(re.escape, theirs))
    # 상대방도 비밀유지 의무를 지는 문장이 있으면 이미 상호 구조다
    if any(re.match(rf"\s*{_Q}(?:{th}){_Q}\s*(?:은|는|와|과|및)", s) or re.search(r"각\s*당사자|양\s*당사자", s)
           for p in conf for s in _sentences(p["text"])):
        return res
    for p in conf:
        for s in _sentences(p["text"]):
            m = re.match(rf"\s*({_Q}(?:{'|'.join(map(re.escape, ours))}){_Q})\s*(?:은|는)\s", s)
            if not m or "상대방" not in s or _targeted(out, s) or not re.search(r"비밀정보|누설|공개", s):
                continue
            new = (s[:m.start(1)] + m.group(1) + ("과" if _has_jong(m.group(1)) else "와")
                   + f" {_j(t, '은는')} " + s[m.end():].lstrip())
            res.append(_issue(
                id="CONF-MUTUAL", title="비밀유지 의무를 우리만 짐(상대방이 받은 우리 정보는 보호되지 않음)",
                clause_path=_path(p), clause_title=p.get("title") or "", risk="MEDIUM", action_type="권장수정", quote=s,
                current=f"{_path(p)}는 '상대방이 제공한' 정보를 비밀로 하면서 의무자는 {o}만으로 정한다.",
                problem=(f"{_j(o, '이가')} 제공하는 가격·도면·제안·내부 자료는 {t}에게 아무 비밀유지 의무가 없어 제3자에게 "
                         "흘러가도 계약상 책임을 물을 수 없다."),
                action=("비밀유지 의무를 양 당사자 의무로 바꾼다. 실익: 우리가 낸 견적·디자인·노하우 보호. "
                        "수용 가능성: 높음 — 정의 문구가 이미 '상대방' 으로 상호 구조다. 양보안: 상대방 의무는 우리가 비밀로 "
                        "표시한 자료로 한정한다. 상대방 사유: 정의 조항이 '상대방이 제공한 정보' 로 되어 있어 의무 주체도 "
                        "양 당사자로 맞추고자 합니다."),
                rewrite={"target_text": s, "replacement_text": new, "location": _path(p)},
            ))
            break
        if res:
            break
    if provider:
        for p in conf:
            for s in _sentences(p["text"]):
                if (_ours_first(s, ours, theirs) and re.search(r"상호|상표|로고|명칭", s)
                        and re.search(r"사용하여서는\s*안|사용할\s*수\s*없|사용하지\s*못|사용하여서는\s*아니", s)
                        and not re.search(r"실적|포트폴리오|레퍼런스", p["text"]) and not _targeted(out, s)):
                    add = (f" 다만, {_j(o, '은는')} 이 계약에 따른 과업의 수행 사실, {t}의 상호와 과업의 개요를 회사소개서, "
                           f"포트폴리오, 홈페이지 등 자신의 실적 소개 용도로 사용할 수 있으며, 결과물의 내용이나 이미지를 함께 "
                           f"게재하려는 때에는 {t}의 사전 서면(이메일 포함) 승인을 받는다.")
                    res.append(_issue(
                        id="CONF-PORT", title="과업 수행 사실을 실적으로도 쓸 수 없음", clause_path=_path(p),
                        clause_title=p.get("title") or "", risk="LOW", action_type="권장수정", quote=s,
                        current=f"{_path(p)}는 {_j(o, '이가')} {t}의 상호를 어떤 방식으로도 쓰지 못하게 한다.",
                        problem="수행 실적을 회사소개서·제안서에 적는 것까지 막혀 영업 자료로 쓸 수 없다.",
                        action=("과업 수행 사실과 상호의 실적 표시를 허용하고, 결과물 이미지는 사전 승인을 받게 한다. "
                                "실익: 영업 실적 활용. 수용 가능성: 보통 — 비밀정보는 빼고 승인 절차를 둔다. "
                                "양보안: 상호 표시도 사전 서면 승인 후로 한다. 상대방 사유: 비밀정보를 제외한 범위에서 "
                                "수행 실적을 소개할 수 있도록 명확히 하고자 합니다."),
                        rewrite={"target_text": s, "replacement_text": s + _REQ(add), "location": _path(p)},
                    ))
                    return res
    return res


def _has_jong(word: str) -> bool:
    ch = str(word or "").strip("“”\"'‘’")[-1:] or " "
    return "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0


# ── 7. 해제·해지 시 이행분 대금 정산 ─────────────────────────────────────

def termination_settlement_issue(out: dict[str, Any], paras: list[dict[str, Any]], o: str, t: str,
                                 provider: bool) -> dict[str, Any] | None:
    """제공자인 우리가 해지 때 이미 한 일의 대금을 받을 근거가 있는가."""
    if not provider:
        return None
    term = [p for p in paras if re.search(r"해제|해지", p.get("title") or "")]
    if not term:
        return None
    art = term[0]["article"]
    body = " ".join(p["text"] for p in paras if p["article"] == art)
    if re.search(r"정산|이행된\s*부분|기성|수행한\s*(?:업무|부분)", body):
        return None
    if any(re.search(r"정산|이행된\s*부분|수행한\s*(?:업무|부분)", _s((it.get("rewrite") or {}).get("replacement_text")))
           and str(it.get("clause_path") or "").startswith(f"제{art}조") for it in out.get("issues") or []):
        return None
    last = [p for p in paras if p["article"] == art][-1]
    sents = _sentences(last["text"])
    if not sents or _targeted(out, sents[-1]):
        return None
    add = (f" 이 계약이 해제 또는 해지된 경우 양 당사자는 해제·해지일까지 이행된 부분에 대한 대금을 정산하며, "
           f"{_j(t, '이가')} 이미 지급한 대금 중 이행되지 않은 부분에 해당하는 금액은 해제·해지일부터 14일 이내에 반환한다. "
           f"다만, {t}의 귀책사유로 해제 또는 해지된 경우 {_j(t, '은는')} 해제·해지일까지 {_j(o, '이가')} 수행한 업무에 대한 "
           f"대금과 이미 지출한 비용을 지급한다.")
    return _issue(
        id="PAY-TERM", title="해제·해지 때 이미 수행한 업무의 대금 정산 근거가 없음", clause_path=_path(last),
        clause_title=last.get("title") or "", risk="MEDIUM", action_type="권장수정", quote=sents[-1],
        current=f"제{art}조는 해제·해지 사유와 효과만 정하고, 그때까지 {_j(o, '이가')} 한 업무의 대금을 어떻게 정산하는지 정하지 않는다.",
        problem=(f"중도에 계약이 끝나면 {_j(o, '이가')} 이미 투입한 인력·비용의 대가를 받을 근거가 약하고, 상대방 사정으로 끝나도 "
                 "대금 전부를 받지 못할 수 있다."),
        action=("해제·해지 효과에 이행분 정산과 상대방 귀책 시 수행분 대금·지출 비용 지급을 붙인다. 제안값: 반환 기한 14일. "
                "실익: 중도 종료 시 수행분 대금 회수. 수용 가능성: 높음 — 상호 정산 원칙. 양보안: 상대방 귀책 시 지출 비용은 "
                "증빙한 실비로 한정한다. 상대방 사유: 중도 종료 시 양측의 정산 기준을 명확히 하여 분쟁을 예방하고자 합니다."),
        rewrite={"target_text": sents[-1], "replacement_text": sents[-1] + _REQ(add), "location": _path(last)},
    )


# ── 진입점 ───────────────────────────────────────────────────────────────

def exposure_issues(out: dict[str, Any], contract_text: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    from runtime.review.direction_gate import expand_labels, resolve_party_label

    o = resolve_party_label(_s((out.get("our_party") or {}).get("label")), contract_text)
    t = resolve_party_label(_s(out.get("counterparty_label")), contract_text)
    if not o or not t or o == t or o not in _s(contract_text) or t not in _s(contract_text):
        return out, []

    ours = expand_labels([o], contract_text)
    theirs = [x for x in expand_labels([t], contract_text) if x not in ours]
    paras = paragraphs(contract_text)
    provider = we_are_provider(contract_text, o, t)
    _PAIRS.set([(o, _quoted(o, contract_text)), (t, _quoted(t, contract_text))])
    out = fix_cap_carveouts(out, provider)
    extra: list[dict[str, Any]] = []
    extra += penalty_issues(out, paras, ours, theirs, o, t)
    extra += damages_issues(out, paras, ours, theirs, o, t)
    for f in (lambda: cap_issue(out, paras, contract_text, ours, o, t, provider),
              lambda: preexisting_ip_issue(out, paras, ours, theirs, o, t, provider),
              lambda: open_warranty_issue(out, paras, o, t, provider),
              lambda: security_scope_issue(out, paras, contract_text, ours, theirs, o, t, provider),
              lambda: termination_settlement_issue(out, paras, o, t, provider)):
        it = f()
        if it:
            extra.append(it)
    extra += confidentiality_issues(out, paras, ours, theirs, o, t, provider)
    for it in extra:
        rw = it.get("rewrite") or {}
        if rw.get("replacement_text") and not rw.get("target_text"):
            rw["replacement_text"] = _REQ(rw["replacement_text"])
        elif rw.get("replacement_text"):
            tgt = _s(rw.get("target_text"))
            rep = _s(rw["replacement_text"])
            # 원문을 그대로 둔 앞부분은 손대지 않고, 새로 쓴 부분만 계약서 표기로 맞춘다
            head = tgt if rep.startswith(tgt) else ""
            rw["replacement_text"] = head + _REQ(rep[len(head):])
    return out, extra


def ensure_exposure(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    out, extra = exposure_issues(out, contract_text)
    if not extra:
        return out
    return {**out, "issues": list(out.get("issues") or []) + extra}
