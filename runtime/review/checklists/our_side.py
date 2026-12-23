"""우리 쪽 방향·결과물 정확성 점검 — 모든 계약(2026-12-18).

실측(전대차, 우리=전대인): 엔진이
  · "전대인의 동의 하에" 를 "전대인과 전차인이 합의하는 경우" 로(우리 단독 동의권을 상호 합의로) 근거 없이 바꾸고
  · 협의 불성립 시 3% 인상을 "3% 또는 원임대차 증액률 중 낮은 비율" 로 우리 몫을 줄이고
  · "⑤ 기타 …" 를 "③ 기타 …" 로 고쳐 호 번호가 ①②④③ 이 되고
  · 문제 설명에 "1차 검토는 ⑤호만 고쳤다" 같은 검토 과정 말을 남기고
  · 주민등록번호 전체를 낮음 등급으로만 다뤘다.
여기서 코드로 잡는다. 약화 수정은 시니어 재검토에 "법이 정말 그만큼 요구하는지, 우리 이익을 지키는 대안은 없는지" 를 묻고
(같은 원문 문장을 다시 쓰면 그 문구로 바꾼다), 근거 법령도 없이 약화만 남은 수정은 걷어 낸다.
"""
from __future__ import annotations

import re
from typing import Any

_I = re.I


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _k(s: str) -> str:
    return re.sub(r"\s+", "", _s(s))


def _our_names(out: dict[str, Any], text: str) -> list[str]:
    from runtime.review.checklists.deal_operations import _our_names as names

    return names(out, text, short=True)


def _name_rx(n: str) -> str:
    """호칭 정규식 — 한 글자 호칭("을")은 따옴표로 감싸였거나 앞이 한글이 아닐 때만(조사 '을' 과 구분)."""
    return rf"(?<![가-힣])[“\"'‘]?{re.escape(n)}[”\"'’]?" if len(n) == 1 else re.escape(n)


_CONSENT = r"(?:의|측의)?\s*(?:사전\s*)?(?:서면\s*)?(?:동의|승인|승낙|허락|지정|결정)"
_MUTUAL = re.compile(r"합의|협의|상호|쌍방|양\s*당사자")
#: 우리 몫(금액·비율)에 상한을 새로 씌우는 표현
_CAP = re.compile(r"중\s*(?:낮은|적은|작은)|(?:을|를)\s*초과(?:하지|할\s*수)|범위\s*(?:내|안)에서|한도로|이내로\s*(?:한다|제한)")
_INCOME = re.compile(r"인상|증액|전대료|차임|임대료|사용료|이용료|수수료")
_MONEY_UP = re.compile(r"인상|증액|가산|배액|위약|지연\s*(?:손해|이자)|연체\s*이자|손해\s*배상|전대료|차임|임대료|대금|수수료")
#: 상대방 책임에 귀책 요건을 새로 붙이는 표현
_FAULT = re.compile(r"귀책\s*사유로|고의\s*(?:또는|나|·)\s*(?:중\s*)?과실로|책임\s*있는\s*사유로")


def weakening(out: dict[str, Any], contract_text: str) -> list[dict[str, str]]:
    """우리 권리를 줄이는 수정 문구. [{id, kind, target, replacement, basis}]"""
    ours = _our_names(out, contract_text)
    from runtime.review.checklists.deal_operations import we_pay

    receiving = not we_pay(out, contract_text)
    from runtime.review.checklists.deal_operations import subject_rx

    o_rx = subject_rx(ours)
    res: list[dict[str, str]] = []
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        t, r = _s(rw.get("target_text")), _s(rw.get("replacement_text"))
        if not t.strip() or not r.strip():
            continue
        kind = ""
        for n in ours:
            rx = re.compile(_name_rx(n) + _CONSENT)
            # "전대인의 승낙 유무와 무관하게" 처럼 우리 동의가 필요 없다는 문장은 동의권이 아니다
            m = rx.search(t)
            if m and re.match(r"\s*(?:유무|여부|와|과)?\s*(?:와|과)?\s*(?:무관|관계\s*없|상관\s*없|불구)", t[m.end():]):
                continue
            kept = re.search(_name_rx(n) + r"[^.\n]{0,25}?(?:동의|승인|승낙|허락|지정|결정)", r)
            if m and not kept:
                kind = "우리 단독 동의·승인권을 없애거나 상호 합의로 바꿈"
                break
        # 우리가 받을 돈(전대료·대금 인상 등)에 씌운 상한만 — 손해배상·지체상금 상한은 우리 책임을 줄이는 쪽일 수 있다
        # (2026-12-18 실측: 수급인인 우리의 지체상금 상한을 '우리 몫 축소' 로 읽어 걷어 냄)
        if not kind and receiving and _INCOME.search(t) and _CAP.search(r) and not _CAP.search(t) \
                and not (o_rx and o_rx.search(t)):
            kind = "우리가 받을 금액·비율에 상한을 새로 씌움"
        if not kind and _FAULT.search(r) and not _FAULT.search(t) and not (o_rx and o_rx.search(t)) \
                and not any(re.search(_name_rx(n) + r"\s*(?:의|이|가|은|는)?\s*(?:자신의\s*)?(?:" + _FAULT.pattern + ")", r)
                            for n in ours):
            kind = "상대방 책임에 귀책 요건을 새로 붙임"
        if kind:
            res.append({"id": _s(it.get("id")), "kind": kind, "target": t, "replacement": r,
                        "basis": _s(it.get("compliance_basis")).strip()})
    return res


