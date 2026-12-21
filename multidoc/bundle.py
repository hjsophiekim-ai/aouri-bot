"""여러 문서로 된 계약(기본 계약서 + 과업내역서·특약·부속합의서 …)을 한 묶음으로 다룬다.

- 각 문서를 따로 읽고(텍스트 추출은 기본 프로그램 것을 그대로 쓴다) 역할(기본 계약서·과업내역서 …)을 붙인다.
- 엔진에는 문서 머리표를 붙여 이어 붙인 한 텍스트를 넘겨, 거래 전체를 한 번에 보게 한다(문서 사이 불일치까지).
- 각 문서의 원본(docx·pdf)과 텍스트 위치(오프셋)를 남겨, 결과를 문서별로 다시 나눌 수 있게 한다.
"""
from __future__ import annotations

import base64
import re
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# 파일 이름·첫머리로 문서 역할을 정한다. 앞에 있을수록 먼저 본다.
_ROLES: list[tuple[str, str]] = [
    # 문서가 스스로 쓰는 이름을 그대로 쓴다 — "과업내용서" 를 "과업내역서" 로 바꿔 부르면 [문서] 표시가 원문과 어긋난다
    ("과업내용서", r"과업\s*내용"),
    ("과업내역서", r"과업\s*(?:내역|지시|명세|범위)|업무\s*(?:내역|범위|명세)|용역\s*(?:내역|범위|명세|과업)|SOW|statement\s*of\s*work|scope\s*of\s*work"),
    ("특수조건", r"특수\s*조건|특약|special\s*(?:terms|conditions)"),
    ("부속합의서", r"부속\s*(?:합의|약정)|추가\s*(?:합의|약정)|변경\s*(?:합의|계약)|addendum|amendment"),
    ("견적서", r"견적|산출\s*내역|단가\s*표|quotation|price\s*list"),
    ("제안서", r"제안서|proposal"),
    ("개인정보 처리위탁 계약서", r"개인정보\s*(?:처리\s*)?위탁"),
    ("비밀유지 계약서", r"비밀\s*유지|NDA|non-?disclosure"),
    ("별첨", r"별첨|별지|부속\s*서류|appendix|annex|exhibit|schedule"),
]
MAIN_ROLE = "기본 계약서"


@dataclass
class DocPart:
    index: int                 # 1부터
    filename: str
    role: str                  # 기본 계약서 / 과업내역서 / …
    kind: str                  # docx / pdf / hwp / txt / xlsx
    text: str
    docx_b64: str = ""
    pdf_b64: str = ""
    start: int = 0             # 묶음 텍스트 안의 본문 시작 위치
    end: int = 0
    extraction_method: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        """화면·보고서에 쓰는 문서 이름 — 같은 역할이 둘이면 번호를 붙인다(묶음 단위에서 정해 둔다)."""
        return str(self.extra.get("label") or self.role)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["label"] = self.label
        return d

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "DocPart":
        keys = {f for f in DocPart.__dataclass_fields__}
        p = DocPart(**{k: v for k, v in d.items() if k in keys})
        if d.get("label"):
            p.extra["label"] = d["label"]
        return p


def guess_role(filename: str, text: str, index: int) -> str:
    """첫 문서는 기본 계약서가 원칙 — 다만 파일 이름이 분명히 과업내역서 등이면 그 역할을 따른다."""
    name = Path(filename or "").stem
    for role, rx in _ROLES:
        if re.search(rx, name, re.I):
            return role
    head = (text or "")[:300]
    if index > 1:
        for role, rx in _ROLES:
            if re.search(rx, head, re.I):
                return role
        return "별첨"
    return MAIN_ROLE


def _assign_labels(parts: list[DocPart]) -> None:
    seen: dict[str, int] = {}
    for p in parts:
        seen[p.role] = seen.get(p.role, 0) + 1
    count: dict[str, int] = {}
    for p in parts:
        count[p.role] = count.get(p.role, 0) + 1
        p.extra["label"] = p.role if seen[p.role] == 1 else f"{p.role} {count[p.role]}"


def header_line(p: DocPart, total: int) -> str:
    return f"【문서 {p.index}/{total} · {p.label} — {p.filename}】"


def _role_rx(p: DocPart) -> str:
    rx = dict(_ROLES).get(p.role, "")
    alts = [rx] if rx else []
    alts.append(re.escape(p.role))
    return "|".join(alts)


