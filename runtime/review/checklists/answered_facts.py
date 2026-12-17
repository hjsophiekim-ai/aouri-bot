"""사업부가 이미 답한 사실은 다시 묻지 않고 계약서에 바로 반영한다 — 결정적 보정.

2026-12-17 실측(해외 디자인 에이전시 계약): 사전 질문에 사업부가 "국내 법인인 (주)가나, 상대방은 ○○ ApS" 라고 답했는데
엔진은 표지의 "Legal entity to be confirmed" 를 고치지 않고 "가나 측 법인명과 상대방 법인을 서명 전에 확정할 수 있습니까?"
라고 다시 물었다. 사내변호사는 받은 답을 곧바로 계약서에 적고, 남은 것(상대방 등록번호·주소 등)만 묻는다.

하는 일
  1) 답변에서 확정된 법인명(국내: (주)·㈜·주식회사, 해외: ApS·AB·GmbH·Ltd·Inc·LLC 등)을 뽑는다.
  2) 계약서의 "법인 미정 / legal entity to be confirmed" 문구를 확정된 우리 법인명으로 바꾸는 쟁점을 낸다.
     영문 계약은 그룹 계열사 표(group_entities)의 영문 법인명을 쓴다. 표에 없으면 지어내지 않는다.
  3) 상대방 법인이 "A or B" 로 두 곳 적혀 있고 답변이 A 로 확정했으면 B 를 지운다.
  4) 확인 질문·계약 외 조치 중 이미 답한 법인 확정을 다시 묻는 것은 빼고, 등록번호·주소·서명권자처럼 남은 것만 남긴다.
"""
from __future__ import annotations

import re
from typing import Any

ISSUE_PREFIX = "ENT"

_KO_FORM = r"(?:\(주\)|㈜|주식회사)"
#: "(주)가나"·"주식회사 가나"(앞) 을 먼저 보고, 없을 때만 "가나(주)"·"가나 주식회사"(뒤) 를 본다 — "법인인 (주)가나" 의
#: '법인인' 을 이름으로 읽지 않게(2026-12-17)
_RX_KO_PREFIX = re.compile(rf"{_KO_FORM}\s*([가-힣A-Za-z0-9]{{2,20}})")
_RX_KO_SUFFIX = re.compile(r"([가-힣A-Za-z0-9]{2,20})(?:\(주\)|㈜|\s*주식회사)")
_FOREIGN_SUFFIX = (r"(?:ApS|A/S|AB|AS|Oy|GmbH|AG|S\.?A\.?S?|S\.?r\.?l\.?|B\.?V\.?|N\.?V\.?|Pte\.?\s*Ltd\.?|Co\.,?\s*Ltd\.?"
                   r"|Ltd\.?|Limited|Inc\.?|LLC|LLP|Corp\.?|K\.?K\.?|Pty\.?\s*Ltd\.?)")
_RX_FOREIGN_ENTITY = re.compile(rf"\b([A-Z][A-Za-z0-9&\-]*(?:\s+[A-Z][A-Za-z0-9&\-]*){{0,3}})\s+({_FOREIGN_SUFFIX})(?![A-Za-z])",
                                re.I)
#: 계약서의 법인 미확정 표기
_RX_PENDING_ENTITY = re.compile(
    r"(?:legal\s+)?entity\s+(?:is\s+)?to\s+be\s+(?:confirmed|determined|agreed|decided)"
    r"|(?:계약\s*)?법인(?:명)?\s*(?:은|:|：)?\s*(?:미정|미확정|추후\s*(?:확정|결정))", re.I)
#: 이미 답한 법인 확정을 다시 묻는 질문
_RX_REASK = re.compile(r"법인명|등기상\s*(?:명칭|법인)|당사자\s*표시|계약\s*(?:당사자|법인)|측\s*법인|어느\s*법인|법인\s*\(|"
                       r"legal\s+entity", re.I)
_RX_REMAINING = re.compile(r"주소|등록\s*번호|CVR|사업자\s*(?:등록)?\s*번호|법인\s*번호|서명\s*(?:자|권자)|대표자")