def direction_focus(flags: list[dict[str, str]]) -> str:
    """시니어 재검토 지시에 붙일 문단."""
    if not flags:
        return ""
    rows = "\n".join(f"- [{f['id']}] {f['kind']} — 근거: {f['basis'] or '(없음)'}\n  원문: {f['target'][:160]}\n"
                     f"  수정: {f['replacement'][:200]}" for f in flags)
    return ("\n[우리 쪽 방향 점검 — 절차 지침 원칙 2·8·29] 아래 수정 문구는 우리 권리를 줄인다. 하나씩 판단하라: ① 적은 근거 법령이 "
            "이 거래 사실에 실제로 적용되고 정말 그만큼 줄이라고 요구하는가 ② 같은 목적(법 위반 해소)을 이루면서 우리 이익을 더 지키는 "
            "적법한 대안은 없는가(예: 인상률을 낮추기보다 원계약 인상·비용 상승을 객관 증액 사유로, 우리 동의권은 유지하고 거절 사유만 "
            "합리적으로). 법이 요구하지 않거나 더 나은 대안이 있으면 그 원문 문장을 `target_text` 로 그대로 복사해 다시 쓴 쟁점을 "
            "issues 에 넣어라 — 같은 원문 문장의 수정은 새 문구로 바뀐다. 법령상 꼭 필요한 축소면 `compliance_basis` 에 조문을 적고 "
            "action 에 '우리 영향: 약화 — 법령상 최소한' 과 이유를 쓴다. 우리 권리를 지키는 원문이 적법하면 issues 에 "
            "`action_type` '현행 유지' 로 같은 target_text 와 원문 그대로의 replacement_text 를 넣어 수정을 되돌린다.\n" + rows)


