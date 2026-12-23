"""사업팀 전달본 — 같은 최종 검토 데이터에서 결론과 실행사항만 뽑는다 (2026-10-30).

실측(천안 상가 임대차·실제 AI): 다운로드 보고서가 거래 판단·보호수단 평가·요청 답변·조항별 상세를 모두 싣고, 같은 손실
경로 문장이 한 쟁점에 5번(핵심 위험·요청 답변·조항 문제점·손실 경로·실무상 이유) 반복됐다. 내부 상태코드와 "AI 자체 판단"
같은 처리 과정 표현, 주차장 사용권에 붙은 저작권법 설명, "…" 로 잘린 수정 문구가 같은 문서에 섞여 사업팀이 해야 할 일을
바로 찾을 수 없었다.

원칙
  1. 입력은 내부 분석본과 같은 최종 데이터다(final_findings·clause_results·deal_assessment·요청 답변 행·전체반영 검사).
     여기서 새 판단을 만들지 않는다 — 문장은 그 데이터의 문장을 고르고 줄이며, 연결 낱말만 붙인다.
  2. 쟁점 하나는 한 번만 — 수정사항·확인사항·결정사항 중 한 곳에 싣고, 요청 답변은 그 항목 번호로 잇는다.
  3. 항목마다 "현재 조건 → 우리에게 생길 문제 → 해야 할 일". 내부 코드·AI 처리 과정·법률 강의는 싣지 않는다.
  4. 수정 문구는 별첨에 자르지 않고 싣는다. 위치와 문안의 조항번호가 어긋나거나, 함께 반영할 때 보류됐거나,
     원문·답변에 없는 금액·기간이 들어 있으면 숨기지 않고 "법무 추가 확인 중" / "미확정" 으로 표시한다.
  5. 사용자 답변을 위험 수용으로 넓혀 읽지 않는다 — 명시적으로 받아들인 위험만 "수용 결정" 이고, 나머지는 사업부 결정사항.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from runtime.review.language_quality_gate import repair_orphan_separators

STATUS_PENDING = "법무 추가 확인 중"

KIND_REVISION = "revision"
KIND_CHECK = "check"
KIND_DECISION = "decision"

_CAT_MUST = "필수수정"
_CAT_PRECHECK = "체결 전 확인"
_CAT_SHOULD = "권장수정"
_CAT_ACCEPT = "수용 가능한 위험"


@dataclass
class CheckRow:
    what: str
    who: str
    when: str


@dataclass
class BriefItem:
    no: str                 # "수정 1" · "확인 2" · "결정 1"
    kind: str
    level: str              # 필수 / 권장 / 중요 / 확인 / 결정
    title: str
    clauses: list[str]
    current: str            # 현재 조건
    problem: str            # 우리에게 생길 문제
    action: str             # 해야 할 일
    checks: list[CheckRow] = field(default_factory=list)
    status: str = ""        # "" | 법무 추가 확인 중
    status_reason: str = ""
    impact: str = ""        # 상태가 체결 판단에 미치는 영향
    undecided: list[str] = field(default_factory=list)
    appendix: str = ""      # 별첨 번호
    sources: list[str] = field(default_factory=list)
    see: str = ""           # 같은 쟁점을 설명한 항목 번호(설명을 되풀이하지 않는다)
    loss: str = ""          # 손실 한 줄(결론용 — 본문 "문제" 문장을 되풀이하지 않는다)
    # ── 쟁점 카드(2026-11-02 지시 4항) ──
    risk: str = ""          # HIGH / MEDIUM / LOW
    action_type: str = ""   # 필수수정 / 권장수정 / 체결 전 확인 / 사업부 결정 / 현행 유지
    clause_title: str = ""  # 관련 조항의 제목
    existing: str = ""      # 이미 있는 보호
    limits: str = ""        # 검증하지 못한 법률 판단의 한계
    edits: list["AppendixEdit"] = field(default_factory=list)
    recommendation: str = ""  # 법무 권고안(상대방에 요구할 것)
    fallback: str = ""        # 상대방이 거절할 때의 대안 또는 현행 유지 이유
    benefit: str = ""         # 받아들여지면 우리가 얻는 것(실익) — 2026-12-09 사내변호사 균형 검토
    acceptance: str = ""      # 상대방 수용 가능성(높음/보통/낮음 — 이유)
    score: int = 0            # 잔존 위험 점수(결론의 '가장 큰 잔존 위험' 선정용)
    score_basis: list[str] = field(default_factory=list)


@dataclass
class AppendixEdit:
    no: str
    item_no: str
    location: str
    mode: str               # 문장 교체 / 문장 추가 / 항 신설 / 조항 교체
    current_text: str
    new_text: str           # 바로 붙여 넣을 완성 문구(자르지 않는다)
    added_text: str = ""    # 기존 문장 뒤에 덧붙는 부분(있을 때)
    undecided: list[str] = field(default_factory=list)
    segments: list[list[str]] = field(default_factory=list)   # [[op, text]] — "=" 유지 "-" 삭제 "+" 추가(text_diff)
    applied: str = ""       # 변경추적본 적용 결과("" 미확인 · "applied" · 보류 사유)
    same_clause: str = ""   # 같은 조항 범위의 변경 표시를 앞 항목에서 이미 보였으면 그 위치(중복 표시 방지)


@dataclass
class RequestAnswer:
    index: str
    request: str
    answer: str
    items: list[str] = field(default_factory=list)
    status: str = ""          # 반영 / 부분 반영 / 미반영 / 확인 필요
    status_reason: str = ""


@dataclass
class BusinessBrief:
    title: str
    verdict: str
    conclusion: list[str]
    requests: list[RequestAnswer]
    revisions: list[BriefItem]
    checks: list[BriefItem]
    general_checks: list[CheckRow]
    decisions: list[BriefItem]
    appendix: list[AppendixEdit]
    pending: list[str]
    keep_count: int = 0
    cards: list[BriefItem] = field(default_factory=list)      # 위험도순 쟁점 카드(수정·확인·결정 전부)
    source_note: str = ""   # 변경추적 기준 문서 안내(PDF 변환본 등)
    trace: dict[str, list[str]] = field(default_factory=dict)   # finding id → 항목 번호들(내부 대조용, 출력하지 않는다)
    agreements: list[dict[str, Any]] = field(default_factory=list)   # 이메일·구두 합의 기록(원문·수정안 반영 여부)
    scenarios: list[dict[str, Any]] = field(default_factory=list)    # 수정안 적용 후 상황별 결과
    #: 필수 검증(verification_gate) — 상태·검증한 버전·미해결 사항·제거한 수정안. 코드명 없이 사업팀용 문장만.
    verification: dict[str, Any] = field(default_factory=dict)
    #: 사업팀에 내보내면 안 되는 상태(변경추적본 반영 실패·검증 미해결) — 사유는 법무에게만(전달본 본문에 싣지 않는다)
    delivery_blocked: bool = False
    delivery_block_reasons: list[str] = field(default_factory=list)
    #: 항목 단위 보류(2026-12-07) — 수정 문구만 거두고 전달본은 내보낸 쟁점과 그 사유. 법무 화면용(본문에는 안내 한 줄만).
    held_items: list[str] = field(default_factory=list)
    #: 출력 직전 품질 게이트 결과(output_quality_gate) — 검사 항목·위반 수·위반 내용. 법무·평가용(전달본 본문에 싣지 않는다).
    quality_gate: dict[str, Any] = field(default_factory=dict)
    #: 아우리봇 사전 질문과 사업부 답변 원문(2026-12-08) — 법무가 최종 검토할 때 무엇을 묻고 무엇을 답했는지 본다.
    qa_record: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ── 문장 다듬기 ──────────────────────────────────────────────────────────────

_RX_INTERNAL = re.compile(
    r"\b(?:REVIEW|STATUS|REVISION|TRIAGE)_[A-Z_]+\b|\b(?:KR|EN|CP|MI|MR|DLR)-[\w-]+|\b(?:clr|eb|deal|fnd|isr|svc|sppc|counsel|sp)_[\w-]+"
    r"|\b(?:HIGH|MEDIUM|LOW)\b|\bfinding\b|\btriage\b"
)
_RX_PROCESS = re.compile(r"AI\s*(?:자체\s*)?(?:판단|분석|검토)|자동\s*(?:검증|분석|판단)|게이트|에이전트|모델이|파이프라인")
_LAW_WORDS = (
    r"상가건물\s*임대차\s*보호법|주택임대차보호법|저작권법|하도급법|대리점법|공정거래법|전자상거래법|표시광고법|개인정보\s*보호법"
    r"|약관규제법|약관의\s*규제에\s*관한\s*법률|부정경쟁방지법|민사집행법|채무자회생법|부가가치세법|소득세법|상법|민법|판례|대법원"
)
_RX_LAW_ASSERT = re.compile(rf"(?:{_LAW_WORDS})")
_RX_CITE_PAREN = re.compile(rf"\s*\((?:[^()]*?(?:{_LAW_WORDS})[^()]*?)\)")

#: 법률용어 — 전달본에 처음 나올 때 한 번만 쉬운 말을 붙인다.
_GLOSSARY: tuple[tuple[str, str], ...] = (
    ("근저당", "부동산을 담보로 잡아 경매 때 정한 최고액까지 먼저 돌려받는 권리"),
    ("질권", "예금 같은 채권을 담보로 잡아 은행에서 직접 돌려받는 권리"),
    ("물상보증", "제3자가 자기 재산을 담보로 내놓는 것"),
    ("연대보증", "임대인 등 주채무자가 못 갚으면 보증인에게 곧바로 청구할 수 있는 보증"),
    ("대위변제", "상대방 빚을 대신 갚고 그만큼을 받을 권리를 갖는 것"),
    ("상계", "서로 줄 돈을 맞비겨 없애는 것"),
    ("전대인", "빌린 공간을 다시 빌려주는 사람"),
    ("전차인", "빌린 공간을 다시 빌리는 사람"),
    ("전대", "빌린 공간을 다시 남에게 빌려주는 것"),
    ("대항력", "새 소유자 등 제3자에게도 임차권을 주장할 수 있는 힘"),
    ("이용허락", "저작물을 정해진 범위에서 쓸 수 있게 허락받는 것"),
)


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", _s(s)).strip()


def _sentences(text: str) -> list[str]:
    t = _flat(text)
    if not t:
        return []
    parts = re.split(r"(?<=[다요음함됨])\.\s+|(?<=[.!?])\s+(?=[가-힣A-Z“\"'(])", t)
    return [p.strip() for p in parts if p.strip()]


def _clean(text: str, *, keep_law: bool = False) -> str:
    """내부 코드·처리 과정·근거 없는 법률 단정 문장을 걷어 낸 문장."""
    out: list[str] = []
    for sent in _sentences(text):
        if _RX_PROCESS.search(sent):
            continue
        if not keep_law and _RX_LAW_ASSERT.search(_RX_CITE_PAREN.sub("", sent)):
            # 조문을 확인하지 못한 "…법상 …이다" 식 단정은 전달본에 싣지 않는다(지시 4항) — 근거는 내부 분석본에 남는다.
            continue
        sent = _RX_CITE_PAREN.sub("", sent)
        sent = _RX_INTERNAL.sub("", sent)
        sent = repair_orphan_separators(sent)   # 법률명 일부만 지워진 "·소비자보호법상" 같은 조각(2026-11-27)
        sent = re.sub(r"\s{2,}", " ", sent).strip(" ,;/")
        if sent:
            out.append(_end(sent))
    return " ".join(out).strip()


def _first(text: str, *, limit: int = 260, keep_law: bool = False) -> str:
    """첫 문장(들). 문장 중간을 "…" 로 자르지 않는다 — 길면 첫 문장만 통째로 둔다."""
    sents = _sentences(_clean(text, keep_law=keep_law))
    if not sents:
        return ""
    out = _end(sents[0])
    for s in sents[1:]:
        if len(out) + len(s) + 1 > limit:
            break
        out += " " + _end(s)
    return out


def _end(s: str) -> str:
    s = s.strip()
    if not s:
        return s
    return s if re.search(r"[.!?」”]$", s) else s + "."


def _split_arrow(loss_path: str) -> tuple[str, str, str]:
    parts = [p.strip() for p in re.split(r"\s+→\s+", _s(loss_path)) if p.strip()]
    if len(parts) >= 3:
        return parts[0], parts[1], " → ".join(parts[2:])
    return ("", "", parts[0]) if parts else ("", "", "")


# ── 실행 주체·시점 ────────────────────────────────────────────────────────────

def _who(text: str) -> str:
    t = _s(text)
    if re.search(r"협상|확인\s*결과", t):
        return "사업부·법무"
    if re.search(r"세무|부가세|부가가치세|세금계산서|원천징수|재경|회계", t):
        return "재경"
    if re.search(r"사업부\s*(?:판단|결정)", t):
        return "사업부"
    if re.search(r"효력|법리|문구|조항|협상|자필\s*서명|기명날인|법무|했는지\s*확인", t) and not re.search(r"증명|대장|서류|확인서|승낙서|등기부", t):
        return "법무"
    return "사업부"


def _when(text: str) -> str:
    t = _s(text)
    if re.search(r"협상|확인\s*결과", t):
        return "계약 체결 전"
    if re.search(r"계약금", t):
        return "계약금 지급 전(같은 날 맞바꿈)" if re.search(r"맞바꿔|같은\s*날|동시", t) else "계약금 지급 전"
    if re.search(r"잔금|예치", t):
        return "잔금 지급 전"
    if re.search(r"인도\s*즉시|사업자등록", t):
        return "인도 즉시"
    if re.search(r"체결\s*전", t):
        return "계약 체결 전"
    if re.search(r"서명|날인|체결", t):
        return "계약 체결 시"
    return "계약 체결 전"


def _check_text(raw: str) -> str:
    t = re.sub(r"^\s*(?:체결\s*전|확인|필수)\s*[:：]\s*", "", _s(raw)).strip()
    t = re.sub(r"^\s*□\s*", "", t)
    return (_clean(t, keep_law=True) or t).rstrip(".")


_DOC_KEYS = (
    "등기사항전부증명서", "완납증명", "건축물대장", "질권설정 승낙서", "상계권 불행사", "사업자등록", "감정평가",
    "자필 서명", "보증인 재산", "공유자", "근저당권설정 등기", "선순위 대출", "재예치", "투자 예산", "용도변경 비용",
)


def _check_key(text: str) -> str:
    t = re.sub(r"\s+", "", _s(text))
    for k in _DOC_KEYS:
        if re.sub(r"\s+", "", k) in t:
            return k
    return re.sub(r"[^가-힣A-Za-z0-9]", "", t)[:24]


# ── 미확정 조건 ──────────────────────────────────────────────────────────────

_RX_TERM = re.compile(
    r"(?:금\s*[일이삼사오육칠팔구십백천만억]+\s*원|₩\s*[\d,]+|[\d][\d,.]*\s*(?:%|퍼센트|억\s*원|만\s*원|천만\s*원|원|영업일|일|개월|년|회|건|시간|주))"
)
_RX_PLACEHOLDER = re.compile(r"○+|□+|\[\s*\]|\(\s*\)|OO|XX|_{2,}|\?\?")


def _norm(s: str) -> str:
    return re.sub(r"[\s,]", "", _s(s))


def _procedural_term(term: str, before: str, have: str) -> bool:
    """절차 기한 제안값(통지·회신·삭제·반환 등 30 이하의 시간·영업일·일)이거나 원문·답변의 'N주' 와 같은 일수.
    이런 값은 상대방과 정할 사업 조건이 아니다 — '미확정 조건(합의 전): 14일' 로 실어 메모의 '2주' 와 다른 값처럼
    보이던 문제(2026-12-09)."""
    m = re.match(r"^(\d{1,3})\s*(시간|영업일|일|days?|business\s+days|hours?)$", term.strip(), re.I)
    if not m or re.search(r"월\s*$", before):
        return False
    n = int(m.group(1))
    if m.group(2) == "일" and n % 7 == 0 and _norm(f"{n // 7}주") in have:
        return True
    return n <= 30


def undecided_terms(new_text: str, *, contract_text: str, answers_text: str) -> list[str]:
    """수정 문구에 든 금액·기간·횟수 가운데 원문과 사용자 답변 어디에도 없는 것 — 임의로 채운 조건이다."""
    have = _norm(contract_text) + "|" + _norm(answers_text)
    out: list[str] = []
    for m in _RX_TERM.finditer(_s(new_text)):
        term = m.group(0).strip()
        if _procedural_term(term, _s(new_text)[max(0, m.start() - 4):m.start()], have):
            continue
        if _norm(term) and _norm(term) not in have and term not in out:
            out.append(term)
    t = _s(new_text)
    for m in _RX_PLACEHOLDER.finditer(t):
        # 빈칸이 무엇의 빈칸인지 앞말과 함께 적는다 — "최고액은 금 [ ]원".
        # 낱말 중간에서 자르지 않는다("s Seller within [ ]" 같은 조각이 나오던 문제, 2026-11-27).
        start = max(0, m.start() - 16)
        window = t[start:m.start()]
        if start > 0 and not t[start - 1].isspace() and " " in window:
            window = window.split(" ", 1)[1]
        # 따옴표 조각이 남으면 '광고주”는 [ ]영업일' 처럼 깨진 문장으로 보인다(2026-12-09) — 따옴표는 모두 뗀다
        ctx = re.sub(r"[\"“”'‘’]", "", re.split(r"[,.]\s*", window)[-1]).strip()
        if ctx.count("(") > ctx.count(")"):
            # "반환 보증보험증권(보증금액 [ ]" 처럼 괄호가 열린 채 잘리지 않게 — 괄호 안 이름만(2026-12-18)
            ctx = ctx.rsplit("(", 1)[1].strip()
        nxt = t[m.end():m.end() + 16]
        unit = nxt[:1] if re.match(r"[원일월년%회건주]", nxt[:1]) else ""
        if not unit:
            mu = re.match(r"\s*(?:개월|영업일|business\s+days|days|months|weeks|years|%)", nxt, re.I)
            unit = mu.group(0) if mu else ""
        label = f"{ctx} {m.group(0)}{unit}".strip()
        if label not in out:
            out.append(label)
    return out


def grounded_undecided(terms: list[str], new_text: str) -> list[str]:
    """보여 주는 수정 문구에 실제로 있는 미확정 조건만 남긴다(2026-12-07).

    같은 조항에 쌓인 다른 검토 결과(예전 엔진의 "연 6% 지연손해금", "10영업일")의 값이
    최종 문구에 없는데도 "미확정 조건(합의 전): 6퍼센트" 로 실린 문제가 있었다. 숫자가 든
    조건은 문구에 그 숫자·단위가 있어야 하고, 빈칸 이름은 문구에 빈칸이 있어야 한다."""
    t = _norm(new_text).replace("퍼센트", "%")
    # 빈칸: "[ ]"·"○○" 같은 빈 자리, 또는 "[지정 선적항]" 처럼 이름을 적은 대괄호 자리
    has_blank = bool(_RX_PLACEHOLDER.search(_s(new_text)) or re.search(r"\[[^\[\]\n]{1,40}\]", _s(new_text)))
    out: list[str] = []
    for u in terms or []:
        u = _s(u).strip()
        if not u or u in out:
            continue
        head = u.split(" — ")[0]
        if re.search(r"\d", head):
            nums = [_norm(m.group(0)).replace("퍼센트", "%") for m in _RX_TERM.finditer(head)] or re.findall(r"\d[\d,.]*", head)
            if nums and all(_norm(n) in t for n in nums):
                out.append(u)
        elif has_blank:
            out.append(u)
    return out


# ── 원문 위치 대조 ───────────────────────────────────────────────────────────

def _art_of(path: str) -> str:
    m = re.search(r"제\s*(\d+)\s*조", _s(path))
    return m.group(1) if m else ""


def _arts_in(path: str) -> set[str]:
    """위치 표기에 나오는 모든 조 번호 — "제2조 일정표 / 제6조 ②" 는 2·6."""
    return set(re.findall(r"제\s*(\d+)\s*조", _s(path)))


def _host_paths(target: str, clauses: list[Any] | None) -> list[str]:
    """고칠 문장이 실제로 들어 있는 조항 경로들(가장 좁은 것 먼저)."""
    key = _flat(target)[:40]
    if not key:
        return []
    hits: list[tuple[int, str]] = []
    for c in clauses or []:
        text = c.get("text") if isinstance(c, dict) else getattr(c, "text", "")
        path = c.get("display_path") if isinstance(c, dict) else getattr(c, "display_path", "")
        if path and key in _flat(text):
            hits.append((len(_s(text)), _s(path)))
    return [p for _n, p in sorted(hits)]


# ── 항목 만들기 ──────────────────────────────────────────────────────────────

_RX_PARA_HEAD = re.compile(r"(?m)^\s*(?:\((\d{1,2})\)|([①-⑳]))\s*")


def _best_paragraph(original: str, new_text: str) -> tuple[str, str] | None:
    """여러 항으로 된 원문에서 새 문안과 가장 비슷한 항(번호, 문구). 항이 하나뿐이면 None."""
    import difflib

    heads = list(_RX_PARA_HEAD.finditer(_s(original)))
    if len(heads) < 2:
        return None
    best: tuple[float, str, str] | None = None
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(original)
        chunk = original[m.start():end].strip()
        no = m.group(1) or str("①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳".index(m.group(2)) + 1)
        score = difflib.SequenceMatcher(None, _flat(chunk)[:400], _flat(new_text)[:400]).ratio()
        if best is None or score > best[0]:
            best = (score, no, chunk)
    return (best[1], best[2]) if best and best[0] >= 0.25 else None


def _fid(d: dict[str, Any]) -> str:
    return _s(d.get("finding_id") or d.get("clause_id"))


def _rewrite_of(full: dict[str, Any], issue: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    ri = full.get("redline_instruction") if isinstance(full.get("redline_instruction"), dict) else None
    ri = ri or (issue.get("redline_instruction") if isinstance(issue.get("redline_instruction"), dict) else {}) or {}
    text = _s(ri.get("final_clause_text") or ri.get("replacement_text")
              or full.get("suggested_rewrite") or issue.get("proposed_revision")).strip()
    if full.get("action_only") or issue.get("action_only"):
        text = ""
    return text, ri


def _title(issue: dict[str, Any], full: dict[str, Any], art_titles: dict[str, str] | None = None) -> str:
    if full.get("is_requested_clause_review") and _s(full.get("issue_title")).strip():
        return _s(full.get("issue_title")).strip().rstrip(".")   # 원문 대조 검토가 붙인 쟁점 제목 그대로
    if full.get("is_cross_border_check") and _s(full.get("clause_title")).strip():
        return _s(full.get("clause_title")).strip().rstrip(".")   # 국제계약 체크리스트 제목은 이미 쟁점 문장이다
    t = _s(issue.get("issue_title") or full.get("issue_title")).strip()
    t = re.sub(r"^\s*\[[^\]]{1,20}\]\s*", "", t)
    if not t or len(t) > 60:
        # 제목이 없거나 문제 서술 그대로인 지적은 조 제목으로 부른다 — 문제는 "현재·문제" 칸이 한 번 말한다.
        ct = re.sub(r"^\s*제\s*\d+\s*조\s*", "", _s(issue.get("clause_title") or full.get("clause_title")))
        if not ct.strip(" []()") and art_titles:
            ct = art_titles.get(_art_of(_s(issue.get("display_path") or full.get("display_path"))), "")
        ct = re.sub(r"^[\[(]|[\])]$", "", ct.strip()).strip()
        if ct:
            return f"{ct} 문구 보완"
        head = re.split(r"\s+—\s+|:\s|;\s", _clean(t, keep_law=bool(full.get("is_deal_core_risk"))) or t)[0]
        return (head if len(head) <= 70 else re.split(r",\s", head)[0]).rstrip(". ") or "문구 보완"
    t = _clean(t, keep_law=bool(full.get("is_deal_core_risk"))) or t
    return t.rstrip(".")


def _level(issue: dict[str, Any], full: dict[str, Any]) -> str:
    cat = _s(full.get("review_category") or issue.get("review_category"))
    if cat:
        return {"필수수정": "필수", "권장수정": "권장", "체결 전 확인": "중요", "수용 가능한 위험": "결정"}.get(cat, "권장")
    sev = _s(issue.get("severity") or full.get("risk_tier")).upper()
    return "필수" if sev == "HIGH" else "권장"


def _plain_triplet(issue: dict[str, Any], full: dict[str, Any], core: dict[str, Any] | None) -> tuple[str, str]:
    """(현재 조건, 우리에게 생길 문제) — 데이터의 문장에서 고른다."""
    if core:
        current = _first(core.get("failed_protection"), limit=220, keep_law=True)
        problem = _first(f"{_s(core.get('event')).rstrip('.')}하면 {_s(core.get('loss'))}".replace("하면하면", "하면"),
                         limit=220, keep_law=True)
        return _end(current), _end(problem)
    lp = _s(full.get("loss_path_text") or issue.get("loss_path_text"))
    if lp:
        ev, failed, loss = _split_arrow(lp)
        if failed and loss:
            return _end(_first(failed, limit=220)), _end(_first(f"{ev} → {loss}" if ev else loss, limit=220))
    problem_src = _s(full.get("problem") or issue.get("problem") or full.get("rewrite_reason"))
    risk_src = _s(full.get("our_company_risk") or full.get("legal_business_reason") or issue.get("legal_business_reason"))
    current = _first(problem_src, limit=200)
    problem = _first(risk_src, limit=200)
    if not problem or _flat(problem) == _flat(current):
        rest = _sentences(_clean(problem_src))
        problem = " ".join(rest[1:3]) if len(rest) > 1 else ""
    return _end(current), _end(problem)


def _action_text(issue: dict[str, Any], full: dict[str, Any], core: dict[str, Any] | None, has_rw: bool) -> str:
    acts = [str(a) for a in (core or {}).get("action") or full.get("required_actions") or issue.get("required_actions") or []]
    first_act = next((a for a in acts if not re.search(r"^\s*(?:체결\s*전|사업부)", a)), "")
    if has_rw:
        base = _clean(first_act, keep_law=True) if first_act else ""
        if not base:
            neg = _s(full.get("negotiation_position") or issue.get("negotiation_position"))
            base = _first(neg, limit=160) if neg and not re.search(r"반발 가능성|명확화 차원", neg) else ""
        return _end(base or "별첨 문구로 수정을 요청합니다")
    return _end(_clean(first_act, keep_law=True) if first_act else "아래 확인 결과에 따라 협상 여부를 정합니다")


def build_business_brief(
    *,
    clause_results: list[dict[str, Any]] | None,
    high_issues: list[dict[str, Any]] | None,
    medium_issues: list[dict[str, Any]] | None,
    user_review_coverage: list[dict[str, Any]] | None = None,
    deal_assessment: dict[str, Any] | None = None,
    revision_set_check: dict[str, Any] | None = None,
    delivery_remediations: list[dict[str, Any]] | None = None,
    clauses: list[Any] | None = None,
    contract_text: str = "",
    answers: dict[str, Any] | None = None,
    filename: str | None = None,
    our_role: str = "",
    apply_report: list[dict[str, Any]] | None = None,
    overall_recommendation: str = "",
    source_note: str = "",
    deal_scenarios: dict[str, Any] | None = None,
    verification: dict[str, Any] | None = None,
    commercial_terms: list[dict[str, Any]] | None = None,
    our_labels: list[str] | None = None,
    their_labels: list[str] | None = None,
) -> BusinessBrief:
    from runtime.review.requested_clause_review import dedupe_request_rows

    # 요청은 의미 기준으로 한 번씩 — 조항 지목 요청 검토 행과 같은 조항을 가리키는 다른 단계의 행은 뺀다(2026-11-03).
    user_review_coverage = dedupe_request_rows(user_review_coverage)
    deal = deal_assessment if isinstance(deal_assessment, dict) and deal_assessment.get("active") else None
    core_by_id = {_s(c.get("id")): c for c in (deal or {}).get("core_risks") or [] if isinstance(c, dict)}
    by_id: dict[str, dict[str, Any]] = {}
    for cr in clause_results or []:
        if isinstance(cr, dict):
            for k in (_s(cr.get("finding_id")), _s(cr.get("clause_id"))):
                if k:
                    by_id.setdefault(k, cr)
    held_ids = {
        _s(h.get("clause_id")) for h in ((revision_set_check or {}).get("held") or []) if isinstance(h, dict)
    }
    held_reason = {
        _s(h.get("clause_id")): _s(h.get("reason")) for h in ((revision_set_check or {}).get("held") or []) if isinstance(h, dict)
    }
    withdrawn = {
        p.strip() for r in (delivery_remediations or []) if isinstance(r, dict)
        and re.search(r"LANGUAGE_QUALITY|STATUTE|GROUNDING", _s(r.get("code")))
        for p in re.split(r"[,;]", _s(r.get("clauses"))) if p.strip()
    }
    answers_text = " ".join(_s(v) for v in (answers or {}).values())
    art_titles: dict[str, str] = {}
    for c in clauses or []:
        num = _s(c.get("article_number") if isinstance(c, dict) else getattr(c, "article_number", ""))
        ttl = _s(c.get("clause_title") or c.get("title") if isinstance(c, dict) else getattr(c, "title", ""))
        if num and ttl.strip() and num not in art_titles:
            art_titles[num] = ttl.strip()

    revisions: list[BriefItem] = []
    checks: list[BriefItem] = []
    decisions: list[BriefItem] = []
    appendix: list[AppendixEdit] = []
    trace: dict[str, list[str]] = {}
    seen_topics: set[str] = set()

    issues = [d for d in (high_issues or []) if isinstance(d, dict)] + [d for d in (medium_issues or []) if isinstance(d, dict)]
    for issue in issues:
        fid = _fid(issue)
        full = by_id.get(_s(issue.get("clause_id"))) or by_id.get(fid) or {}
        if full.get("brief_merge_into") or issue.get("brief_merge_into"):
            # 영문·추가 문단 수정 짝 항목 — 본 항목 아래 수정 문구로만 싣는다(아래 translation_ids)
            continue
        if full.get("excluded_from_brief") or issue.get("excluded_from_brief"):
            # 시스템이 다른 계약 유형의 문안·계약 유형과 맞지 않는 룰로 판정한 항목 — 전달본에 싣지 않는다(내부본에만 사유와 함께).
            continue
        cid = _s(full.get("clause_id") or issue.get("clause_id"))
        core = core_by_id.get(cid)
        topic_key = f"core:{cid}" if core else f"f:{fid}"
        if topic_key in seen_topics:
            continue
        seen_topics.add(topic_key)
        rw, ri = _rewrite_of(full, issue)
        cat = _s(full.get("review_category") or issue.get("review_category") or (core or {}).get("category"))
        title = _title(issue, full, art_titles)
        path = _s(issue.get("display_path") or full.get("display_path"))
        current, problem = _plain_triplet(issue, full, core)
        rq = bool(full.get("is_requested_clause_review"))
        if rq or full.get("is_cross_border_check"):
            # 조항 지목 요청 검토는 현재 조건·위험·조치를 따로 적어 온다 — 다른 칸의 문장을 고르지 않고 그대로 쓴다.
            current = _end(_first(_s(full.get("brief_current")), limit=700, keep_law=True)) or current
            problem = _end(_first(_s(full.get("brief_risk")), limit=700, keep_law=True)) or problem
        status, status_reason, impact = "", "", ""
        if rw and ri.get("held") and full.get("integrity_held") and cid not in held_ids:
            # 수정 문구 무결성 검사가 문구만 거둔 항목(원문 유지) — 쟁점은 확인 항목으로 그대로 전달하고, 검토의견서 전체를
            # 보류하지 않는다. 사업팀에 잘못된 문구가 나가지 않으므로 막을 이유가 없다(2026-12-02). 거둔 사유는 법무 기록에 남아 있다.
            rw = ""
        if rw and (ri.get("held") or cid in held_ids):
            status = STATUS_PENDING
            status_reason = (_clean(_s(ri.get("hold_reason") or held_reason.get(cid)), keep_law=True)
                             or "수정안을 함께 반영할 때 기존 보호가 줄어드는지 확인하지 못했다").rstrip(".")
            impact = ("필수 수정이라 이 확인이 끝나기 전에는 체결을 미뤄야 합니다." if _level(issue, full) == "필수"
                      else "권장 수정이라 체결을 막지는 않지만, 확인 전까지 현재 문구가 유지됩니다.")
            rw = ""
        if rw and path and path in withdrawn:
            status, status_reason = STATUS_PENDING, "수정 문구가 완결되지 않아 다시 쓰는 중"
            impact = "확인 전까지 현재 문구가 유지됩니다."
            rw = ""
        level = _level(issue, full)
        # 미확정 조건·위치 대조는 별첨에 실을 문구로 한다.
        undecided: list[str] = []
        edit: AppendixEdit | None = None
        if rw:
            target = _s(ri.get("target_text")).strip()
            loc = _s(ri.get("edit_location") or path).strip()
            edit_type = _s(ri.get("edit_type") or "replace")
            loc_clean = re.sub(r"\s*(?:교체|해당 문장 보완)\s*$", "", loc)
            if edit_type == "replace" and target:
                hosts = _host_paths(target, clauses)
                if hosts and _art_of(loc) and all(_art_of(h) not in _arts_in(loc) for h in hosts):
                    # 위치 표기("제2조 일정표 / 제6조 ②")는 사람이 읽는 꼬리표다. 고칠 문장이 원문에서 실제로 찾아졌으면 그 조항이 정답
                    # 위치다 — 꼬리표가 어긋났다고 전달본을 막지 않고 찾은 위치로 바로잡는다(변경추적본도 위치 표기가 아니라 고칠 문장으로
                    # 반영한다). 반복된 전달 보류(2026-12-07 매거진C 협업 계약: '수정 위치와 고칠 문장이 있는 조항이 다르다')의 원인.
                    loc_clean = hosts[0]
                elif hosts and hosts[0] != loc_clean and re.search(r"제\s*\d+\s*(?:항|호)", hosts[0]):
                    # 고칠 문장이 실제로 든 가장 좁은 항·호로 적는다 — 위치와 문안의 조항번호를 맞춘다.
                    loc_clean = hosts[0]
            undecided = undecided_terms(rw, contract_text=contract_text, answers_text=answers_text)
            if status != STATUS_PENDING:
                replace_part = _s(ri.get("replacement_text")).strip() or rw
                if edit_type in ("insert_after", "new_clause") and not target:
                    mode, cur, new, added = "항 신설", "", rw, ""
                    m_no = re.search(r"(?:Article|Section|Clause)\s+(\d+\.\d+)|제\s*\d+\s*조(?:\s*의\s*\d+)?|제\s*\d+\s*항",
                                     _s(ri.get("edit_location")), re.I)
                    if m_no:
                        loc_clean = _s(ri.get("edit_location")).strip()
                elif target and replace_part.startswith(target.rstrip(" ‘’'\"“”")) and len(replace_part) > len(target):
                    # 원문 끝의 짝 없는 따옴표(원본 문서의 군더더기)는 무시하고 덧붙는 문장만 보인다.
                    base = target.rstrip(" ‘’'\"“”")
                    mode, cur, new, added = "문장 추가", base, replace_part, replace_part[len(base):].strip()
                elif target and len(target) < len(_s(full.get("original_text"))):
                    mode, cur, new, added = "문장 교체", target, replace_part, ""
                else:
                    mode, cur, new, added = "조항 교체", target or _s(full.get("original_text")), rw, ""
                    para = _best_paragraph(cur, rw)
                    if para is not None:
                        # 여러 항으로 된 조를 한 단락 문안으로 "조항 교체" 하면 다른 항이 사라진 것처럼 읽힌다 — 수정본이 실제로
                        # 바꾸는 항(가장 비슷한 단락)만 위치·현재 문구로 적는다(docx_redline 과 같은 기준).
                        no, cur = para
                        loc_clean = re.sub(r"\s*제\s*\d+\s*항.*$", "", loc_clean) + f" 제{no}항"
                        mode = "항 교체"
                from runtime.review.text_diff import diff_segments

                undecided = list(dict.fromkeys(undecided + [_s(x) for x in full.get("undecided_terms") or []]))
                segs = [["+", new.strip()]] if mode == "항 신설" else [list(x) for x in diff_segments(cur.strip(), new.strip())]
                edit = AppendixEdit(no="", item_no="", location=loc_clean, mode=mode, current_text=cur.strip(),
                                    new_text=new.strip(), added_text=added, undecided=undecided, segments=segs)
        if full.get("undecided_labels"):
            # 문안의 [  ] 가 무엇인지 항목 이름으로("선적 기한(주)") — 문장 조각을 나열하지 않는다(2026-11-27)
            undecided = [_s(x) for x in full["undecided_labels"]]
            if edit is not None:
                edit.undecided = list(undecided)
        if edit is not None:
            edit.undecided = grounded_undecided(edit.undecided, edit.new_text)
            undecided = list(edit.undecided)
        elif rw:
            undecided = grounded_undecided(undecided, rw)
        kind = KIND_REVISION if (rw or (status == STATUS_PENDING)) else KIND_CHECK
        if cat == _CAT_ACCEPT:
            kind = KIND_DECISION
        acts = [str(a) for a in ((core or {}).get("action") or full.get("required_actions") or issue.get("required_actions") or [])]
        _sev = _s(full.get("risk_tier") or issue.get("severity") or issue.get("risk_tier")).upper()
        item = BriefItem(
            no="", kind=kind, level=level, title=title, clauses=[path] if path else [],
            current=current, problem=problem, action=_action_text(issue, full, core, bool(rw) or status == STATUS_PENDING),
            loss=_s((core or {}).get("loss")),
            status=status, status_reason=status_reason, impact=impact, undecided=undecided, sources=[fid, cid],
            risk=_sev if _sev in ("HIGH", "MEDIUM", "LOW") else "",
            action_type=(cat if cat in ("필수수정", "권장수정", "체결 전 확인", "사업부 결정", "현행 유지") else ""),
            clause_title=_s(full.get("clause_title") or issue.get("clause_title")).strip(),
            existing=_end(_first(_s(full.get("existing_protection_note")), limit=400, keep_law=True)),
            limits=_end(_first(_s(full.get("legal_limits")), limit=400, keep_law=True)),
            recommendation=_end(_first(_s(full.get("recommendation")), limit=400, keep_law=True)),
            fallback=_end(_first(_s(full.get("fallback")), limit=400, keep_law=True)),
            benefit=_end(_first(_s(full.get("benefit")), limit=300, keep_law=True)),
            acceptance=_end(_first(_s(full.get("acceptance")), limit=200, keep_law=True)),
        )
        if (rq or full.get("is_cross_border_check")) and _s(full.get("brief_action")).strip():
            item.action = _end(_first(_s(full.get("brief_action")), limit=500, keep_law=True))
        # 조치 가운데 확인·결정은 해당 절로 보낸다(설명은 이 항목에서 한 번).
        used_action = next((a for a in acts if not re.match(r"^\s*(?:체결\s*전|사업부)", a)), "") if kind == KIND_REVISION else ""
        for a in acts:
            if re.match(r"^\s*사업부\s*(?:판단|결정)", a) and _not_business_decision(a):
                # 상대방 동의·수용 여부, 법률 효력은 사업부가 정할 수 없다 — 협상 결과 확인으로 옮긴다(2026-11-03 지시 4항).
                body = re.sub(r"^\s*사업부\s*(?:판단|결정)\s*(?:필요)?\s*[:：]\s*", "", a)
                body = re.sub(r"\s*(?:은|는)?\s*사업부가?\s*(?:최종\s*)?(?:결정|정할\s*것|확정)\.?$", "", body).rstrip(". ")
                item.checks.append(CheckRow(what=_end(_clean(body, keep_law=True)).rstrip(".") + " (협상 결과 확인)",
                                            who="사업부(협상)·법무", when="서명 전"))
                continue
            if re.match(r"^\s*사업부\s*(?:판단|결정)", a):
                dec = BriefItem(
                    no="", kind=KIND_DECISION, level="결정", title=title, clauses=item.clauses,
                    current="", problem="",
                    action=_end(_clean(re.sub(r"^\s*사업부\s*(?:판단|결정)\s*(?:필요)?\s*[:：]\s*", "", a), keep_law=True)),
                    sources=[fid, cid],
                )
                setattr(dec, "_owner", item)
                decisions.append(dec)
            elif a != used_action:
                item.checks.append(CheckRow(what=_check_text(a), who=_who(a), when=_when(a)))
        for c in full.get("brief_checks") or []:
            if isinstance(c, dict) and _s(c.get("what")).strip():
                item.checks.append(CheckRow(what=_end(_s(c.get("what")).strip()).rstrip("."), who=_s(c.get("who")),
                                            when=_s(c.get("when"))))
        if kind == KIND_CHECK and not item.checks:
            item.checks.append(CheckRow(what=item.action.rstrip("."), who=_who(item.action), when=_when(item.action)))
        # 협상 메모가 사업부에 남긴 선택("수치는 사업부가 정할 사항", "분할 지급은 사업부가 판단할 협상안")은 결정사항으로 —
        # 수정 문구에 숫자를 지어 넣지 않은 대신 누가 정하는지 보여야 한다.
        neg = _s(full.get("negotiation_position") or issue.get("negotiation_position"))
        for sent in _sentences(neg):
            for part in re.split(r"(?<=[고며])\s*,\s*|,\s+", sent):
                if re.search(r"사업부가?\s*(?:정할|판단할|결정할|정해야|판단해야)", part):
                    dec = BriefItem(no="", kind=KIND_DECISION, level="결정", title=title, clauses=item.clauses,
                                    current="", problem="",
                                    action=_end(re.sub(r"(?:이고|이며|고|며)\s*$", "", _clean(part, keep_law=True).rstrip(". "))),
                                    sources=[fid, cid])
                    setattr(dec, "_owner", item)
                    decisions.append(dec)
        if kind == KIND_DECISION:
            item.action = _end(_clean(acts[0], keep_law=True)) if acts else "남는 위험을 감수할지 사업부가 정합니다."
        {KIND_REVISION: revisions, KIND_CHECK: checks, KIND_DECISION: decisions}[kind].append(item)
        if edit is not None:
            item_ref = item
            edit.item_no = ""  # 번호는 아래에서
            appendix.append(edit)
            item_ref.appendix = "pending-link"
            setattr(edit, "_item", item_ref)
            setattr(edit, "_src", cid)
            # 법령 준수를 위한 축소 수정(원칙 8) — 출력 품질 게이트의 '수정 방향 위반' 에서 뺀다
            setattr(edit, "_compliance", _s(full.get("compliance_basis")).strip())
        # 같은 요청의 다른 수정(조항 지목 검토 13.3 신설 + 4.1 로열티 존속 등) — 한 쟁점 아래 모든 수정 문구를 싣는다.
        # 화면 카드·변경추적본에는 있는데 검토의견서 별첨에 대표 수정 하나만 실리던 문제(2026-11-03).
        _tids = [_s(x) for x in full.get("translation_ids") or []]
        if rq or _tids:
            for sid in (list(issue.get("related_clause_ids") or []) if rq else []) + _tids:
                sib = by_id.get(_s(sid)) or {}
                if _s(sid) in _tids:
                    if _s(sib.get("brief_merge_into")) != cid:
                        continue
                elif not sib.get("is_requested_clause_review") or sib.get("request_index") != full.get("request_index"):
                    continue
                srw, sri = _rewrite_of(sib, {})
                if not srw:
                    continue
                spath = _s(sib.get("display_path"))
                if spath and spath not in item.clauses:
                    item.clauses.append(spath)
                s_target = _s(sri.get("target_text")).strip()
                s_new = (_s(sri.get("replacement_text")).strip() or srw) if s_target else srw
                from runtime.review.text_diff import diff_segments as _ds

                s_mode = "항 신설" if not s_target else "문장 교체"
                s_edit = AppendixEdit(
                    no="", item_no="", location=_s(sri.get("edit_location") or spath).strip(), mode=s_mode,
                    current_text=s_target, new_text=s_new,
                    undecided=list(dict.fromkeys(undecided_terms(s_new, contract_text=contract_text, answers_text=answers_text)
                                                 + [_s(x) for x in sib.get("undecided_terms") or []])),
                    segments=[["+", s_new]] if not s_target else [list(x) for x in _ds(s_target, s_new)])
                if full.get("undecided_labels"):
                    s_edit.undecided = [_s(x) for x in full["undecided_labels"]]   # 짝 항목도 같은 항목 이름으로
                s_edit.undecided = grounded_undecided(s_edit.undecided, s_new)
                for u in s_edit.undecided:
                    if u not in item.undecided:
                        item.undecided.append(u)
                appendix.append(s_edit)
                item.appendix = "pending-link"
                setattr(s_edit, "_item", item)
                setattr(s_edit, "_src", _s(sid))

    # 거래 판단 핵심 위험 가운데 조항 finding 이 아닌 것(수용 위험·순수 확인) — 같은 쟁점이 이미 실렸으면 넘긴다.
    for cid, core in core_by_id.items():
        if f"core:{cid}" in seen_topics:
            continue
        seen_topics.add(f"core:{cid}")
        acts = [str(a) for a in core.get("action") or []]
        current, problem = _plain_triplet({}, {}, core)
        decided = [a for a in acts if re.match(r"^\s*사업부\s*(?:판단|결정)", a)]
        title = _clean(_s(core.get("title")), keep_law=True).rstrip(".")
        if core.get("category") == _CAT_ACCEPT:
            decisions.append(BriefItem(no="", kind=KIND_DECISION, level="결정", title=title, clauses=[_s(core.get("path"))],
                                       current=current, problem=problem,
                                       action=_end(_clean(decided[0] if decided else "남는 위험의 수용 여부를 사업부가 정합니다", keep_law=True)),
                                       sources=[cid]))
            continue
        item = BriefItem(no="", kind=KIND_CHECK, level="중요" if _s(core.get("tier")) == "HIGH" else "확인", title=title,
                         loss=_s(core.get("loss")),
                         clauses=[_s(core.get("path"))] if core.get("path") else [], current=current, problem=problem,
                         action=_end(_clean(next((a for a in acts if a not in decided), "아래 사항을 확인합니다"), keep_law=True)),
                         sources=[cid])
        for a in acts:
            if a in decided:
                dec = BriefItem(no="", kind=KIND_DECISION, level="결정", title=title, clauses=item.clauses,
                                current="", problem="",
                                action=_end(_clean(re.sub(r"^\s*사업부\s*(?:판단|결정)\s*(?:필요)?\s*[:：]\s*", "", a), keep_law=True)),
                                sources=[cid])
                setattr(dec, "_owner", item)
                decisions.append(dec)
            else:
                item.checks.append(CheckRow(what=_check_text(a), who=_who(a), when=_when(a)))
        if item.checks:
            checks.append(item)

    # 그 밖의 체결 전 확인(거래 판단의 체크리스트) — 이미 항목에 실린 확인은 빼고, 사업부 판단은 결정사항으로.
    general: list[CheckRow] = []
    used = {_check_key(c.what) for it in revisions + checks for c in it.checks}
    for line in (deal or {}).get("closing_checklist") or []:
        line = _s(line)
        if re.search(r"사업부\s*(?:판단|결정)", line):
            act = re.sub(r"\s*(?:을|를)?\s*사업부\s*(?:판단|결정)\s*(?:필요)?\s*$", "", _clean(line, keep_law=True).rstrip("."))
            decisions.append(BriefItem(no="", kind=KIND_DECISION, level="결정", title="", clauses=[], current="", problem="",
                                       action=_end(act)))
            continue
        k = _check_key(line)
        if k in used:
            continue
        used.add(k)
        general.append(CheckRow(what=_check_text(line), who=_who(line), when=_when(line)))

    # 연결된 항목이 없는 요청의 조치(예: 우리가 임대인일 때 "우리 측 부담" 요청) — 답만 있고 할 일이 사라지지 않게 한다.
    for row in user_review_coverage or []:
        if not isinstance(row, dict):
            continue
        ids = row.get("matched_finding_ids") or []
        if isinstance(ids, str):
            ids = re.findall(r"[\w\-]+", ids)
        if ids or row.get("is_comprehensive_scope"):
            continue
        for a in re.split(r";\s*|\n", _s(row.get("required_action"))):
            a = a.strip()
            if not a or re.match(r"^\s*선택\s*[:：]", a) or re.search(r"사업부\s*(?:판단|결정)", a):
                continue   # 선택 사항은 답에, 사업부 판단은 결정사항에 — 확인 목록에 또 싣지 않는다
            k = _check_key(a)
            if k in used:
                continue
            used.add(k)
            general.append(CheckRow(what=_check_text(a), who=_who(a), when=_when(a)))
        judg = _s(row.get("judgment") or row.get("conclusion"))
        if re.search(r"사업부\s*(?:판단|결정)", judg):
            risks = [x.strip() for x in _s(row.get("residual_risk")).splitlines() if x.strip()]
            decisions.append(BriefItem(
                no="", kind=KIND_DECISION, level="결정", title=_flat(_s(row.get("normalized_issue")))[:80],
                clauses=[], current="", problem=_end("; ".join(_clean(x, keep_law=True).rstrip(".") for x in risks[:3])),
                action=("위 부담 가운데 받아들일 범위를 정합니다(사업부 판단)." if re.search(r"수용\s*범위", judg)
                        else _end(_clean(judg, keep_law=True))),
                sources=[_s(row.get("issue_id"))],
            ))
        # 답이 문장 추가를 권하면(proposed_clauses) 그 문장을 별첨에 싣고, 넣을지는 사업부 결정으로 — 답에 "아래 한 문장" 이라
        # 적혀 있는데 전달본에 문장이 없으면 할 일을 알 수 없다(11-02 실측, 용역 재위탁). 위치가 정해지지 않은 선택 문장이라
        # 수정본에 자동 반영된 것으로 보이지 않게 "선택 시 추가" 로 둔다.
        props = row.get("proposed_clauses") or []
        if isinstance(props, str):
            props = [props] if props.strip() and not props.strip().startswith("[") else []
        props = [_s(x).strip() for x in props if _s(x).strip()]
        if props:
            dec = BriefItem(
                no="", kind=KIND_DECISION, level="결정", title=_flat(_s(row.get("normalized_issue")))[:80],
                clauses=[_s(p) for p in (row.get("relevant_clause_paths") or []) if isinstance(row.get("relevant_clause_paths"), list)][:2],
                current="", problem="",   # 이유는 요청 답변이 이미 말한다 — 되풀이하지 않는다
                action="별첨 문장을 넣을지 정합니다 — 넣기로 하면 법무가 넣을 조항을 정합니다.",
                sources=[_s(row.get("issue_id"))],
            )
            decisions.append(dec)
            for ptxt in props:
                e = AppendixEdit(no="", item_no="", location="위치 미정 — 업무 범위 조항 또는 부속합의서", mode="선택 시 추가",
                                 current_text="", new_text=ptxt,
                                 undecided=undecided_terms(ptxt, contract_text=contract_text, answers_text=answers_text))
                setattr(e, "_item", dec)
                appendix.append(e)

    # 사용자 답변이 정한 사업 결정(예: 주차장 부지 담보 미설정) — 그 결정의 범위만 적는다.
    for p in (deal or {}).get("protections") or []:
        if not isinstance(p, dict):
            continue
        m = re.search(r"사용자 결정:\s*([^)]+)\)", _s(p.get("assessment")))
        if m:
            decisions.append(BriefItem(
                no="", kind=KIND_DECISION, level="결정됨", title=_s(p.get("label")), clauses=[_s(p.get("path"))],
                current="", problem=_end(_first(_s((p.get("limits") or [""])[0]) or _s(p.get("assessment")).split("—")[0],
                                                limit=200, keep_law=True)),
                action=_end(f"사업부 답변대로 진행(‘{m.group(1).strip()[:40]}’) — 이 결정은 이 담보에 한정되며 다른 위험의 수용을 뜻하지 않습니다"),
                sources=[_s(p.get("key"))],
            ))

    # 원문 공란(미확정 상업조건) — 값은 정하지 않는다. 사용자 답변 값은 '상대방 합의 전 제안값'으로만 적는다(2026-11-13).
    from runtime.review.output_quality_gate import is_blank_or_choice

    for t in commercial_terms or []:
        if not isinstance(t, dict) or not _s(t.get("label")):
            continue
        if _s(t.get("blank")).strip() and not is_blank_or_choice(_s(t.get("blank"))):
            continue   # 글자가 채워진 대괄호(브랜드·제목)는 공란이 아니다 — 이미 저장된 검토 결과에도 적용(2026-12-02)
        uv = _s(t.get("user_value"))
        decisions.append(BriefItem(
            no="", kind=KIND_DECISION, level="결정", title=_s(t.get("label")), clauses=[_s(t.get("path"))] if t.get("path") else [],
            current="", problem="",
            action=(f"{t['label']}({_s(t.get('path'))} 공란 '{_s(t.get('blank'))}')을 상대방과 확정합니다"
                    + (f" — 사용자 답변 '{uv}'은 상대방 합의 전 제안값입니다." if uv else " — 아직 정해지지 않았습니다.")),
            sources=[f"commercial:{t['label']}"],
            risk="LOW"))   # 공란 자체는 위험 등급의 근거가 아니다 — 실제 위험 쟁점보다 앞에 세우지 않는다

    # 같은 결정 문장 중복 제거
    uniq_dec: list[BriefItem] = []
    for d in decisions:
        if any(_flat(d.action) == _flat(x.action) for x in uniq_dec):
            continue
        uniq_dec.append(d)
    decisions = uniq_dec

    # 변경추적본 적용 결과 — 수정안이 원본 문서에 실제로 들어갔는지(위치를 못 찾았거나 보류되면 확정 수정안으로 보이지 않게).
    applied_by_id = {_s(r.get("clause_id")): r for r in apply_report or [] if isinstance(r, dict)}
    _shown_groups: dict[Any, str] = {}
    for e in appendix:
        owner = getattr(e, "_item")
        if e.mode == "선택 시 추가":
            # 사업부가 넣을지 정하는 선택 문장(위치 미정) — 설계상 변경추적본에 넣지 않는다. 반영 대상이 아니므로
            # '파일 미반영' 으로 판정해 전달본을 막으면 안 된다(2026-12-01 실측: 검토의견서 생성 불가).
            continue
        src_id = getattr(e, "_src", None)
        rep = applied_by_id.get(src_id) if src_id else None
        rep = rep or next((applied_by_id[s] for s in owner.sources if s in applied_by_id), None)
        # Word 수락본 대조에서 재생성 후에도 없던 수정안 — 제안 문구는 보이되 '파일 미반영' 으로 적는다(2026-11-12)
        src_crs = [by_id[x] for x in [src_id, *owner.sources] if x and x in by_id]
        if src_crs and all(str(c.get("risk_tier") or "").upper() not in ("HIGH", "MEDIUM")
                           and not c.get("is_cross_border_check") for c in src_crs):
            # LOW(정리 사항) 문구는 설계상 변경추적본에 넣지 않는다(docx_redline 적용 대상 = HIGH/MEDIUM) — 반영 대상이
            # 아니므로 '파일 미반영' 으로 전달본을 막지 않는다(2026-12-04 실측: 서명란 각자대표·자동 연장 문구로 다운로드 실패).
            continue
        nr = next((c for c in src_crs if c.get("apply_status") == "제안만 있음·파일 미반영"), None)
        if nr is not None or (rep is None and apply_report is not None and e.new_text):
            e.applied = "제안만 있음·파일 미반영"
            owner.status = STATUS_PENDING
            owner.status_reason = ("제안만 있음·파일 미반영 — "
                                   + (_s(nr.get("apply_status_reason")) if nr is not None else "변경추적본 생성 대상에서 빠짐")).rstrip(" —")
            owner.impact = owner.impact or "이 수정 문구는 Word 수정본에 들어 있지 않아 최종본으로 쓸 수 없습니다."
            continue
        if rep is None:
            continue
        if rep.get("status") == "applied":
            e.applied = "applied"
            if rep.get("segments"):
                # 변경추적본에서 읽은 조항 범위의 변경 표시를 그대로 쓴다 — 화면·검토의견서·파일이 같은 조각(지시 4항).
                g = rep.get("change_group")
                own_cur, own_new = e.current_text, e.new_text
                e.segments = [list(x) for x in rep["segments"]]
                if g is not None and sum(1 for r in applied_by_id.values() if r.get("change_group") == g) > 1:
                    # 한 단락에 다른 쟁점의 수정도 들어 있다 — 이 쟁점의 변경만 표시하고 남의 변경은 원문으로 둔다
                    # (2026-12-10 실측: 제23조 두 쟁점 카드에 같은 변경 조각이 두 번 실림)
                    e.segments = _own_changes(e.segments, own_cur, own_new)
                e.current_text = _s(rep.get("before"))
                e.new_text = _s(rep.get("after"))
                if g in _shown_groups:
                    e.same_clause = _shown_groups[g]
                else:
                    _shown_groups[g] = e.location
        elif apply_report is not None:
            e.applied = _s(rep.get("reason")) or "변경추적본에 자동 적용하지 못함"
            if owner.status != STATUS_PENDING:
                owner.status = STATUS_PENDING
                owner.status_reason = f"변경추적본 자동 적용 보류 — {e.applied}"
                owner.impact = ("필수 수정이라 이 확인이 끝나기 전에는 체결을 미뤄야 합니다." if owner.level == "필수"
                                else "확인 전까지 변경추적본·클린본에는 현재 문구가 유지됩니다.")

    # ── 쟁점 카드: 수정·확인·결정을 위험도순으로 한 줄에 세운다(지시 4항) ─────────────────────
    with_edit = {id(getattr(e, "_item")) for e in appendix}
    cards: list[BriefItem] = list(revisions) + list(checks) + [
        d for d in decisions if d.title and getattr(d, "_owner", None) is None and (any(d.clauses) or id(d) in with_edit)]
    risk_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    act_rank = {"필수수정": 0, "체결 전 확인": 1, "사업부 결정": 2, "권장수정": 3, "현행 유지": 4}

    def _clause_order(it: BriefItem) -> tuple[int, ...]:
        from runtime.review.clause_label import clause_path_key
        k = clause_path_key(next((c for c in it.clauses if c), "")) or ()
        return tuple(int(x) if x.isdigit() else 999 for x in k) or (999,)

    for it in cards:
        if not it.action_type:
            it.action_type = {"필수": "필수수정", "권장": "권장수정", "중요": "체결 전 확인", "확인": "체결 전 확인",
                              "결정": "사업부 결정", "결정됨": "사업부 결정"}.get(it.level, "권장수정")
        if not it.risk:
            it.risk = "HIGH" if it.level in ("필수", "중요") else "MEDIUM"
        if it.action_type == "필수수정" and it.risk not in ("HIGH", "MEDIUM"):
            # 등급과 조치 분류를 맞춘다 — "필수수정인데 LOW" 는 내보내지 않는다(2026-11-27)
            it.risk = "MEDIUM"
    # 잔존 위험 점수: 등급 + 금액(상한 유무·규모) + 발생 가능성 + 사업 중단 + 회수 가능성 — 같은 등급·조치 안에서 큰 위험이 먼저.
    for it in cards:
        it.score, it.score_basis = _residual_score(it)
    cards.sort(key=lambda it: (risk_rank.get(it.risk, 3), act_rank.get(it.action_type, 5), -it.score, _clause_order(it)))
    for n, it in enumerate(cards, 1):
        it.no = f"쟁점 {n}"
    for n, it in enumerate([d for d in decisions if not d.no], 1):
        owner_item = getattr(it, "_owner", None)
        it.no = f"결정 {n}"
        if owner_item is not None and owner_item.no:
            it.see = owner_item.no
    for e in appendix:
        owner = getattr(e, "_item")
        e.item_no = owner.no
        e.no = f"{owner.no} 수정 문구"
        owner.appendix = e.no
        if e not in owner.edits:
            owner.edits.append(e)
    for it in revisions + checks + decisions:
        for src in it.sources:
            if src and it.no not in trace.setdefault(src, []):
                trace[src].append(it.no)

    # 요청사항 답변 — 빠짐없이, 항목 번호로 잇는다.
    reqs: list[RequestAnswer] = []
    for row in user_review_coverage or []:
        if not isinstance(row, dict):
            continue
        ids = row.get("matched_finding_ids") or []
        if isinstance(ids, str):
            ids = re.findall(r"[\w\-]+", ids)
        order = {"수정": 0, "확인": 1, "결정": 2}
        ids = list(ids) + [_s(row.get("issue_id"))]
        linked = sorted({no for i in ids for no in trace.get(i, [])},
                        key=lambda x: (order.get(x.split()[0], 9), int(x.split()[1])))
        ans = _s(row.get("judgment") or row.get("direct_answer") or row.get("conclusion"))
        topic = _s(row.get("topic"))
        _brief_ans = _s(row.get("brief_answer"))   # 거래 흐름 단계가 만든 요지(2026-11-09) — 자르지 않는다
        if row.get("is_comprehensive_scope") or topic == "deal:draft":
            # 건수는 이 전달본의 항목 수로 말한다 — 내부 분류(필수수정·체결 전 확인…)의 건수를 옮기면 본문과 숫자가 어긋난다.
            ans = (f"계약서 전체를 검토했습니다 — 수정 {len(revisions)}건, 계약 전 확인 {len(checks)}건"
                   + (f"(그 밖의 확인 {len(general)}건)" if general else "") + f", 사업부 결정 {len(decisions)}건")
            linked = []
        elif topic == "deal:other":
            ans = "계약 문언보다 서류 확인과 지급·등기 순서가 결론을 좌우합니다 — 3절 계약 전 확인사항에 모두 모았습니다"
            linked = []
        elif _brief_ans:
            ans = _brief_ans
        else:
            ans = re.sub(r"^거래 전체 판단:\s*", "", ans)
            head, sep, _tail = ans.partition(":")
            if sep and len(head.strip()) >= 4:
                ans = head.strip()   # 판단 요지만 — 근거 목록은 연결된 항목이 설명한다
            ans = _first(ans, limit=180, keep_law=True)
        ans = re.sub(r"아래\s*(?:한\s*)?문장", "별첨 문장", ans)   # 전달본에서 "아래" 는 가리키는 곳이 없다
        opt = _s(row.get("required_action"))
        if re.match(r"^\s*선택\s*[:：]", opt):
            ans = _end(ans) + " (선택) " + _end(_clean(re.sub(r"^\s*선택\s*[:：]\s*", "", opt), keep_law=True))
        reqs.append(RequestAnswer(
            index=_s(row.get("request_index") or len(reqs) + 1),
            request=_flat(_s(row.get("normalized_issue") or row.get("original_user_text")))[:120],
            answer=_end(ans), items=linked,
            status=_delivery_label(_s(row.get("request_status")), row),
            status_reason=_clean(_s(row.get("request_status_reason")), keep_law=True)[:160],
        ))
    # 요청 번호는 화면·검토의견서에서 1부터 이어지게(중복 행을 뺀 뒤 다시 매긴다)
    for n, ra in enumerate(reqs, 1):
        ra.index = str(n)


    # ── 검토 결론 — 계약 리스크로만 정한다(2026-11-27) ─────────────────────────────
    # 도구 상태(변경추적본 반영 실패·자동 적용 보류·필수 검증 미통과)는 결론을 바꾸지 않는다. 그런 상태가 있으면 전달본을
    # 사업팀에 내보내지 않고(delivery_blocked) 법무에게만 사유를 알린다 — 실패한 채로 사업팀에 나가면 안 된다.
    pending = [f"{it.no} {it.title}: {it.status_reason}" for it in revisions + checks if it.status == STATUS_PENDING]
    must = [it for it in revisions if it.level == "필수" or it.risk == "HIGH"]
    key_checks = [it for it in checks if it.level == "중요" or it.risk == "HIGH"]
    open_dec = [d for d in decisions if d.level != "결정됨"]
    open_req = [r for r in user_review_coverage or [] if isinstance(r, dict)
                and re.search(r"사실관계|법무 추가 확인|확인 불가|NEEDS_FACTS", _s(r.get("review_status")))]
    if must or key_checks or open_req or open_dec:
        verdict = "조건부 진행 가능"
    elif revisions or checks:
        verdict = "진행 가능(권장 수정 협의)"
    else:
        verdict = "진행 가능"
    if verdict.startswith("진행 가능") and _s(overall_recommendation).upper() in ("NEGOTIATE_BEFORE_SIGNING", "DO_NOT_SIGN"):
        # 내부 분석의 종합 권고가 "서명 전 협상" 이면 전달본도 무조건 진행으로 쓰지 않는다 — 두 문서가 한 판단이어야 한다.
        verdict = "조건부 진행 가능"
    must_confirm = [it for it in cards if _is_must_confirm(it)]
    n_pre = len(must_confirm) + len([d for d in open_dec if getattr(d, "_owner", None) is None and d not in cards])
    risk_rank_c = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    ranked = sorted([it for it in cards if it.action_type != "현행 유지"], key=lambda it: (risk_rank_c.get(it.risk, 3), -it.score))
    top = [it for it in ranked if it.risk == "HIGH"][:3]
    if verdict.startswith("조건부"):
        head = "조건부로 진행할 수 있습니다"
    elif verdict.startswith("진행 가능("):
        head = f"진행할 수 있습니다 — 다만 권장 수정 {len(revisions)}건은 협상에서 요청하는 것이 좋습니다"
    else:
        head = "현재 문안으로 진행할 수 있습니다"
    parts = [head + (f" — 체결 전 필수 확정 사항 {n_pre}건과 핵심 수정 {len(must)}건을 마친 뒤 서명하십시오" if verdict.startswith("조건부") else "") + "."]
    if top:
        parts.append("가장 큰 위험은 " + ", ".join(it.title for it in top) + "입니다.")
    others = len([it for it in cards if it.risk in ("MEDIUM", "LOW") and it.action_type not in ("현행 유지", "사업부 결정")])
    if others:
        parts.append(f"그 밖에 협상에서 요청할 수정·보완이 {others}건 있습니다.")
    if open_req:
        parts.append(f"요청 가운데 {len(open_req)}건은 계약 문언만으로 답을 확정하지 못했습니다.")
    concl = [" ".join(parts)]
    vsum = verification_summary(verification)
    # 수정 문구 하나가 확인되지 않았다고 검토의견서 전체를 막지 않는다(2026-12-07, 요구사항 v10) — 그 쟁점의 문구만 거두고
    # (hold_item) 나머지는 그대로 내보낸다. 사유는 법무에게만(held_items).
    _gloss_apply([], cards, decisions)
    keep_count = sum(1 for cr in clause_results or [] if isinstance(cr, dict) and cr.get("keep_as_is")
                     and not cr.get("dedup_suppressed"))
    title = "계약 검토 결과 (사업팀 전달본)"
    if filename:
        title += f" — {re.sub(r'^input_', '', _s(filename))}"
    brief = BusinessBrief(
        title=title, verdict=verdict, conclusion=concl, requests=_merge_same_requests(reqs), revisions=revisions, checks=checks,
        general_checks=general, decisions=decisions, appendix=appendix, pending=pending, keep_count=keep_count, trace=trace,
        cards=cards, source_note=source_note,
        agreements=list((deal_scenarios or {}).get("agreements") or []),
        scenarios=scenario_lines(deal_scenarios),
        verification=vsum,
    )
    for it in revisions + checks:
        if it.status == STATUS_PENDING:
            hold_item(brief, it, it.status_reason)
    for e in list(brief.appendix):
        if e.applied and e.applied != "applied":
            owner = getattr(e, "_item", None)
            if owner is not None:
                hold_item(brief, owner, f"변경추적본 미반영 — {e.applied}")
    if vsum.get("failed"):
        for u in vsum.get("unresolved") or []:
            reason = f"필수 검증 미해결 [{u.get('category')}] {u.get('detail')}"
            hit = items_at(brief, _s(u.get("paths")))
            if not hit:
                hit = _items_by_quote(brief, _s(u.get("detail")))
            for it in hit:
                hold_item(brief, it, reason)
            if not hit:
                # 어느 쟁점에도 묶이지 않는 검증 미해결(예: 우리 당사자 미확정)은 계약 전체의 수정 방향을 믿을 수 없다는 뜻 —
                # 수정 문구가 있는 쟁점 모두의 문구를 거두고, 분석(현재·위험·조치)은 그대로 내보낸다.
                for it in [x for x in brief.cards if x.edits or any(getattr(e, "_item", None) is x for e in brief.appendix)]:
                    hold_item(brief, it, reason)
                brief.held_items.append(f"(계약 전체) {reason}")
    # 출력 직전 품질 게이트(2026-12-02) — 질문 미답변·원문에 없는 인용·가짜 공란·조항 참조 오류·수정 방향 위반·도구 메시지 노출.
    # 실질 결함만 보류하고, 설명 문장의 표기 문제는 고쳐서 내보낸다(2026-12-07, 요구사항 v10·v11).
    from runtime.review.output_quality_gate import apply_gate

    apply_gate(brief, contract_text=_s(contract_text), clauses=clauses, ours=our_labels, theirs=their_labels)
    return brief


_RX_MUST_CONFIRM = re.compile(r"공란|미선택|미확정|미지정|미기재|선택형")


def _is_must_confirm(it: "BriefItem") -> bool:
    """체결 전 필수 확정 사항 — 상대방과 값을 정해야 끝나는 것(Incoterms·선적 기한·공란·선택형 조항)."""
    if it.action_type == "현행 유지":
        return False
    if it.risk == "LOW" and not (_RX_MUST_CONFIRM.search(it.title) or it.undecided
                                 or any(str(s).startswith("commercial:") for s in (it.sources or []))
                                 or any("서명란" in c or "공란" in c or "당사자" in c for c in it.clauses)):
        # 낮음 등급의 감수 여부·확인은 '필수 확정' 이 아니다 — 3절 '기타 정리 사항' 에만 둔다(2026-12-09: 실익 '작음'·
        # 양보안 '현행 유지' 인 하자보증 항목이 필수 확정 사항에 실려 반드시 정해야 하는 것처럼 읽혔다)
        return False
    if it.action_type in ("체결 전 확인", "사업부 결정"):
        return True
    if it.risk in ("HIGH", "MEDIUM") and it.undecided \
            and not any(re.search(r"별\s*지|서명란", c) for c in it.clauses) and not re.search(r"서식", it.title):
        # 별지 서식의 이름·서명 칸은 상대방과 정할 거래 조건이 아니다
        # 수정 문구에 상대방과 정할 빈칸([ ]개월·소비자가 [ ]·연 [ ]%)이 남으면 체결 전에 값을 정해야 한다 — 빈칸이 셋인데
        # "체결 전 필수 확정 사항 0건" 으로 나갔다(2026-12-23 숏폼 계약)
        return True
    return it.risk == "HIGH" and bool(_RX_MUST_CONFIRM.search(it.title))


def _merge_same_requests(reqs: list["RequestAnswer"]) -> list["RequestAnswer"]:
    """같은 답을 받은 요청은 한 줄로 — 같은 주제에 '반영'·'부분 반영'이 따로 나오지 않게."""
    out: list[RequestAnswer] = []
    for r in reqs:
        same = next((x for x in out if _flat(x.answer) == _flat(r.answer) and x.items == r.items), None)
        if same is not None:
            if r.request not in same.request:
                same.request = f"{same.request} / {r.request}"
            continue
        out.append(r)
    for n, r in enumerate(out, 1):
        r.index = str(n)
    return out


VERDICT_UNVERIFIED = "법무 추가 검토 후 확정 — 서명 전 법무팀 확인 필요"


def verification_summary(vg: dict[str, Any] | None) -> dict[str, Any]:
    """전달본에 싣는 필수 검증 요약 — 코드명·내부 표지 없이."""
    if not isinstance(vg, dict) or not vg.get("status"):
        return {}
    from runtime.review.verification_gate import RX_INTERNAL, STATUS_FAIL

    def clean(s: Any) -> str:
        return re.sub(r"\s{2,}", " ", RX_INTERNAL.sub("", _s(s))).strip()

    changed = set(vg.get("changed_paths") or [])
    sits = [{"situation": _s(r.get("situation")), "expected": clean(r.get("expected")), "actual": clean(r.get("actual")),
             "result": _s(r.get("result")),
             # 수정안이 손대지 않은 조항에서 나온 불일치 — 원문에 원래 있던 위험(수정안 검증 실패와 구분해 보인다)
             "original_only": not (set(r.get("paths") or []) & changed)}
            for r in vg.get("situations") or [] if isinstance(r, dict) and r.get("result") != "해당 없음"]
    return {
        "status": _s(vg.get("status")),
        "failed": vg.get("status") == STATUS_FAIL,
        "version": _s(vg.get("version")),
        "unresolved": [{"category": clean(u.get("category")), "paths": clean(u.get("paths")), "detail": clean(u.get("detail"))}
                       for u in vg.get("unresolved") or [] if isinstance(u, dict)],
        "removed": [{"path": clean(r.get("path")), "reason": clean(r.get("reason"))} for r in vg.get("removed_edits") or [] if isinstance(r, dict)],
        "needs_confirmation": [clean(x) for x in ((vg.get("basis") or {}).get("needs_confirmation") or [])],
        "situations": sits,
    }


_DELIVERY = ("반영", "부분 반영", "미반영", "확인 필요")


def _not_business_decision(text: str) -> bool:
    from runtime.review.requested_clause_review import split_decisions

    body = re.sub(r"^\s*사업부\s*(?:판단|결정)\s*(?:필요)?\s*[:：]\s*", "", _s(text))
    keep, _move = split_decisions([body])
    return not keep


def _delivery_label(v: str, row: dict[str, Any]) -> str:
    """요청 상태를 네 가지로(반영 / 부분 반영 / 미반영 / 확인 필요) — 예전 표기(반영됨·사업 판단 필요 등)도 바꿔 읽는다."""
    t = re.sub(r"\s+", "", v or "")
    if t in ("반영", "반영됨"):
        return "반영"
    if "부분" in t:
        return "부분반영".replace("부분반영", "부분 반영")
    if t == "미반영" or "누락" in t:
        return "미반영"
    if t:
        return "확인 필요"
    st = _s(row.get("review_status"))
    if re.search(r"사실관계|확인|NEEDS", st):
        return "확인 필요"
    return "확인 필요" if not row.get("matched_finding_ids") else "부분 반영"


_RX_AMOUNT = re.compile(r"(?:EUR|USD|KRW|€|\$|₩)\s*([\d][\d.,]*)|([\d][\d.,]*)\s*(?:원|유로|달러)")
_RX_UNCAPPED = re.compile(r"무제한|상한(?:이)?\s*없|한도(?:가)?\s*없|한도와\s*무관|unlimited|uncapped|전액")
_RX_LIKELY = re.compile(r"경미한\s*위반에도|건마다|매\s*(?:건|회)|언제든|임의로|재량으로|모든\s*(?:손해|청구)|귀책\s*없는|즉시")
_RX_STOP = re.compile(r"(?:생산|판매|유통|A/S|사업)\S{0,6}\s*(?:중단|불가)|즉시\s*중단|사업\s*연속성|연장\s*(?:을\s*)?거절|재고\s*폐기|핵심\s*권리")
_RX_UNRECOVER = re.compile(r"회수(?:가|하기)?\s*(?:불가|어렵)|투자비\s*회수|구상권|돌려받기\s*어렵|재고\s*폐기|손실")


def _amount_value(text: str) -> float:
    best = 0.0
    for m in _RX_AMOUNT.finditer(text or ""):
        raw = (m.group(1) or m.group(2) or "").rstrip(".,")
        digits = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", raw).replace(",", ".")
        try:
            best = max(best, float(digits))
        except ValueError:
            continue
    return best


def _residual_score(it: "BriefItem") -> tuple[int, list[str]]:
    """잔존 위험 점수와 근거 — 금액·발생 가능성·사업 중단·회수 가능성(2026-11-03 지시 4항)."""
    text = " ".join([it.title, it.current, it.problem, it.loss])
    score, basis = {"HIGH": 50, "MEDIUM": 25, "LOW": 5}.get(it.risk, 15), []
    if _RX_UNCAPPED.search(text):
        score += 25
        basis.append("상한 없는 금전 부담")
    amt = _amount_value(text)
    if amt >= 1_000_000:
        score += 15
        basis.append(f"금액 규모 큼({amt:,.0f})")
    elif amt >= 10_000:
        score += 5
        basis.append(f"금액 {amt:,.0f}")
    if _RX_STOP.search(text):
        score += 15
        basis.append("사업 중단 위험")
    if _RX_LIKELY.search(text):
        score += 10
        basis.append("발생 가능성 높음")
    if _RX_UNRECOVER.search(text):
        score += 8
        basis.append("회수 어려움")
    if it.status:
        score += 5
        basis.append("수정안 확정 전")
    return score, basis


def scenario_lines(res: dict[str, Any] | None) -> list[dict[str, Any]]:
    """수정안을 모두 넣은 계약의 상황별 결과 — 전달본에 짧게 싣는 줄."""
    if not isinstance(res, dict) or res.get("error"):
        return []
    out: list[dict[str, Any]] = []
    for row in res.get("liability") or []:
        after = row.get("after") or {}
        before = row.get("before") or {}
        if not after and not before:
            continue
        def summ(d: dict[str, str]) -> str:
            yes = sorted(p for p, v in d.items() if v == "책임 있음")
            no = sorted(p for p, v in d.items() if v == "책임 없음")
            if yes:
                return "우리 책임 있음(" + ", ".join(yes) + ")" + (f" — 단 {', '.join(no)} 는 책임 없음으로 정함" if no else "")
            if no:
                return "우리 책임 없음(" + ", ".join(no) + ")"
            return "정한 조항 없음"
        out.append({"kind": "책임", "situation": row.get("label"), "before": summ(before), "after": summ(after)})
    ren = res.get("renewal") or {}
    if ren.get("path") and (ren.get("intent") or {}).get("unless_breach"):
        out.append({"kind": "연장", "situation": "우리 위반이 없을 때 계약 연장", "before": ren.get("before_outcome", ""),
                    "after": ren.get("after_outcome", "")})
    wd = res.get("wind_down") or {}
    for a in wd.get("activities") or []:
        if wd.get("under_agreement"):
            # 남은 확정 주문을 '이 계약에 따라' 계속 이행 — 기간·사용권·보증은 계약 조항 그대로(라이선스형 종료 후 판매와 다름)
            out.append({"kind": "종료 후", "situation": f"종료 후 {a.get('activity')}", "before": "원문 조항 있음",
                        "after": "이 계약 조건대로 이행(" + ", ".join(wd.get("paths") or []) + ")"})
            continue
        parts = [("기간 있음" if a.get("period") else "기간 없음"), ("사용권 있음" if a.get("license") else "사용권 없음")]
        out.append({"kind": "종료 후", "situation": f"종료 후 {a.get('activity')}", "before": "허용 조항 없음",
                    "after": "허용 — " + ", ".join(parts)})
    open_codes = [p for p in res.get("problems") or [] if p.get("severity") in ("block", "fix")]
    for p in open_codes[:6]:
        out.append({"kind": "남은 문제", "situation": p.get("code", ""), "before": "", "after": _s(p.get("message"))[:220]})
    return out


_RX_QUOTE_SPAN = re.compile(r"[“\"「『‘'][^“”\"「」『』‘’']*[”\"」』’']")


def _gloss_apply(concl: list[str], *groups: list[BriefItem]) -> None:
    """법률용어는 전달본에 처음 나오는 곳에 한 번만 쉬운 말을 붙인다."""
    done: set[str] = set()

    def fix(s: str) -> str:
        for term, plain in _GLOSSARY:
            if term in done or term not in s:
                continue
            # 따옴표 안(계약서 원문 인용)에는 설명을 끼워 넣지 않는다 — 인용이 원문과 달라져 품질 게이트가 "원문에 없는 인용" 으로
            # 전달본을 막았다(2026-12-07, '전대로' 인용에 "(빌린 공간을 …)" 가 들어감). 더 긴 낱말의 일부("완전대체")도 건너뛴다.
            quoted = [(m.start(), m.end()) for m in _RX_QUOTE_SPAN.finditer(s)]
            i = next((m.start() for m in re.finditer(re.escape(term), s)
                      if not any(a <= m.start() < b for a, b in quoted)
                      and not (m.start() > 0 and re.match(r"[가-힣]", s[m.start() - 1]))
                      # 더 긴 용어의 일부("전대인" 의 "전대")에는 짧은 용어 풀이를 붙이지 않는다(2026-12-18: "전대인(빌려주는 것)")
                      and not any(t2 != term and t2.startswith(term) and s.startswith(t2, m.start()) for t2, _ in _GLOSSARY)
                      # 더 긴 낱말의 앞부분("전대료")에는 풀이를 끼워 넣지 않는다(2026-12-18: "전대(…)료")
                      and (not re.match(r"[권인자]?[가-힣]", s[m.end():m.end() + 2])
                           or re.match(r"[권인자]?[은는이가을를의에로와과도만하한할해되된\s]", s[m.end():m.end() + 2]))), -1)
            if i < 0:
                continue
            j = i + len(term)
            # 낱말 끝(조사 앞)까지 — "근저당권은" 의 "근저당권" 뒤에 붙인다.
            m = re.match(r"[권인자]?", s[j:]) if not any(t2 != term and t2.startswith(term) for t2, _ in _GLOSSARY) else None
            j += len(m.group(0)) if m else 0
            if s[j:j + 1] in ("(", "（"):
                continue   # 이미 괄호가 붙은 낱말(근저당권(채권최고액 3억 원))에 설명 괄호를 또 붙이지 않는다
            s = s[:j] + f"({plain})" + s[j:]
            done.add(term)
        return s

    for k, c in enumerate(concl):
        concl[k] = fix(c)
    for group in groups:
        for it in group:
            it.current = fix(it.current)
            it.problem = fix(it.problem)


# ── 렌더링용 줄 ──────────────────────────────────────────────────────────────

# ── 항목 단위 보류(2026-12-07) ─────────────────────────────────────────────
#
# 수정 문구 하나가 변경추적본에 안 들어갔거나·필수 검증을 못 넘었거나·품질 게이트에 걸렸다고 검토의견서 전체를 내보내지 않으면,
# 나머지 쟁점(대부분 멀쩡한)까지 사업팀이 받지 못한다. 문제가 된 쟁점의 수정 문구만 거두고("법무 확인 뒤 따로 드림") 나머지는
# 그대로 내보낸다 — 확인 안 된 문구는 사업팀에 나가지 않으므로 "실패한 채로 나가지 않는다" 는 원칙도 지킨다.

#: 보류한 쟁점에 싣는 안내 — 도구 상태 문구(delivery_docs.RX_TOOL_STATUS)와 겹치지 않는 사업팀용 문장.
HOLD_NOTE = "수정 문구: 법무가 문구를 마저 확인한 뒤 따로 드립니다. 그 전까지는 위 조치 방향으로 협의하십시오."


def hold_item(brief: BusinessBrief, item: BriefItem, reason: str) -> None:
    """한 쟁점만 보류한다 — 그 쟁점의 수정 문구를 본문·별첨에서 거두고, 사유는 법무용 held_items 에 남긴다."""
    reason = _s(reason).strip().rstrip(".")
    item.status = STATUS_PENDING
    if reason and reason not in item.status_reason:
        item.status_reason = "; ".join(x for x in (item.status_reason if item.status_reason != reason else "", reason) if x)
    item.impact = item.impact or "확인 전까지 현재 문구가 유지됩니다."
    mine = {id(e) for e in item.edits} | {id(e) for e in brief.appendix if getattr(e, "_item", None) is item}
    # 거둔 수정 문구가 있을 때만 "문구를 따로 드립니다" 라고 쓴다 — 처음부터 문구가 없던 확인 쟁점에 그 말을 붙이면 지키지 않을
    # 약속이 된다(2026-12-18 실측: 체결 전 확인 쟁점에 "법무가 문구를 마저 확인한 뒤 따로 드립니다")
    if mine or (item.kind == KIND_REVISION and item.action_type in ("필수수정", "권장수정")):
        setattr(item, "_wording_held", True)
    brief.appendix = [e for e in brief.appendix if id(e) not in mine]
    item.edits = []
    item.undecided = []
    item.appendix = ""
    if getattr(item, "_wording_held", False) and re.search(r"별첨\s*(?:의\s*)?(?:수정\s*)?문구", item.action):
        # 거둔 별첨 문구를 가리키는 조치 문장은 그대로 두면 없는 문구를 찾게 된다 — 요구 내용(권고안)으로 바꾼다
        item.action = _end(_s(item.recommendation)) or "이 조항의 수정을 요청합니다."
    line = f"{item.no} {item.title}: {reason}".strip()
    if line not in brief.held_items:
        brief.held_items.append(line)


def _items_by_quote(brief: BusinessBrief, detail: str) -> list[BriefItem]:
    """위치 없이 문구만 인용한 검증 결과("없는 항 참조 '…': 운영비 : 사업 기간 …")를 그 문구를 넣은 쟁점에 묶는다 —
    위치를 못 찾았다고 모든 쟁점의 문구를 거두면 멀쩡한 수정까지 사업팀에 못 나간다(2026-12-10 실측)."""
    m = re.search(r"['’]\s*:\s*(.{12,})$", detail or "") or re.search(r":\s*(.{12,})$", detail or "")
    if not m:
        return []
    snip = re.sub(r"\s+", "", m.group(1))[:24]
    if len(snip) < 10:
        return []
    out: list[BriefItem] = []
    for it in brief.cards:
        eds = list(it.edits) + [e for e in brief.appendix if getattr(e, "_item", None) is it]
        if any(snip in re.sub(r"\s+", "", _s(e.new_text)) for e in eds):
            out.append(it)
    return out


def items_at(brief: BusinessBrief, where: str) -> list[BriefItem]:
    """게이트·검증이 가리킨 위치(쟁점 번호·'쟁점 N 수정 문구'·조항 경로)에 해당하는 쟁점들."""
    where = _s(where)
    m = re.match(r"\s*(쟁점\s*\d+)", where)
    if m:
        key = re.sub(r"\s+", " ", m.group(1))
        return [it for it in brief.cards if it.no == key]
    arts = {re.sub(r"\s+", "", a) for a in re.findall(r"제\s*\d+\s*조(?:\s*의\s*\d+)?", where)}
    if not arts:
        return [it for it in brief.cards if any(c and c in where for c in it.clauses)]
    return [it for it in brief.cards
            if arts & {re.sub(r"\s+", "", a) for c in it.clauses for a in re.findall(r"제\s*\d+\s*조(?:\s*의\s*\d+)?", _s(c))}]


def _hold_line(rows: list[tuple[str, str]], it: BriefItem) -> None:
    if it.status == STATUS_PENDING and getattr(it, "_wording_held", False):
        rows.append(("m", HOLD_NOTE))


def brief_sections(b: BusinessBrief) -> list[tuple[str, list[tuple[str, str]]]]:
    """(절 제목, [(스타일, 문장)]) — 화면·DOCX·PDF 가 같은 줄을 쓴다.

    2026-11-27 지시: 사업팀 전달본은 2~3쪽으로
      1) 결론 한 문단(진행 가능 여부·체결 전 필수 사항 개수) + 요청 답
      2) 체결 전 필수 확정 사항(Incoterms·선적 기한·공란·선택형 조항)
      3) 쟁점별 요약 — 현재 조건·위험·조치 각 1~2문장 + 국문 변경 표시 한 블록
      4) 계약 전 확인사항 체크리스트
      5) 파일 안내 한 줄
    도구 상태(미해결·예외·파일 미반영·자동 적용 보류)는 싣지 않는다 — 법무 내부 분석본에만 남긴다.
    스타일: h(쟁점 제목)·p(본문)·k(강조)·m(보조)·d(변경 표시 — JSON [[op, text]]).
    """
    import json

    out: list[tuple[str, list[tuple[str, str]]]] = []
    s1: list[tuple[str, str]] = [("k", f"판단: {b.verdict}")]
    s1 += [("p", c) for c in b.conclusion]
    for r in b.requests:
        # 요청 답은 쟁점 번호로 잇는다 — 내용은 아래 쟁점이 한 번만 설명한다(2~3쪽 목표)
        ans = f"→ {', '.join(r.items)}" if r.items else _two(r.answer)
        if r.items and _s(getattr(r, "status", "")) == "확인 필요" and _s(r.answer):
            ans += f" ({_two(r.answer, 1)})"
        s1.append(("m", f"요청 {r.index}. {_clip(r.request, 80)} {ans}"))
    out.append(("1. 검토 결론", s1))

    must = [it for it in b.cards if _is_must_confirm(it)]
    must_ids = {id(it) for it in must}
    # 상대방과 확정할 것 먼저, 사업부가 위험 감수 여부만 정하면 되는 것은 뒤에 따로 — '수용 가능한 위험' 이 '필수 확정'
    # 한가운데 섞여 반드시 고쳐야 하는 것처럼 읽히던 문제(2026-12-09)
    must = [it for it in must if it.action_type != "사업부 결정"] + [it for it in must if it.action_type == "사업부 결정"]
    s2: list[tuple[str, str]] = []
    _dec_head = False
    for it in must:
        if it.action_type == "사업부 결정" and not _dec_head:
            s2.append(("m", "사업부가 정할 사항 — 고치지 않아도 체결할 수 있으나, 남는 위험을 감수할지 정해 주십시오."))
            _dec_head = True
        where = ", ".join(c for c in it.clauses if c)
        # 쟁점 번호를 함께 적는다 — 번호는 모든 쟁점에 매기므로, 여기서 빼면 3절이 "쟁점 2 → 쟁점 4" 로 건너뛰어
        # 빠진 쟁점이 있는 것처럼 읽히고 1절의 "→ 쟁점 3" 참조가 가리킬 곳이 없다(2026-12-07).
        s2.append(("h", f"□ {it.no} {it.title}".replace("□  ", "□ ") + (f" ({where})" if where else "") + (f" [{it.risk}]" if it.risk else "")))
        if it.action_type != "사업부 결정" and it.problem:
            s2.append(("p", f"위험: {_two(_on_topic(it.problem, it.title), 1)}"))
        s2.append(("k", f"정할 것: {_two(it.action, 1)}"))
        _value_line(s2, it)
        _change_block(s2, it)
        _hold_line(s2, it)
    for d in b.decisions:
        if d.level == "결정됨" or getattr(d, "_owner", None) is not None or d in b.cards:
            continue
        s2.append(("p", f"□ {_two(d.action)}"))
    if not s2:
        s2.append(("p", "체결 전에 따로 확정할 공란·선택 조건이 없습니다."))
    out.append(("2. 체결 전 필수 확정 사항", s2))

    s3: list[tuple[str, str]] = []
    # 쟁점이 많으면(12개 초과) LOW 는 카드로 펼치지 않고 끝에 한 줄씩 모은다 — 사업팀이 꼭 필요한 것부터 읽도록(2026-12-09)
    _shown = [it for it in b.cards if id(it) not in must_ids and it.action_type not in ("사업부 결정", "현행 유지")]
    _fold = len(b.cards) > 12
    folded: list["BriefItem"] = []
    for it in b.cards:
        if id(it) in must_ids or it.action_type in ("사업부 결정", "현행 유지"):
            continue
        if _fold and it.risk == "LOW" and len(_shown) > 1:
            folded.append(it)
            continue
        tags = " · ".join(x for x in (it.risk, it.action_type) if x)
        where = ", ".join(c for c in it.clauses if c)
        s3.append(("h", f"{it.no} [{tags}] {it.title}" + (f" ({where})" if where else "")))
        n = 2 if it.risk == "HIGH" else 1
        if it.risk != "LOW":
            cur = f"현재: {_two(it.current, n)}" if it.current else ""
            rsk = f"위험: {_two(_on_topic(it.problem, it.title), n)}" if it.problem else ""
            if cur or rsk:
                s3.append(("p", " ".join(x for x in (cur, rsk) if x)))
        s3.append(("k", f"조치: {_two(it.action, n)}"))
        _value_line(s3, it)
        if it.fallback and it.risk != "LOW":
            # 협상 양보안 — 상대방이 1안을 거절할 때 받아들일 최소선(2026-12-07, 협상 가능한 의견)
            s3.append(("m", f"양보안(상대가 거절하면): {_two(it.fallback, 1)}"))
        _change_block(s3, it)
        _hold_line(s3, it)
    if folded:
        # "변경추적본에 함께 반영" 은 실제로 반영된 것에만(2026-12-18 실측: 반영되지 않은 낮음 수정까지 반영했다고 적음)
        s3.append(("h", "기타 정리 사항(낮음) — 협상 대상 아님"))
        for it in folded:
            where = ", ".join(c for c in it.clauses if c)
            done = any(e.new_text and (not e.applied or e.applied == "applied") for e in it.edits)
            s3.append(("p", f"· {it.no} {it.title}" + (f" ({where})" if where else "")
                       + (" — 변경추적본에 반영" if done else " — 상대방과 문구 정리 필요")))
    # '현행 유지' 쟁점도 번호를 받는다 — 여기서 빼면 "쟁점 11 → 쟁점 13" 처럼 번호가 건너뛰어 빠진 쟁점이 있는 것처럼 읽힌다
    # (2026-12-21 실측: 쟁점 12 누락)
    keep = [it for it in b.cards if it.action_type == "현행 유지" and id(it) not in must_ids]
    if keep:
        s3.append(("h", "검토했으나 고치지 않는 조항"))
        for it in keep:
            where = ", ".join(c for c in it.clauses if c)
            s3.append(("p", f"· {it.no} {it.title}" + (f" ({where})" if where else "") + " — 현행 유지"))
    if not s3:
        s3.append(("p", "그 밖에 고칠 조항은 없습니다."))
    out.append(("3. 쟁점별 요약 (위험도순)", s3))

    s4: list[tuple[str, str]] = []
    seen: set[str] = set()
    shown = {_check_key(it.action) for it in must}
    kept: list[set[str]] = []
    for c in [c for it in b.cards for c in it.checks] + list(b.general_checks):
        k = _check_key(c.what)
        if k in seen or k in shown or _near_dup(c.what, kept) or _empty_check(c.what):
            continue
        seen.add(k)
        kept.append(_bigrams(c.what))
        s4.append(("p", f"□ {c.what} — {c.who} / {c.when}"))
    if not s4:
        s4.append(("p", "위 필수 확정 사항 외에 계약 전에 따로 확인할 사항이 없습니다."))
    out.append(("4. 계약 전 확인사항", s4))

    # 국·영 병기 계약일 때만 "국·영" 이라고 쓴다(2026-12-21 실측: 국문 단일 계약에 '국·영 수정 문구 반영' 으로 나감)
    _bi = any(getattr(e, "new_text", "") and re.search(r"[A-Za-z]{4,}\s+[A-Za-z]{3,}\s+[A-Za-z]{3,}", _s(e.new_text))
              for it in b.cards for e in it.edits)
    s5 = [("m", "함께 받는 파일: 계약서 변경추적본·클린본" + ("(국·영 수정 문구 반영)" if _bi else "")
           + ". 상세 근거는 법무 내부 분석본에 있습니다.")]
    held = [it.no for it in b.cards if it.status == STATUS_PENDING and getattr(it, "_wording_held", False)]
    if held:
        s5.append(("m", f"{', '.join(held)}의 수정 문구는 법무가 확인한 뒤 확정합니다 — 변경추적본에 같은 부분이 있어도 그때까지는 초안입니다."))
    out.append(("5. 파일 안내", s5))
    if b.qa_record:
        s6: list[tuple[str, str]] = [("m", "검토 전에 아우리봇이 물은 질문과 사업부가 답한 내용입니다. 답변은 받은 그대로 옮깁니다.")]
        for n, qa in enumerate(b.qa_record, 1):
            s6.append(("h", f"질문 {n}. {_s(qa.get('question'))}"))
            s6.append(("p", f"답변: {_s(qa.get('answer')) or '(답변 없음)'}"))
        out.append(("6. 사전 질문과 사업부 답변", s6))
    return out


def qa_record(questions: list[Any] | None, answers: dict[str, Any] | None) -> list[dict[str, Any]]:
    """세션의 사전 질문(questions)과 답변(answers)을 질문 순서대로 잇는다. 선택형 답은 보기 글자로 바꾼다.

    질문 목록에 없는 답변(자유 입력 등)도 버리지 않고 뒤에 붙인다 — 법무가 사업부 답을 빠짐없이 봐야 한다.
    """
    answers = answers if isinstance(answers, dict) else {}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _ans(q: dict[str, Any] | None, v: Any) -> str:
        labels = {str(o.get("value")): str(o.get("label") or "") for o in ((q or {}).get("options") or [])
                  if isinstance(o, dict)}
        vals = v if isinstance(v, list) else [v]
        return ", ".join(labels.get(str(x), _s(x)) for x in vals if _s(x))

    for q in questions or []:
        if not isinstance(q, dict):
            continue
        qid = _s(q.get("question_id"))
        title = _s(q.get("title") or q.get("question"))
        if not qid or not title:
            continue
        seen.add(qid)
        out.append({"question_id": qid, "question": title, "answer": _ans(q, answers.get(qid))})
    for qid, v in answers.items():
        if _s(qid) not in seen and _s(v):
            out.append({"question_id": _s(qid), "question": _s(qid), "answer": _ans(None, v)})
    return out


def _bigrams(text: str) -> set[str]:
    t = re.sub(r"[^가-힣A-Za-z0-9]", "", _s(text))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _near_dup(text: str, kept: list[set[str]]) -> bool:
    """확인 사항이 이미 실린 것과 사실상 같은 내용인지 — 다른 검토 단계가 같은 확인을 말만 바꿔 낸 경우
    ("출연자A와 리뷰미디어의 출연 계약과 초상 이용 범위 확인" / "출연자A는 … 출연 계약과 초상·영상 이용 범위는?")
    한 번만 싣는다(2026-12-07). 짧은 문장끼리는 우연히 겹치기 쉬워 비교하지 않는다."""
    a = _bigrams(text)
    if len(a) < 10:
        return False
    for b in kept:
        if len(b) >= 10 and len(a & b) / min(len(a), len(b)) >= 0.4:
            return True
    return False


def _on_topic(text: str, title: str) -> str:
    """쟁점 제목과 낱말이 가장 많이 겹치는 문장부터 — 첫 문장만 보이는 칸에 다른 조(관할 등) 얘기가 실리던 문제(2026-12-09).

    여러 조를 묶은 쟁점은 위험 설명 첫 문장이 제목과 다른 조를 말할 수 있다. 겹침이 같으면 원래 순서를 지킨다."""
    sents = _sentences(_clean(text, keep_law=True))
    if len(sents) < 2 or not title:
        return text
    toks = {t for t in re.findall(r"[가-힣A-Za-z]{2,}", title)}
    score = [sum(1 for t in toks if t in x or (len(t) > 2 and t[:-1] in x)) for x in sents]
    best = max(range(len(sents)), key=lambda i: (score[i], -i))
    if score[best] == score[0]:
        return text
    # _sentences 는 "…다." 의 마침표를 떼고 나눈다 — 다시 이을 때 붙이지 않으면 다음 _two 가 전체를 한 문장으로 읽어
    # 마침표 없이 이어진 긴 문장이 나갔다(2026-12-18 실측: "통제하지 못한다 가구·침구 …")
    return " ".join(_end(x) for x in sents[best:] + sents[:best])


def _two(text: str, n: int = 2) -> str:
    """1~2문장으로 — 문장 중간에서 자르지 않는다."""
    sents = _sentences(_clean(text, keep_law=True))
    out = []
    for x in sents[:n]:
        # 긴 문장은 "—" 앞의 핵심 절까지만(뒤는 부연) — 전달본 2~3쪽 목표
        if len(x) > 90 and " — " in x:
            x = x.split(" — ", 1)[0]
        out.append(_end(x))
    return " ".join(out)


def _own_changes(segs: list[list[str]], cur: str, new: str) -> list[list[str]]:
    """단락 변경 조각에서 이 수정(cur→new)에 속한 변경만 남긴다. 남의 삭제는 원문('=')으로, 남의 추가는 뺀다.
    이 수정에 속한 변경을 하나도 못 찾으면 원래 조각을 그대로 돌려준다."""
    from runtime.review.text_diff import diff_segments

    sq = lambda t: re.sub(r"\s+", "", _s(t))  # noqa: E731
    own = [(op, sq(tx)) for op, tx in diff_segments(_s(cur).strip(), _s(new).strip()) if op != "=" and sq(tx)]
    dels = "\n".join(t for op, t in own if op == "-")
    adds = "\n".join(t for op, t in own if op == "+")
    out: list[list[str]] = []
    mine = 0
    for op, tx in segs:
        t = sq(tx)
        if op == "-" and t and t not in dels:
            out.append(["=", tx])
        elif op == "+" and t and t not in adds:
            continue
        else:
            mine += op != "="
            out.append([op, tx])
    if not mine:
        return segs
    merged: list[list[str]] = []
    for op, tx in out:
        if merged and merged[-1][0] == op == "=":
            merged[-1][1] += tx
        else:
            merged.append([op, tx])
    return merged


def _compact_segments(segs: list[list[str]], keep: int = 30) -> list[list[str]]:
    """바뀌지 않은 부분("=")은 앞뒤 글자만 남기고 줄인다 — 삭제·추가 부분은 그대로(전달본 표시용, 파일에는 영향 없음)."""
    out: list[list[str]] = []
    n = len(segs)
    for i, (op, tx) in enumerate(segs):
        if op != "=" or len(tx) <= keep * 2 + 5:
            out.append([op, tx])
        elif i == 0:
            out.append([op, "…" + tx[-keep:]])
        elif i == n - 1:
            out.append([op, tx[:keep] + "…"])
        else:
            out.append([op, tx[:keep] + " … " + tx[-keep:]])
    return out


def _empty_check(what: str) -> bool:
    """확인할 것이 없는 줄 — '없음', 검토 방식 설명('유형별 점검은 … 기준으로 했다'). 체크리스트에 '□ 없음' 이 실리던 문제(2026-12-09)."""
    t = re.sub(r"\s+", " ", _s(what)).strip(" .·-")
    if re.fullmatch(r"(?:수정|변경|확인|조치|추가\s*검토)\s*(?:불필요|필요\s*없음|사항\s*없음)|특이\s*사항\s*없음", t):
        return True   # "□ 수정 불필요 — 사업부" 처럼 할 일이 없는 줄(2026-12-09)
    return (not t or t in ("없음", "해당 없음", "없다", "N/A", "-")
            or bool(re.search(r"(?:점검|검토)(?:은|는)\s.*기준으로\s*(?:했다|하였다|했습니다)$", t)))


def _clip(text: str, n: int) -> str:
    """n 자 안에서 낱말 경계로 자르고 '…' 을 붙인다 — "팝업 →" 처럼 중간에서 끊긴 요청 문장이 나가던 문제(2026-12-09)."""
    t = re.sub(r"\s+", " ", _s(text)).strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > n * 0.6 else cut).rstrip(" ,·(") + "…"


#: 상대방의 신용·자력에 대한 근거 없는 추측("을이 무자력일 가능성은 낮지 않음") — 외부로 전달될 수 있는 문서에 쓰지 않는다
#: (2026-12-21 실측). 위험이 생기는 경우로 바꿔 쓴다.
_RX_CREDIT_GUESS = re.compile(r"[,，]?\s*(?:“?[가-힣A-Za-z]{1,10}”?\s*(?:이|가)\s*)?(?:무자력|도산|부도|파산|지급\s*불능)(?:일|할|될)\s*"
                              r"가능성(?:은|이)?\s*(?:낮지\s*않|높|상당|있)[^,.;/]*")


def _no_credit_guess(text: str) -> str:
    t = _RX_CREDIT_GUESS.sub(", 상대방 자력이 나빠지는 경우에 대비", _s(text))
    return re.sub(r"^,\s*", "", re.sub(r",\s*,", ",", t)).strip()


def _value_line(rows: list[tuple[str, str]], it: "BriefItem") -> None:
    """실익·수용 가능성 한 줄 — 사업팀이 이 요구를 얼마나 밀어야 할지 정하는 근거(2026-12-09)."""
    parts = [f"실익: {_no_credit_guess(_two(it.benefit, 1))}" if it.benefit else "", f"수용 가능성: {_two(it.acceptance, 1)}" if it.acceptance else ""]
    line = " / ".join(x for x in parts if x)
    if line:
        rows.append(("m", line))


def _change_block(rows: list[tuple[str, str]], it: "BriefItem") -> None:
    """국문 수정안의 변경 표시 한 블록(영문 수정은 변경추적본에만). 국문이 없는 계약이면 첫 수정."""
    import json

    edits = [e for e in it.edits if e.new_text]
    if not edits:
        return
    e = next((x for x in edits if re.search(r"[가-힣]", x.new_text)), edits[0])
    # 항 신설은 추가 문장만 — 변경추적본에서 읽은 조각에는 앞 문단 전체가 '유지'로 붙어 와 한 블록이 길어진다
    segs = [["+", e.new_text]] if e.mode == "항 신설" else (e.segments or [["+", e.new_text]])
    rows.append(("d", json.dumps(_compact_segments(segs), ensure_ascii=False)))
    # 보여 주는 문구에 실제로 있는 조건만 — 같은 쟁점의 다른(숨은) 수정안 값이 섞이지 않게(2026-12-07)
    und = grounded_undecided(it.undecided or e.undecided, e.new_text)
    if und:
        rows.append(("m", f"미확정 조건(합의 전): {', '.join(und)}"))


def brief_text(b: BusinessBrief) -> str:
    import json

    lines = [b.title]
    for head, rows in brief_sections(b):
        lines.append("")
        lines.append(head)
        for st, r in rows:
            if st == "b":
                lines.append(f"수정 전: {r}")
            elif st == "a":
                lines.append(f"수정 후: {r}")
            elif st == "d":
                segs = json.loads(r or "[]")
                lines.append("변경 표시: " + "".join(t if o == "=" else (f"[-{t}-]" if o == "-" else f"[+{t}+]")
                                                     for o, t in segs))
            else:
                lines.append(r)
    return "\n".join(lines)


# ── DOCX·PDF ────────────────────────────────────────────────────────────────

_RED = "C00000"


def _docx_run(p, text: str, *, bold: bool = False, color: str | None = None, strike: bool = False,
              underline: bool = False, italic: bool = False, size: int | None = None) -> None:
    """자르지 않는 run — legal_review_docx._t 는 2000자에서 자른다(수정 문구는 자르지 않는다)."""
    import xml.etree.ElementTree as ET

    from runtime.review import legal_review_docx as L

    r = L._r(p, bold=bold, color=color, strike=strike, underline=underline, italic=italic)
    if size:
        rpr = r.find(L._w("rPr"))
        if rpr is None:
            rpr = ET.SubElement(r, L._w("rPr"))
        sz = ET.SubElement(rpr, L._w("sz"))
        sz.set(L._w("val"), str(size))
    t = ET.SubElement(r, L._w("t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text


def build_business_brief_docx(brief: BusinessBrief | None, *, sections: list[Any] | None = None, title: str | None = None) -> bytes:
    """sections·title 을 주면 그 줄로 그린다 — 법무가 고쳐 승인한 판(legal_queue)을 같은 서식으로 내보낼 때."""
    import json
    import xml.etree.ElementTree as ET

    from runtime.review import legal_review_docx as L

    doc = ET.Element(L._w("document"))
    body = ET.SubElement(doc, L._w("body"))
    L._heading1(body, title if title is not None else brief.title)
    legend_done = False
    for head, rows in (sections if sections is not None else brief_sections(brief)):
        L._blank(body)
        L._heading1(body, head)
        for style, text in rows:
            if style == "h":
                _docx_run(L._p(body), text, bold=True)
            elif style == "k":
                _docx_run(L._p(body), text, bold=True,
                          color=L.COLOR_HIGH if (STATUS_PENDING in text or text.startswith(("미확정", "변경추적본 자동"))) else None)
            elif style == "m":
                _docx_run(L._p(body), "  " + text, italic=True)
            elif style in ("b", "a"):
                _docx_run(L._p(body), "수정 전" if style == "b" else "수정 후", bold=True)
                for line in (text or "").splitlines() or [""]:
                    if line.strip():
                        _docx_run(L._p(body), "    " + line.strip())
            elif style == "d":
                if not legend_done:   # 범례는 문서에서 한 번만(2~3쪽 목표)
                    _docx_run(L._p(body), "변경 표시: 빨간 취소선 = 삭제, 빨간 밑줄 = 추가", italic=True)
                    legend_done = True
                p = L._p(body)
                _docx_run(p, "    ")
                for op, seg in json.loads(text or "[]"):
                    if op == "=":
                        _docx_run(p, seg)
                    elif op == "-":
                        _docx_run(p, seg, color=_RED, strike=True)
                    else:
                        _docx_run(p, seg, color=_RED, underline=True)
            else:
                _docx_run(L._p(body), ("  " if text.startswith("□") else "") + text)
    ET.SubElement(body, L._w("sectPr"))
    return L.pack_document(doc)


def build_business_brief_pdf(brief: BusinessBrief | None, *, sections: list[Any] | None = None, title: str | None = None) -> bytes:
    import json

    from fpdf import FPDF

    from runtime.review import legal_review_pdf as P

    red = (192, 0, 0)
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    P._ensure_font(pdf)
    pdf.add_page()
    P._heading(pdf, title if title is not None else brief.title, size=14)
    legend_done = False
    for head, rows in (sections if sections is not None else brief_sections(brief)):
        P._heading(pdf, head, size=12)
        for style, text in rows:
            if style == "h":
                pdf.ln(2)
                P._label(pdf, text)
            elif style == "k":
                pdf.set_font(P._FONT_FAMILY, "B", 10)
                hot = STATUS_PENDING in text or text.startswith(("미확정", "변경추적본 자동"))
                pdf.set_text_color(*(P.COLOR_HIGH if hot else P.COLOR_DARK))
                P._mc(pdf, 0, 6, text)
                pdf.set_text_color(0, 0, 0)
            elif style == "m":
                pdf.set_font(P._FONT_FAMILY, "", 9)
                pdf.set_text_color(*P.COLOR_MUTED)
                P._mc(pdf, 0, 5, text)
                pdf.set_text_color(0, 0, 0)
            elif style in ("b", "a"):
                pdf.set_font(P._FONT_FAMILY, "B", 9)
                pdf.set_text_color(*P.COLOR_LABEL)
                P._mc(pdf, 0, 5, "수정 전" if style == "b" else "수정 후")
                pdf.set_font(P._FONT_FAMILY, "", 9)
                pdf.set_text_color(0, 0, 0)
                P._mc(pdf, 0, 5, text)
            elif style == "d":
                if not legend_done:
                    # 범례는 문서에서 한 번만(2~3쪽 목표)
                    pdf.set_font(P._FONT_FAMILY, "", 8)
                    pdf.set_text_color(*P.COLOR_MUTED)
                    P._mc(pdf, 0, 4, "변경 표시: 빨간 취소선 = 삭제, 빨간 밑줄 = 추가")
                    legend_done = True
                for op, seg in json.loads(text or "[]"):
                    if op == "=":
                        pdf.set_font(P._FONT_FAMILY, "", 9)
                        pdf.set_text_color(0, 0, 0)
                    else:
                        pdf.set_font(P._FONT_FAMILY, "S" if op == "-" else "U", 9)
                        pdf.set_text_color(*red)
                    pdf.write(5, seg)
                pdf.set_font(P._FONT_FAMILY, "", 9)
                pdf.set_text_color(0, 0, 0)
                pdf.ln(7)
            else:
                P._body(pdf, text)
    return bytes(pdf.output())


__all__ = [
    "AppendixEdit", "BriefItem", "BusinessBrief", "CheckRow", "RequestAnswer", "STATUS_PENDING",
    "brief_sections", "brief_text", "build_business_brief", "build_business_brief_docx", "build_business_brief_pdf",
    "undecided_terms",
]