_NOT_NAMES = frozenset({"법인", "법인인", "회사", "회사인", "국내", "해외", "상대방", "우리", "당사", "계열사", "입니다"})


def _answer_text(answers: dict[str, Any] | None, review_focus: str = "") -> str:
    vals = [str(v) for v in (answers or {}).values() if str(v or "").strip()]
    tail = str(review_focus or "").partition("[사용자 확인 답변]")[2]
    return "\n".join([*vals, tail])


def confirmed_entities(answers: dict[str, Any] | None, review_focus: str = "") -> dict[str, list[str]]:
    """답변에 적힌 법인명. {'ko': ['가나', …], 'foreign': ['Dara ApS', …]}"""
    text = _answer_text(answers, review_focus)
    def clean(names: list[str]) -> list[str]:
        out = [re.sub(r"(?:입니다|이며|이고|이고요|와|과|이|가|은|는|을|를|로|으로|에서)$", "", n) for n in names]
        # 조사·어미만 남은 것("(주)이고" → '')과 일반어는 이름이 아니다
        return [n for n in out if len(n) >= 2 and n not in _NOT_NAMES]

    ko = clean(_RX_KO_PREFIX.findall(text)) or clean(_RX_KO_SUFFIX.findall(text))
    foreign = [f"{m.group(1).strip()} {m.group(2).strip()}" for m in _RX_FOREIGN_ENTITY.finditer(text)]
    return {"ko": list(dict.fromkeys(n for n in ko if len(n) >= 2)), "foreign": list(dict.fromkeys(foreign))}


def _is_english(text: str) -> bool:
    latin = len(re.findall(r"[A-Za-z]", text))
    hangul = len(re.findall(r"[가-힣]", text))
    return latin > 3 * max(hangul, 1)


def _our_legal_name(ko_names: list[str], contract_text: str) -> str:
    """확정된 우리 법인명을 계약서 언어로. 영문 계약은 계열사 표의 영문 법인명만 쓴다(추측 금지)."""
    from runtime.review.group_entities import resolve_entity

    english = _is_english(contract_text)
    for n in ko_names:
        ent = resolve_entity(n)
        if ent is not None:
            name = ent.legal_name_en if english else ent.legal_name_ko
            if name:
                return name
        elif not english:
            return f"주식회사 {n}"
    return ""


def _covered(out: dict[str, Any], phrase: str) -> bool:
    key = re.sub(r"\s+", "", phrase).lower()
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        blob = re.sub(r"\s+", "", " ".join(str(x or "") for x in (it.get("quote"), rw.get("target_text")))).lower()
        if key and key in blob:
            return True
    return False


def _strip_reasks(items: list[Any], *, field: str | None = None) -> list[Any]:
    out: list[Any] = []
    for it in items:
        txt = str(it.get(field) if field else it or "")
        if not _RX_REASK.search(txt):
            out.append(it)
            continue
        if _RX_REMAINING.search(txt):
            rest = "상대방 법인의 등록번호·주소와 서명권자를 받아 계약서 당사자란·서명란에 적어 주세요."
            out.append({**it, field: rest} if field else rest)
        # 법인 확정만 묻는 질문은 뺀다 — 이미 답했다
    seen: set[str] = set()
    uniq = []
    for it in out:
        k = str(it.get(field) if field else it)
        if k not in seen:
            seen.add(k)
            uniq.append(it)
    return uniq