def supersede(out: dict[str, Any], extra: dict[str, Any], flagged: set[str]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """재검토가 약화 수정과 같은 원문 문장을 다시 썼으면 그 문구로 바꾼다. (out, 남은 extra, 바꾼 id)"""
    if not flagged:
        return out, extra, []
    idx = {_k((i.get("rewrite") or {}).get("target_text")): n for n, i in enumerate(out.get("issues") or [])
           if _s(i.get("id")) in flagged and _k((i.get("rewrite") or {}).get("target_text"))}
    issues = [dict(i) for i in out.get("issues") or []]
    rest, done = [], []
    for it in extra.get("issues") or []:
        tk = _k((it.get("rewrite") or {}).get("target_text"))
        n = idx.get(tk)
        if n is None:
            rest.append(it)
            continue
        old = issues[n]
        if _s(it.get("action_type")) == "현행 유지" or _k((it.get("rewrite") or {}).get("replacement_text")) == tk:
            issues[n] = {**old, "_reverted": True}     # 원문 유지 — 약화 수정을 되돌린다
        else:
            issues[n] = {**old, "rewrite": {**(old.get("rewrite") or {}), **(it.get("rewrite") or {})},
                         "compliance_basis": _s(it.get("compliance_basis")),
                         "action": _s(it.get("action")) or _s(old.get("action")),
                         "problem": _s(it.get("problem")) or _s(old.get("problem"))}
        done.append(_s(old.get("id")))
    out = {**out, "issues": [i for i in issues if not i.get("_reverted")]}
    return out, {**extra, "issues": rest}, done


_CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


_RX_INSERT_WORD = re.compile(r"신설|추가|신규|삽입|덧붙|새\s*항|뒤에\s*(?:[①-⑳]|제\s*\d+\s*항)")


def _lead_marks(repl: str) -> list[str]:
    """새 항 문구가 여는 항 번호들 — 줄 첫머리(또는 문구 첫머리)의 원문자."""
    return [m.group(1) for m in re.finditer(r"(?:^|\n)\s*([①-⑳])", repl)]


def renumber_inserts(out: dict[str, Any], contract_text: str = "") -> dict[str, Any]:
    """같은 조에 항을 새로 넣는 수정 둘이 같은 번호(⑧ 두 번)를 쓰면 재검사에서 둘 다 보류된다(2026-12-18 실측: 광고 계약 제5조,
    콘텐츠 계약 제13조 — 한쪽 위치가 "② 뒤에 ③·④ 추가" 로 '신설' 이란 말이 없어 놓쳤다). 원문에 이미 있는 항과 앞선 신설 항을
    피해 뒤에 오는 신설 항 번호를 올리고, 위치를 "제N조 ⓧ 뒤에 ⓨ 신설" 로 다시 쓴다(위치 칸의 작업 설명도 걷어 낸다)."""
    existing: dict[str, set[str]] = {}
    if contract_text:
        from runtime.review.checklists.provider_exposure import paragraphs

        for p in paragraphs(contract_text):
            if p.get("mark"):
                existing.setdefault(str(p["article"]), set()).add(p["mark"])
    used: dict[str, set[str]] = {}
    src = [dict(it) for it in out.get("issues") or []]
    # 낮음으로 내려간 신설 항도 변경추적본에 들어간다 — 번호는 높음·중간이 먼저 갖고 낮음은 그 뒤 번호를 받는다
    order = sorted(range(len(src)), key=lambda i: _s(src[i].get("risk")) == "LOW")
    done: dict[int, dict[str, Any]] = {}
    for idx in order:
        it = src[idx]
        rw = dict(it.get("rewrite") or {})
        repl, loc = _s(rw.get("replacement_text")), _s(rw.get("location"))
        m_art = re.search(r"제\s*(\d+)\s*조", loc)
        marks = _lead_marks(repl)
        if _s(rw.get("target_text")).strip() or not m_art or not marks or not _RX_INSERT_WORD.search(loc):
            done[idx] = it
            continue
        art = m_art.group(1)
        taken = used.setdefault(art, set())
        have = existing.get(art, set())
        if any(x in taken or x in have for x in marks):
            # 원문 마지막 항·앞선 신설 항 다음 번호부터 차례로
            last = max([_CIRC.index(x) for x in taken | have] or [-1])
            new = [_CIRC[min(last + 1 + i, len(_CIRC) - 1)] for i in range(len(marks))]
            table = dict(zip(marks, new))
            repl = re.sub(r"(^|\n)(\s*)([①-⑳])", lambda m: m.group(1) + m.group(2) + table.get(m.group(3), m.group(3)), repl)
            prev = _CIRC[last] if last >= 0 else ""
            rw["replacement_text"] = repl
            rw["location"] = f"제{art}조 {prev} 뒤에 {'·'.join(new)} 신설" if prev else f"제{art}조에 {'·'.join(new)} 신설"
            it["rewrite"] = rw
            marks = new
        elif "(" in loc and re.search(r"번호|변경하지|두되|앞이\s*아니", loc):
            # "① 뒤에 항 신설 (… 기존 ②의 번호는 변경하지 아니하고, 기존 ② 뒤에 ③으로 신설)" — 작업 설명은 위치 칸에 남기지 않는다
            prev = _CIRC[_CIRC.index(marks[0]) - 1] if _CIRC.index(marks[0]) > 0 else ""
            rw["location"] = f"제{art}조 {prev} 뒤에 {'·'.join(marks)} 신설" if prev else loc
            it["rewrite"] = rw
        taken.update(marks)
        done[idx] = it
    return {**out, "issues": [done[i] for i in range(len(src))]}


def drop_noop(out: dict[str, Any]) -> dict[str, Any]:
    """번호를 원문대로 되돌린 뒤 원문과 같아진 수정 — 고칠 것이 없으므로 수정 문구를 지운다. 수정만 하던 낮음 쟁점은 뺀다."""
    keep = []
    for it in out.get("issues") or []:
        rw = it.get("rewrite") or {}
        if _k(rw.get("target_text")) and _k(rw.get("target_text")) == _k(rw.get("replacement_text")):
            if _s(it.get("risk")) == "LOW" or _s(it.get("action_type")) in ("필수수정", "권장수정"):
                continue
            it = {**it, "rewrite": {**rw, "replacement_text": ""}}
        keep.append(it)
    return {**out, "issues": keep}


def drop_unfounded(out: dict[str, Any], contract_text: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """재검토 뒤에도 근거 법령 없이 우리 권리를 줄이는 수정은 걷어 낸다(쟁점째 — 우리에게 불리한 요구를 상대방에게 보내지 않는다)."""
    # 확실한 것(우리 단독 동의권을 합의로)만 걷어 낸다 — 상한·귀책 요건은 맥락에 따라 우리에게 유리할 수 있어 재검토에만 맡긴다
    bad = {f["id"]: f for f in weakening(out, contract_text) if not f["basis"] and f["kind"].startswith("우리 단독 동의")}
    if not bad:
        return out, []
    return ({**out, "issues": [i for i in out.get("issues") or [] if _s(i.get("id")) not in bad]},
            [{"id": k, "why": f"우리 권리 약화·근거 법령 없음 — {v['kind']}", "quote": v["target"][:80]} for k, v in bad.items()])


# ── 결과물 정확성 ─────────────────────────────────────────────────────────

_MARK = re.compile(r"^\s*([①-⑳]|\d{1,2}\s*[.)]|[가-하]\s*[.)]|\(\s*\d{1,2}\s*\))\s*")


def keep_item_number(target: str, repl: str) -> str:
    """원문 호·항 번호를 바꾸지 않는다 — 한 호만 번호를 바꾸면 순서가 꼬인다(①②④③). 수정 문구에 번호가 여럿이면(조 전체를
    다시 쓴 경우) 그대로 둔다."""
    mt, mr = _MARK.match(_s(target)), _MARK.match(_s(repl))
    if not mt and re.match(r"\s*[①-⑳]\s", _s(repl)):
        # 바꿀 문장에는 항 번호가 없는데(번호 뒤 본문만 인용) 수정 문구가 번호로 시작하면 "① ① …" 로 두 번 찍힌다(2026-12-18)
        return re.sub(r"^\s*[①-⑳]\s*", "", _s(repl), count=1)
    if not mt and re.match(r"\s*\d{1,2}\s*\.\s+\S", _s(repl)) and not re.match(r"\s*\d{1,2}\s*\.", _s(target)) \
            and len(re.findall(r"(?m)^\s*\d{1,2}\s*\.\s", _s(repl))) <= 1:
        # "1." 식 항 번호도 같다 — 2026-12-23 숏폼 계약: 제4조 3. 의 본문만 바꾸는데 "3. “수임인”은…" 으로 시작해 "3. 3." 이 됐다
        return re.sub(r"^\s*\d{1,2}\s*\.\s*", "", _s(repl), count=1)
    if not mt or not mr or _k(mt.group(1)) == _k(mr.group(1)):
        return repl
    if len(re.findall(r"[①-⑳]", repl)) > 1 or len(re.findall(r"(?m)^\s*\d{1,2}\s*[.)]", repl)) > 1:
        return repl
    return mt.group(0) + repl[mr.end():]


_PROCESS = re.compile(r"(?:1|2|일|이)\s*차\s*(?:검토|쟁점|수정)|재\s*검토\s*(?:지시|결과|에서)|앞선\s*검토|주니어|시니어|보완\s*지시|"
                      r"코드가|자동\s*검사|엔진")


def strip_process_words(s: str) -> str:
    """사업팀 문장에서 검토 과정 이야기("1차 검토는 ⑤호만 고쳤다")를 뺀다."""
    s = _s(s)
    if not _PROCESS.search(s):
        return s
    parts = re.split(r"(?<=[.。다])\s+", s)
    return " ".join(p for p in parts if not _PROCESS.search(p)).strip()


_RRN = re.compile(r"(\d{6})\s*-\s*([1-8])\d{6}")


def mask_rrn(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    """계약서에 주민등록번호 전체가 있으면 가리는 수정을 반드시 낸다(개인정보 보호법 제24조의2, 원칙 31)."""
    lines = [ln.strip() for ln in _s(contract_text).splitlines() if _RRN.search(ln)]
    if not lines:
        return out
    issues = [dict(i) for i in out.get("issues") or []]
    for ln in lines:
        hit = next((i for i in issues if _RRN.search(_s((i.get("rewrite") or {}).get("target_text")))
                    and _RRN.search(_s((i.get("rewrite") or {}).get("target_text"))).group(0) in ln), None)
        if hit is not None:
            if not _RRN.search(_s((hit.get("rewrite") or {}).get("replacement_text"))):
                hit.update(risk="HIGH", action_type="필수수정")   # 이미 가렸으면 등급만 올린다
                hit["compliance_basis"] = _s(hit.get("compliance_basis")) or "개인정보 보호법 제24조의2(주민등록번호 처리의 제한)"
                continue
            hit["rewrite"] = {**hit["rewrite"], "replacement_text": _RRN.sub(lambda m: f"{m.group(1)}-{m.group(2)}******",
                                                                              _s(hit["rewrite"].get("replacement_text")))}
            hit.update(risk="HIGH", action_type="필수수정")
            continue
        m = _RRN.search(ln)
        seg = ln[max(0, m.start() - 20): m.end() + 2].strip()
        if seg not in contract_text:
            seg = m.group(0)
        issues.append({
            "id": f"PII{len([i for i in issues if _s(i.get('id')).startswith('PII')]) + 1}",
            "clause_path": "당사자 표시", "clause_title": "당사자", "title": "주민등록번호 전체 기재 — 뒷자리를 가린다",
            "risk": "HIGH", "action_type": "필수수정", "quote": seg, "missing_clause": False,
            "current": "계약서에 개인의 주민등록번호 전체가 적혀 있다.",
            "problem": "법령 근거 없이 주민등록번호 전체를 계약서에 적어 보관·전달하면 개인정보 보호법 위반(과태료·과징금)이 될 수 있다.",
            "action": "뒷자리 첫 숫자 뒤를 가리고, 개인사업자면 사업자등록번호로 당사자를 특정한다. 우리 영향: 중립. "
                      "상대방 사유: 개인정보 보호법상 주민등록번호 처리 제한에 따라 뒷자리를 가리고자 합니다.",
            "compliance_basis": "개인정보 보호법 제24조의2(주민등록번호 처리의 제한)",
            "rewrite": {"target_text": seg, "replacement_text": _RRN.sub(lambda x: f"{x.group(1)}-{x.group(2)}******", seg),
                        "location": "당사자 표시"},
            "outside_actions": [], "_injected": "rrn"})
    return {**out, "issues": issues}


_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}


def dedupe_rewrites(out: dict[str, Any]) -> dict[str, Any]:
    """같은 원문 문장을 두 쟁점이 각각 고치면 하나만 반영된다(2026-12-18 실측: 같은 조를 두 쟁점이 고쳐 변경 표시가 겹침).
    · 바꿀 문장이 같으면 — 더 많이 고친 문구 하나만 남긴다
    · 한 쪽 바꿀 문장이 다른 쪽을 품으면 — 넓은 쪽(문장 전체를 다시 쓴 쪽, 보완 지시가 그렇게 쓰게 한다)만 남긴다
    남는 쪽은 앞 쟁점 자리에 둔다(쟁점 번호·설명은 앞 쟁점 것)."""
    issues = [dict(i) for i in out.get("issues") or []]
    dead: set[int] = set()
    for a in range(len(issues)):
        if a in dead:
            continue
        ta = _k((issues[a].get("rewrite") or {}).get("target_text"))
        ra = _k((issues[a].get("rewrite") or {}).get("replacement_text"))
        if not ta or not ra:
            continue
        for b in range(a + 1, len(issues)):
            if b in dead:
                continue
            tb = _k((issues[b].get("rewrite") or {}).get("target_text"))
            rb = _k((issues[b].get("rewrite") or {}).get("replacement_text"))
            if not tb or not rb or min(len(ta), len(tb)) < 10 or not (ta in tb or tb in ta):
                continue
            wider_b = len(tb) > len(ta) or (tb == ta and len(rb) > len(ra))
            rw = dict(issues[b]["rewrite"] if wider_b else issues[a]["rewrite"])
            # 쟁점은 등급이 높은 쪽을 남긴다(같으면 앞 쟁점) — 번호 정정 쟁점에 우리 약속 삭제가 묻히지 않게
            keep_b = _RANK.get(_s(issues[b].get("risk")), 0) > _RANK.get(_s(issues[a].get("risk")), 0)
            win, lose = (b, a) if keep_b else (a, b)
            issues[win]["rewrite"] = rw
            issues[win]["merged_from"] = list(issues[win].get("merged_from") or []) + [_s(issues[lose].get("id"))]
            dead.add(lose)
            if keep_b:
                break
            ta, ra = _k(rw.get("target_text")), _k(rw.get("replacement_text"))
    return {**out, "issues": [i for n, i in enumerate(issues) if n not in dead]}
