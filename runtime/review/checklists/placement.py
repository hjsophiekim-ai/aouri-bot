"""수정이 계약서 어디에 들어가는지 — 엔진(LLM)이 적은 위치를 계약서 구조로 바로잡는다(2026-12-21 교육계약 실측).

1. 메모 위치: 엔진이 쟁점의 clause_path 를 "별첨 1, 제2조 제1항" 으로 적었는데 실제로 고친 문장은 제10조 제4항 제1호였다
   → 대상 문장이 계약서의 어느 조·항·호에 있는지 직접 찾아 그 위치를 쓴다.
2. 호 신설 위치: "제10조 제2항 제4호 뒤에 제5호 신설" 을 변경추적본이 조 끝(제4항 뒤)에 붙였다 → 기준 단락(anchor_text)을
   그 호의 문장으로 정해 준다.
3. 호 번호: 같은 자리에 호를 넣는 수정 둘이 모두 "5." 였다 → 원문 호와 앞선 신설 호를 피해 뒤 번호로 올린다.
"""
from __future__ import annotations

import re
from typing import Any

#: 조 머리 — "제3조(목적)", 괄호 없는 "제 3 조 지식재산권 등", "제 4 조의 2 제품 제공(바터)" 도(본문의 "제3조에 따라" 는 아니다)
_RX_HEAD = re.compile(r"(?m)^[ \t\u3000.．·•]*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?\s*"
                      r"(?:[(（\[【<]|$|[가-힣·ㆍ ]{1,24}(?:[(（][^)）\n]{0,20}[)）])?[ \t]*$)")
_CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_RX_PARA = re.compile(r"^\s*(?:([①-⑳])|(\d{1,2})(?=\s)(?!\s*[.)]))\s*")
_RX_ITEM = re.compile(r"^\s*(\d{1,2})\s*[.)]\s*")


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def structure(text: str) -> list[dict[str, Any]]:
    """줄마다 (조, 항, 호, 시작 위치, 문장) — 항 표시는 ①·"1 ", 호 표시는 "1." 로 읽는다."""
    rows: list[dict[str, Any]] = []
    heads = list(_RX_HEAD.finditer(text or ""))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        # 가지 조("제4조의2")는 제4조와 따로 센다 — 섞이면 제4조의 마지막 항을 잘못 잡는다
        art, para, item = h.group(1) + (f"의{h.group(2)}" if h.group(2) else ""), 0, 0
        pos = h.start()
        body_lines = text[h.start():end].split("\n")
        # ①·"1 " 항이 없는 조에서는 "1." 이 항이다(2026-12-23 숏폼 계약: 제3조 1.·2.·3. 을 호로 읽어 "제1항 뒤에 제4항
        # 신설" 이 제1항 바로 뒤에 들어갔다)
        dot_is_para = not any((m := _RX_PARA.match(ln)) and (m.group(1) or m.group(2)) for ln in body_lines[1:])
        for ln in body_lines:
            if ln is not None and pos != h.start():
                mi, mp = _RX_ITEM.match(ln), _RX_PARA.match(ln)
                if mi and dot_is_para:
                    para, item = int(mi.group(1)), 0
                    body = ln[mi.end():]
                elif mi:
                    item = int(mi.group(1))
                    body = ln[mi.end():]
                elif mp and (mp.group(1) or mp.group(2)):
                    para = _CIRC.index(mp.group(1)) + 1 if mp.group(1) else int(mp.group(2))
                    item = 0
                    body = ln[mp.end():]
                else:
                    body = ln
                if body.strip():
                    rows.append({"art": art, "para": para, "item": item, "pos": pos, "text": body.strip(), "line": ln})
            pos += len(ln) + 1
    return rows


def _path(r: dict[str, Any]) -> str:
    a = str(r["art"])
    head = f"제{a.split('의')[0]}조" + (f"의{a.split('의')[1]}" if "의" in a else "")
    return head + (f" 제{r['para']}항" if r["para"] else "") + (f" 제{r['item']}호" if r["item"] else "")


def locate(text: str, target: str, rows: list[dict[str, Any]] | None = None) -> str:
    """대상 문장의 조·항·호 — 찾지 못하면 빈 문자열."""
    k = re.sub(r"\s+", " ", _s(target)).strip()[:50]
    if len(k) < 8:
        return ""
    flat = re.sub(r"\s+", " ", text or "")
    p = flat.find(k)
    if p < 0 or flat.find(k, p + 1) >= 0:
        return ""
    rows = rows if rows is not None else structure(text)
    # 원문 위치를 공백 정리 전 위치로 옮기기 어렵다 — 대상 문장 첫머리를 품은 줄로 찾는다
    for r in rows:
        if k[:25] in re.sub(r"\s+", " ", r["line"]):
            return _path(r)
    return ""