def answered_fact_issues(out: dict[str, Any], contract_text: str, ents: dict[str, list[str]]) -> list[dict[str, Any]]:
    text = contract_text or ""
    issues: list[dict[str, Any]] = []
    m = _RX_PENDING_ENTITY.search(text)
    ours = _our_legal_name(ents["ko"], text) if m else ""
    if m and ours and not _covered(out, m.group(0)):
        english = _is_english(text)
        repl = f"Legal entity: {ours}" if english else f"법인: {ours}"
        issues.append({
            "id": f"{ISSUE_PREFIX}-01",
            "title": "당사자 법인이 미확정으로 남아 있음 — 사업부가 확정한 법인명으로 정정",
            "clause_path": "당사자",
            "clause_title": "",
            "risk": "HIGH",
            "action_type": "필수수정",
            "missing_clause": False,
            "quote": m.group(0),
            "current": f"계약서 당사자 표시에 '{m.group(0)}' 이 남아 있다. 사업부는 계약 법인을 {ents['ko'][0]}(으)로 답했다.",
            "problem": ("계약상 권리·의무는 법인에 귀속된다. 법인이 미확정이면 대금 지급 주체·책임 주체·소송 상대가 특정되지 않고, "
                        "그룹명·브랜드명만 남으면 서명 후 당사자 표시 정정부터 다투게 된다."),
            "action": (f"이미 확정된 사실이므로 다시 묻지 않고 '{ours}' 로 적는다. 실익: 당사자 특정. 수용 가능성: 높음 — 표기 정정. "
                       "양보안: 양보 불가. 상대방 사유: 사업부가 확정한 계약 법인명을 계약서에 반영합니다."),
            "rewrite": {"target_text": m.group(0), "replacement_text": repl, "location": "당사자 표시"},
            "outside_actions": [],
            "compliance_basis": "",
        })
    # 상대방 법인이 "A or B" 로 두 곳 — 답변이 A 로 확정했으면 B 를 뺀다
    for fe in ents["foreign"]:
        core = re.escape(fe.split()[0])
        rx = re.compile(rf"({core}\s+{_FOREIGN_SUFFIX})\s+(?:or|and/or|또는)\s+({core}[A-Za-z\s]*?\s+{_FOREIGN_SUFFIX})(?![A-Za-z])",
                        re.I)
        mm = rx.search(text)
        if not mm:
            continue
        conf_suffix = fe.split()[-1].lower().replace(".", "")
        first, second = (re.sub(r"\s+", " ", g).strip() for g in (mm.group(1), mm.group(2)))
        keep = first if first.split()[-1].lower().replace(".", "") == conf_suffix else (
            second if second.split()[-1].lower().replace(".", "") == conf_suffix else "")
        if not keep or _covered(out, mm.group(0)):
            continue
        drop = second if keep == first else first
        issues.append({
            "id": f"{ISSUE_PREFIX}-02",
            "title": f"상대방 법인이 두 곳({first} / {second})으로 적혀 책임 주체가 불분명 — 확정된 {keep} 하나로 정리",
            "clause_path": "당사자",
            "clause_title": "",
            "risk": "HIGH",
            "action_type": "필수수정",
            "missing_clause": False,
            "quote": re.sub(r"\s+", " ", mm.group(0)),
            "current": f"계약서는 '{mm.group(0)}' 로 적어 어느 법인이 이행·배상 책임을 지는지 정하지 않았다. 사업부는 {fe} 로 답했다.",
            "problem": "상대방이 두 법인 중 하나로 정해 두지 않으면 하자·손해배상을 누구에게 청구할지 다툼이 되고 집행 국가도 달라진다.",
            "action": (f"'{drop}' 을 지우고 '{keep}' 만 남긴다. 실익: 책임 주체 특정. 수용 가능성: 높음 — 상대방이 이미 밝힌 체결 법인. "
                       "양보안: 다른 법인이 수행하면 연대책임. 상대방 사유: 체결 법인과 책임 법인을 일치시키기 위한 정리입니다."),
            "rewrite": {"target_text": re.sub(r"\s+", " ", mm.group(0)), "replacement_text": keep, "location": "당사자 표시"},
            "outside_actions": [],
            "compliance_basis": "",
        })
        break
    return issues


def ensure_answered_facts(out: dict[str, Any], contract_text: str, answers: dict[str, Any] | None,
                          review_focus: str = "") -> dict[str, Any]:
    ents = confirmed_entities(answers, review_focus)
    if not (ents["ko"] or ents["foreign"]):
        return out
    extra = answered_fact_issues(out, contract_text, ents)
    new = {**out, "issues": list(out.get("issues") or []) + extra}
    new["confirm_questions"] = _strip_reasks(list(out.get("confirm_questions") or []))
    new["issues"] = [{**it, "outside_actions": _strip_reasks(list(it.get("outside_actions") or []), field="what")}
                     if it.get("outside_actions") else it for it in new["issues"]]
    return new