def match_annexes(parts: list[DocPart]) -> dict[int, str]:
    """기본 계약서가 인용한 별첨(예: "[별첨1]의 과업내용서")과 함께 올린 문서를 짝짓는다 → {문서 번호: "별첨1"}.

    짝지은 문서 앞에는 묶음 텍스트에서 "[별첨1] …" 머리글을 붙인다. 기본 프로그램의 별첨 점검은 본문이 인용한
    별첨의 머리글이 없으면 "붙어 있지 않음"(HIGH)으로 보는데, 따로 올린 별첨은 머리글이 없어 거짓 지적이 나왔다
    (2026-12-21 실측: 설계 용역계약서 + 과업내용서). 짝은 다음 순서로 정한다.
    1. 인용 바로 앞뒤(40자)에 그 문서의 역할 이름(과업내용서·특수조건 …)이 있는 경우.
    2. 남은 인용과 남은 첨부 문서가 하나씩이면 서로 짝.
    짝이 없는 인용(실제로 안 올린 별첨)은 그대로 두어 누락 지적이 계속 나오게 한다.
    """
    main = next((p for p in parts if p.role == MAIN_ROLE), None)
    others = [p for p in parts if p is not main]
    if main is None or not others:
        return {}
    try:
        from runtime.review.checklists.attachments import _RX_REF, _key, missing_attachments
    except Exception:  # pragma: no cover - 기본 프로그램 구조가 바뀌면 짝짓기만 건너뛴다
        return {}
    text = main.text or ""
    missing = {_key(*_RX_REF.match(m).groups()): m for m in missing_attachments(text) if _RX_REF.match(m)}
    if not missing:
        return {}
    out: dict[int, str] = {}
    used: set[str] = set()
    for m in _RX_REF.finditer(text):
        k = _key(m.group(1), m.group(2))
        if k not in missing or k in used:
            continue
        near = text[max(0, m.start() - 40):m.end() + 40]
        for p in others:
            if p.index in out:
                continue
            if re.search(_role_rx(p), near, re.I):
                out[p.index] = k
                used.add(k)
                break
    rest_k = [k for k in missing if k not in used]
    rest_p = [p for p in others if p.index not in out]
    if len(rest_k) == 1 and len(rest_p) == 1:
        out[rest_p[0].index] = rest_k[0]
    # 머리글에 쓸 표기: 본문 인용 그대로("별첨1", "별첨 1")
    return {i: missing[k] for i, k in out.items()}


def combine(parts: list[DocPart]) -> str:
    """문서 머리표를 붙여 이어 붙인 묶음 텍스트. 각 문서 본문 위치(start·end)를 채운다."""
    out = ""
    total = len(parts)
    annex = match_annexes(parts)
    for p in parts:
        head = header_line(p, total)
        if p.index in annex:
            p.extra["annex_ref"] = annex[p.index]
            head += f"\n[{annex[p.index]}] {p.label}"
        out += ("\n\n" if out else "") + head + "\n\n"
        p.start = len(out)
        out += p.text.strip()
        p.end = len(out)
    return out


def review_request(parts: list[DocPart]) -> str:
    """엔진에 넘기는 묶음 검토 요청(사업부 요청 칸에 덧붙인다). 문서 간 정합성을 쟁점으로 보게 하고, 수정 위치에 문서 이름을 쓰게 한다."""
    if len(parts) < 2:
        return ""
    names = ", ".join(f"{p.label}({p.filename})" for p in parts)
    others = ", ".join(p.label for p in parts if p.role != MAIN_ROLE) or "첨부 문서"
    return (f"이 계약은 문서 {len(parts)}개({names})로 이루어져 있습니다. 문서를 각각 검토하고, 문서 사이에 과업 범위·납품물·"
            f"일정·대금·검수 기준·책임이 서로 맞는지와, 문서끼리 충돌할 때 어느 문서가 우선하는지(우선순위 조항)가 있는지도 "
            f"검토해 주세요. {others}에 넣을 수정은 수정 위치에 그 문서 이름(예: '{parts[1].label} 3. 납품물')을 앞에 적어 주세요.")


def read_files(files: list[tuple[str, bytes]]) -> tuple[list[DocPart], list[dict[str, Any]]]:
    """[(파일 이름, 내용)] → (읽은 문서들, 실패 목록). 텍스트 추출은 기본 프로그램의 extract_text_from_file."""
    from runtime.review.text_extract import extract_text_from_file

    parts: list[DocPart] = []
    failed: list[dict[str, Any]] = []
    for name, content in files:
        suffix = ("." + name.rsplit(".", 1)[-1]) if "." in name else ""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / ("uploaded" + suffix)
            tmp.write_bytes(content)
            ex = extract_text_from_file(tmp)
        if not ex.success or not (ex.text or "").strip():
            failed.append({"filename": name, "error": ex.error or "텍스트를 읽지 못했습니다"})
            continue
        kind = suffix.lstrip(".").lower() or "txt"
        idx = len(parts) + 1
        p = DocPart(index=idx, filename=name, role=guess_role(name, ex.text, idx), kind=kind, text=ex.text,
                    extraction_method=str(ex.method or ""))
        if kind == "docx":
            p.docx_b64 = base64.b64encode(content).decode("ascii")
        elif kind == "pdf":
            p.pdf_b64 = base64.b64encode(content).decode("ascii")
        p.extra["margin_annotations"] = list(((ex.meta or {}).get("margin_annotations") or []))
        parts.append(p)
    # 기본 계약서가 없으면 첫 문서를 기본 계약서로 본다
    if parts and not any(p.role == MAIN_ROLE for p in parts):
        parts[0].role = MAIN_ROLE
    _assign_labels(parts)
    return parts, failed


def parts_of(session: dict[str, Any]) -> list[DocPart]:
    return [DocPart.from_dict(d) for d in (session.get("multidoc") or {}).get("documents") or []]


__all__ = ["DocPart", "MAIN_ROLE", "combine", "match_annexes", "guess_role", "header_line", "parts_of", "read_files", "review_request"]