#: "제3조 제1항 뒤에", "제3조 제1항 마지막 문장 뒤에"(2026-12-23 숏폼 계약), "제10조 제2항 제4호 다음"
_RX_LOC = re.compile(r"제\s*(\d+)\s*조\s*(?:제\s*(\d+)\s*항|([①-⑳]))?\s*(?:제\s*(\d+)\s*호)?\s*(?:마지막\s*(?:문장|단락)\s*|끝\s*)?(?:의\s*)?(?:뒤|다음)")


def place(out: dict[str, Any], contract_text: str) -> dict[str, Any]:
    rows = structure(contract_text)
    if not rows:
        return out
    used: dict[tuple[str, int], set[int]] = {}
    issues = []
    for it in out.get("issues") or []:
        it = dict(it)
        rw = dict(it.get("rewrite") or {})
        target, repl, loc = _s(rw.get("target_text")), _s(rw.get("replacement_text")), _s(rw.get("location"))
        cpath = _s(it.get("clause_path"))
        if target.strip():
            found = locate(contract_text, target, rows)
            art = re.match(r"제(\d+)조", found)
            if art and not re.search(rf"제\s*{art.group(1)}\s*조", cpath):
                it["clause_path"] = found
            if art and not re.search(rf"제\s*{art.group(1)}\s*조", loc):
                rw["location"] = found
        elif repl.strip():
            m = _RX_LOC.search(loc)
            if m:
                art = m.group(1)
                para = int(m.group(2)) if m.group(2) else (_CIRC.index(m.group(3)) + 1 if m.group(3) else 0)
                item = int(m.group(4)) if m.group(4) else 0
                if not re.search(rf"제\s*{art}\s*조", cpath):
                    it["clause_path"] = f"제{art}조" + (f" 제{para}항" if para else "")
                block = [r for r in rows if r["art"] == art and (not para or r["para"] == para)]
                if item:
                    anchor_rows = [r for r in block if r["item"] == item]
                else:
                    anchor_rows = block
                # 항 신설 번호가 기준 항 다음 번호가 아니면(③·④가 있는데 "② 뒤에 ⑤ 신설") 마지막 항 뒤로 옮긴다 — 번호가 거꾸로 선다
                # (2026-12-21 영상 제작 계약: 제11조 ② 뒤에 ⑤ 가 들어가 ③·④ 앞에 섰다)
                m_new = re.search(r"뒤에\s*(?:([①-⑳])|제\s*(\d+)\s*항)\s*(?:신설|추가)", loc)
                if para and not item and m_new:
                    new_n = _CIRC.index(m_new.group(1)) + 1 if m_new.group(1) else int(m_new.group(2))
                    maxp = max((r["para"] for r in rows if r["art"] == art), default=0)
                    if new_n > maxp and maxp:
                        # 원문에 없는 번호의 새 항은 마지막 항 뒤에 차례로 — 같은 조에 새 항이 여럿이면(제3조 "제1항 뒤 제4항",
                        # "제2항 뒤 제5항") 앞선 신설 항 다음 번호로 잇는다(2026-12-23 숏폼 계약)
                        taken = used.setdefault((art, 0), set())
                        n = maxp + 1 + len(taken)
                        taken.add(n)
                        para = maxp
                        anchor_rows = [r for r in rows if r["art"] == art and r["para"] == maxp]
                        circ = bool(m_new.group(1))
                        mark = _CIRC[maxp - 1] if circ else f"제{maxp}항"
                        newm = (_CIRC[n - 1] if n <= 20 else f"제{n}항") if circ else f"제{n}항"
                        rw["location"] = f"제{art}조 {mark} 뒤에 {newm} 신설"
                        if n != new_n:
                            repl = re.sub(r"^\s*(?:[①-⑳]|\d{1,2}\s*\.)\s*",
                                          lambda m0: (_CIRC[n - 1] + " ") if re.match(r"\s*[①-⑳]", m0.group(0)) else f"{n}. ",
                                          repl, count=1)
                            rw["replacement_text"] = repl
                if anchor_rows and para:
                    rw["anchor_text"] = anchor_rows[-1]["text"][:60]
                # 호 신설 번호 — 원문 호·앞선 신설 호 다음 번호로
                lead = re.match(r"\s*(\d{1,2})\s*\.\s*", repl)
                if item and para and lead:
                    have = {r["item"] for r in block if r["item"]} | used.setdefault((art, para), set())
                    n = int(lead.group(1))
                    if n in have:
                        n = max(have) + 1
                        repl = f"{n}. " + repl[lead.end():]
                        rw["replacement_text"] = repl
                        rw["location"] = f"제{art}조 제{para}항 제{n - 1}호 뒤에 제{n}호 신설"
                    used[(art, para)].add(n)
        it["rewrite"] = rw
        issues.append(it)
    return {**out, "issues": issues}


__all__ = ["locate", "place", "structure"]
