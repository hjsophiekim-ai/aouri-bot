"""출력 직전 품질 게이트 — 사업팀 전달본이 나가기 직전에 한 번, 완성된 전달본 자체를 검사한다(2026-12-02).

앞 단계의 게이트들은 finding 하나하나를 고치거나 깎는다. 그런데 사례 B(2026-12-01 분석, 159 문서)에서 보듯
그 게이트들을 다 통과한 뒤에도 전달본에는 다음이 남았다.

  · 법률 질문에 법률명 한 단어만 남은 답("표시광고법.")
  · 표지 제목 "[○○ ○○]" 을 공란으로 본 "체결 전 필수 확정 사항"
  · 존재하지 않는 조항 번호("제5조의2" → "제5조")

아래 여섯 가지를 검사한다. **실질 결함(1·4·5, 2 가운데 수정 문구의 '현재 문구')만** 전달본을 보류하고(delivery_blocked)
법무에게 사유를 넘긴다. 설명 문장의 표기 문제(2 가운데 쟁점 설명 속 인용·3·6)는 고쳐서 내보내고 고친 내용을 법무 참고로
남긴다 — 오타 하나로 검토의견서 전체가 나가지 않던 장애(2026-12-07, 요구사항 v10·v11). 판정은 계약 유형·회사명·특정 문구와 무관한 구조 규칙으로만 한다.

  1. 질문 미답변      — 요청에 대한 답이 비었거나, 요청을 되풀이하거나, 문장이 아닌 낱말(법률명 등)뿐이거나, '미반영'
  2. 원문에 없는 인용 — 현재 문구·따옴표로 인용한 원문이 계약 본문에 없음
  3. 가짜 공란        — '공란' 이라고 한 자리가 실제로는 글자가 채워진 괄호(제목·명칭 등)
  4. 조항 참조 오류   — 전달본이 가리키는 조(條)가 계약에 없음(법령 조문 인용은 제외)
  5. 수정 방향 위반   — 수정 문구가 우리 권리를 줄이거나, 상대방 권리와 맞바꿔 우리 의무를 늘림(direction_gate 규칙)
  6. 도구 메시지 노출 — 내부 코드·예외·도구 상태 문구가 본문에 남음
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

CATEGORIES: tuple[str, ...] = (
    "질문 미답변",
    "원문에 없는 인용",
    "가짜 공란",
    "조항 참조 오류",
    "수정 방향 위반",
    "도구 메시지 노출",
)


@dataclass
class Violation:
    category: str
    where: str
    detail: str

    def line(self) -> str:
        return f"[출력 품질 게이트] {self.category} — {self.where}: {self.detail}"[:400]


@dataclass
class GateResult:
    violations: list[Violation] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)   # 실제로 돈 검사(입력이 없어 건너뛴 검사는 빠진다)
    repaired: list[Violation] = field(default_factory=list)   # 표기 문제라 자동으로 바로잡고 보류하지 않은 것(법무 참고용)
    held: list[Violation] = field(default_factory=list)       # 그 쟁점·요청만 보류하고 전달본은 내보낸 실질 결함(법무 확인용)

    @property
    def passed(self) -> bool:
        return not self.violations

    def counts(self) -> dict[str, int]:
        out = {c: 0 for c in CATEGORIES}
        for v in self.violations:
            out[v.category] = out.get(v.category, 0) + 1
        return out

    def to_dict(self) -> dict[str, Any]:
        return {"passed": self.passed, "checked": list(self.checked), "counts": self.counts(),
                "violations": [asdict(v) for v in self.violations],
                "repaired": [asdict(v) for v in self.repaired],
                "held": [asdict(v) for v in self.held]}


def _s(v: Any) -> str:
    return "" if v is None else str(v)


# ── 정규화 ──────────────────────────────────────────────────────────────────

_RX_NONWORD = re.compile(r"[^0-9A-Za-z가-힣]+")


def _key(text: str) -> str:
    """공백·문장부호·따옴표를 뺀 비교 키 — 추출 과정의 줄바꿈·전각 부호 차이를 무시한다."""
    return _RX_NONWORD.sub("", _s(text)).lower()


#: 추출 도구가 본문 사이에 끼워 넣는 쪽 표시("페이지 4 / 10", "[페이지 5]", "- 3 -") — 원문 대조 전에 뺀다.
_RX_PAGE_MARK = re.compile(r"\[\s*페이지\s*\d+\s*\]|페이지\s*\d+\s*/\s*\d+|^\s*-\s*\d+\s*-\s*$|\bPage\s+\d+\s+of\s+\d+\b",
                           re.I | re.M)


def source_key(contract_text: str) -> str:
    return _key(_RX_PAGE_MARK.sub(" ", _s(contract_text)))


def _tokens_in_source(quote: str, contract_text: str) -> bool:
    """줄여 쓴 인용(“SIAC 또는 KCAB”)인가 — 인용의 낱말(2자 이상)이 모두 원문에 있으면 지어낸 문장이 아니다."""
    src = _s(contract_text)
    toks = re.findall(r"[가-힣A-Za-z0-9]{2,}", _s(quote))
    stems = [re.sub(r"(?:을|를|은|는|이|가|의|과|와|로|으로|에|에서|하는|한|된|하여)$", "", t) for t in toks]
    return bool(toks) and all(s in src for s in stems if len(s) >= 2)


def _in_source(quote: str, source_key: str, *, min_piece: int = 6) -> bool:
    """인용이 원문에 있는가. 말줄임(…, ...)으로 줄인 인용은 조각마다 확인한다."""
    pieces = [p for p in re.split(r"…|\.{3,}|·{3,}", _s(quote)) if len(_key(p)) >= min_piece]
    if not pieces:
        return True   # 확인할 만큼 긴 조각이 없다 — 판정하지 않는다
    return all(_key(p) in source_key for p in pieces)


# ── 1. 질문 미답변 ──────────────────────────────────────────────────────────

#: 문장으로 끝나는 답(서술어) — "~다", "~음", "~함", "~됨", "~요", "~없음" 등.
_RX_PREDICATE = re.compile(r"(?:다|음|함|됨|임|요|없음|있음|필요|가능|불가|해당|아님|아닙니다|권고|바람)[.)\]」”\s]*$")
_STOP = set("은 는 이 가 을 를 의 에 와 과 도 로 으로 및 등 상 여부 문제 검토 확인 해주세요 해 주세요 바랍니다 요청 되는지 인지 지".split())


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[가-힣A-Za-z0-9]{2,}", _s(text)) if t not in _STOP}


def check_requests(requests: list[Any]) -> list[Violation]:
    out: list[Violation] = []
    for r in requests or []:
        idx, req, ans = _s(getattr(r, "index", "")), _s(getattr(r, "request", "")), _s(getattr(r, "answer", "")).strip()
        items = list(getattr(r, "items", []) or [])
        status = _s(getattr(r, "status", ""))
        where = f"요청 {idx}"
        if status == "미반영":
            out.append(Violation("질문 미답변", where, f"요청 상태가 '미반영' — {req[:60]}"))
            continue
        if items:
            continue   # 답이 쟁점 항목으로 이어져 있다(전달본은 '→ 쟁점 n' 으로 싣는다)
        body = re.sub(r"\s*\(선택\).*$", "", ans).strip()
        if not _key(body):
            out.append(Violation("질문 미답변", where, f"답이 비어 있음 — {req[:60]}"))
            continue
        a_tok, r_tok = _tokens(body), _tokens(req)
        if a_tok and a_tok <= r_tok:
            out.append(Violation("질문 미답변", where, f"답이 요청 문장을 되풀이함 — '{body[:60]}'"))
            continue
        if len(_key(body)) < 20 and not _RX_PREDICATE.search(body.rstrip(". ")):
            out.append(Violation("질문 미답변", where, f"답이 문장이 아님(낱말만 남음) — '{body[:60]}'"))
    return out


# ── 2. 원문에 없는 인용 ─────────────────────────────────────────────────────

_NEW_TEXT_MODES = {"항 신설", "선택 시 추가", "조 신설"}
_RX_QUOTED = re.compile(r"[“\"「『‘]([^“”\"「」『』‘’]{12,400})[”\"」』’]")


def _strip_glosses(q: str) -> str:
    """전달본이 법률용어 뒤에 붙인 쉬운 말 괄호("전대(빌린 공간을 …)")는 원문 대조에서 뺀다 — 인용 자체는 원문 그대로다.
    설명이 인용 안에 들어가도 표기 문제일 뿐 지어낸 인용이 아니다(요구사항 v10: 표기 문제로 전달본을 막지 않는다)."""
    from runtime.review.business_brief import _GLOSSARY

    for _term, plain in _GLOSSARY:
        q = q.replace(f"({plain})", "")
    return q


def check_quotes(brief: Any, contract_text: str) -> list[Violation]:
    src = source_key(contract_text)
    out: list[Violation] = []
    # 수정 문구의 '현재 문구'는 그대로 바꿔 넣을 문장이라 원문과 정확히 같아야 한다(공백·부호·쪽 표시만 무시).
    for e in getattr(brief, "appendix", []) or []:
        cur = _s(getattr(e, "current_text", "")).strip()
        if not cur or _s(getattr(e, "mode", "")) in _NEW_TEXT_MODES:
            continue
        if not _in_source(cur, src):
            out.append(Violation("원문에 없는 인용", _s(getattr(e, "location", "")) or _s(getattr(e, "no", "")),
                                 f"'현재 문구'가 계약 본문에 없음 — '{cur[:60]}'"))
    for it in getattr(brief, "cards", []) or []:
        for m in _RX_QUOTED.finditer(_s(getattr(it, "current", ""))):
            q = _strip_glosses(m.group(1))
            if not (re.search(r"[가-힣]", q) or len(q.split()) >= 3):
                continue
            # 설명 문장 안의 인용은 줄여 쓸 수 있다 — 원문에 없는 낱말이 섞였을 때만 지어낸 인용으로 본다.
            if not _in_source(q, src) and not _tokens_in_source(q, contract_text):
                out.append(Violation("원문에 없는 인용", _s(getattr(it, "no", "")) or _s(getattr(it, "title", "")),
                                     f"따옴표로 인용한 원문이 계약 본문에 없음 — '{q[:60]}'"))
    return out


# ── 3. 가짜 공란 ────────────────────────────────────────────────────────────

#: 서식의 자리표시 낱말 — 괄호 안이 이것들(과 단위·조사)로만 되어 있으면 진짜 공란이다. 계약 유형과 무관한 일반 서식 어휘.
PLACEHOLDER_WORDS: frozenset[str] = frozenset({
    "금액", "금", "원", "일자", "날짜", "연월일", "년", "월", "일", "기간", "기한", "개월", "시간", "수량", "단가", "비율", "퍼센트",
    "상호", "회사명", "법인명", "성명", "이름", "대표자", "대표이사", "주소", "소재지", "연락처", "전화", "이메일", "사업자등록번호",
    "등록번호", "주민등록번호", "계좌", "계좌번호", "은행", "예금주", "서명", "인", "날인", "직인", "명칭", "품명", "모델", "규격",
    "장소", "횟수", "회", "건", "명", "개", "부", "통", "가격", "대금", "수수료", "보증금", "위약금", "이율", "이자율",
    "amount", "date", "name", "address", "price", "fee", "days", "months", "years", "percent", "tbd", "tba", "x", "xx", "xxx",
})
_RX_FILLER = re.compile(r"^[\s_.\-·•●○◯□■*xX×#?0０]*$")
_RX_FILL_IN = re.compile(r"입력|기재|기입|작성\s*요|삽입|추후\s*(?:확정|결정|협의)|미정|\binsert|\bto\s+be\s+(?:inserted|confirmed|determined|agreed)|\bfill", re.I)
_RX_BLANK_CLAIM =re.compile(r"공란\s*[‘'“\"]([^’'”\"]{0,80})[’'”\"]")


def is_genuine_blank(text: str) -> bool:
    """괄호·밑줄 자리가 실제로 비어 있는가 — 비었거나, 채움 기호뿐이거나, 서식 자리표시 낱말뿐이면 공란이다."""
    t = _s(text).strip()
    t = re.sub(r"^[\[［(（【〔{]+|[\]］)）】〕}]+$", "", t).strip()
    if _RX_FILLER.match(t):
        return True
    if _RX_FILL_IN.search(t):
        return True   # "[대표자 성명 입력]", "[DATE (to be inserted)]" — 채워 넣으라는 지시
    if re.search(r"[A-Za-z]", t) and not re.search(r"[가-힣]", t):
        return True   # 영문 초안의 대괄호는 관행상 '확정 전 문구' 표시다("[Company, Inc]", "[consulting services]")
    words = [w for w in re.split(r"[\s/,·:：()（）]+", t) if w]
    stripped = [re.sub(r"(?:을|를|은|는|이|가|의|및)$", "", w).lower() for w in words]
    return all(_RX_FILLER.match(w) or w in PLACEHOLDER_WORDS or re.fullmatch(r"[0○◯x×]+", w)
               or _RX_PLACEHOLDER_SUFFIX.search(w) for w in stripped)


#: 서식 자리표시 낱말의 꼴("제품명"·"계약일자"·"지급금액"·"수수료율"·"담당자 연락처") — 일반 서식 어휘의 끝말.
_RX_PLACEHOLDER_SUFFIX = re.compile(r"(?:명|명칭|일자|일시|날짜|금액|액|율|률|번호|기간|기한|주소|소재지|연락처|처|수량|단가|횟수)$")
_RX_CHOICE = re.compile(r"/|／|또는|중\s*(?:택|선택)|선택|\bor\b", re.I)


def is_blank_or_choice(text: str) -> bool:
    """원문 대괄호가 '채울 자리'(공란) 또는 '고를 자리'(선택지)인가. 대괄호 안이 명칭·제목(예: 브랜드명)이면 아니다."""
    t = re.sub(r"^[\[［(（【〔{]+|[\]］)）】〕}]+$", "", _s(text).strip()).strip()
    return is_genuine_blank(text) or bool(_RX_CHOICE.search(t))


def check_blanks(brief: Any) -> list[Violation]:
    out: list[Violation] = []
    items = list(getattr(brief, "cards", []) or []) + [d for d in getattr(brief, "decisions", []) or []
                                                        if d not in (getattr(brief, "cards", []) or [])]
    seen: set[str] = set()
    for it in items:
        for fld in ("action", "current", "title", "problem"):
            for m in _RX_BLANK_CLAIM.finditer(_s(getattr(it, fld, ""))):
                blank = m.group(1)
                if blank in seen:
                    continue
                seen.add(blank)
                if not is_genuine_blank(blank):
                    out.append(Violation("가짜 공란", _s(getattr(it, "no", "")) or _s(getattr(it, "title", "")),
                                         f"글자가 채워진 자리를 공란으로 봄 — '{blank[:60]}'"))
    return out


# ── 4. 조항 참조 오류 ───────────────────────────────────────────────────────

_RX_ART_HEAD = re.compile(r"(?m)^[ \t　]*[.．·•【\[]*\s*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
_RX_ART_HEAD_ALT = re.compile(r"(?m)^[ \t　]*[.．·•【\[]*\s*제\s*(\d+)\s*의\s*(\d+)\s*조")
_RX_ART_REF = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?|제\s*(\d+)\s*의\s*(\d+)\s*조")
_RX_LAW_BEFORE = re.compile(r"(?:법|법률|령|규칙|규정|지침|고시|기준|협약|조약|부칙|동법|같은\s*법|시행령|시행규칙|(?<![A-Za-z])[A-Z]{2,6})\s*$")
_RX_EN_HEAD = re.compile(r"(?mi)^[ \t]*(?:article|section)\s+(\d+)\b")
_RX_EN_REF = re.compile(r"\b(?:Article|Section)\s+(\d+)\b")


def _art(n: str, m: str | None) -> str:
    return f"{int(n)}-{int(m)}" if m else str(int(n))


def contract_articles(contract_text: str, clauses: list[Any] | None = None) -> set[str]:
    """계약의 조(條) 번호 집합 — 본문 머리 줄을 직접 읽는다(조항 파서의 '조의N' 결함과 무관하게)."""
    arts: set[str] = set()
    t = _s(contract_text)
    for m in _RX_ART_HEAD.finditer(t):
        arts.add(_art(m.group(1), m.group(2)))
    for m in _RX_ART_HEAD_ALT.finditer(t):
        arts.add(_art(m.group(1), m.group(2)))
    for c in clauses or []:
        num = _s(c.get("article_number") if isinstance(c, dict) else getattr(c, "article_number", ""))
        mm = re.fullmatch(r"\s*(\d+)(?:\s*(?:의|-)\s*(\d+))?\s*", num)
        if mm:
            arts.add(_art(mm.group(1), mm.group(2)))
    return arts


# 조가 '없다'고 지적하는 문맥("제10조~제15조 누락", "제12조가 없어") — 없는 조를 가리킨 오류가 아니다(2026-12-04 실측)
_RX_ABSENT_AFTER = re.compile(r"^[^.。\n]{0,25}?(?:누락|없(?:음|다|어|고|는|습니다)|빠(?:져|진|짐)|결번|생략|비어)")
# 같은 문장 앞쪽에 법령 조문 인용이 있으면 이어지는 '제N조'도 그 법령의 조문이다("대리점법 제9조 … 제12조 보복조치")
_RX_ABSENT_LIST = re.compile(r"(?:누락|빠진|없는|결번)\s*(?:된\s*)?(?:조항|조문|조)?\s*[(（:：][^)）.。\n]{0,80}$")
_RX_LAW_CITE = re.compile(r"(?:법|법률|령|규칙|시행령|시행규칙|고시)\s*제\s*\d+\s*조")
_RX_CONTRACT_REF = re.compile(r"(?:본|이|당해|위|해당)\s*계약(?:서)?\s*$")
#: 글 안의 법령 이름("상가건물 임대차보호법", "하도급법", "약관법", "개인정보 보호법 시행령")
_RX_LAW_NAME = re.compile(r"(?<![가-힣])(?![가-힣]*(?:방|입|사|용|문|해|기|편|위|적|불|합|어|수|요|비)법(?:[은는이가을를의에과와도]|$|[^가-힣]))"
                          r"[가-힣A-Za-z]{2,}\s?(?:법률|법|시행령|시행규칙)(?:[은는이가을를의에과와도·,)\s]|$)")


def _refs(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    t = _s(text)
    for m in _RX_ART_REF.finditer(t):
        if _RX_LAW_BEFORE.search(t[max(0, m.start() - 20):m.start()]):
            continue   # 법령 조문 인용("개인정보 보호법 제26조")
        if _RX_ABSENT_AFTER.search(t[m.end():m.end() + 40]):
            continue   # 그 조가 계약에 없다는 지적
        sent_start = max(t.rfind(".", 0, m.start()), t.rfind("。", 0, m.start()), t.rfind("\n", 0, m.start())) + 1
        if _RX_ABSENT_LIST.search(t[sent_start:m.start()]):
            continue   # "누락 조항(제2조~제4조, 제11조)" 처럼 빠진 조를 늘어놓은 목록
        if (_RX_LAW_CITE.search(t[sent_start:m.start()])
                and not _RX_CONTRACT_REF.search(t[max(0, m.start() - 12):m.start()])):
            continue   # 같은 문장에서 이어지는 법령 조문
        n, k = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        out.append((_art(n, k), m.group(0)))
    return out


def check_references(brief: Any, contract_text: str, clauses: list[Any] | None = None) -> tuple[list[Violation], bool]:
    arts = contract_articles(contract_text, clauses)
    en_arts = {str(int(m.group(1))) for m in _RX_EN_HEAD.finditer(_s(contract_text))}
    if not arts and not en_arts:
        return [], False   # 조 번호 체계가 없는 계약 — 판정하지 않는다
    # 수정안이 새로 만드는 조는 참조해도 된다
    created: set[str] = set()
    for e in getattr(brief, "appendix", []) or []:
        if "신설" in _s(getattr(e, "mode", "")) or "신설" in _s(getattr(e, "location", "")):
            created |= {k for k, _ in _refs(_s(getattr(e, "location", "")))}
            created |= {k for k, _ in _refs(_s(getattr(e, "new_text", ""))[:40])}
    for e in getattr(brief, "appendix", []) or []:
        # 조 머리글로 시작하는 수정 문구는 조 신설이다(표시 방식이 '신설' 이 아니어도)(2026-12-04 시뮬: 제10조의2 신설을 다른 쟁점이 참조)
        if re.match(r"\s*제\s*\d+\s*조(?:\s*의\s*\d+)?\s*[(（]", _s(getattr(e, "new_text", ""))):
            created |= {k for k, _ in _refs(_s(getattr(e, "new_text", ""))[:40])}
    out: list[Violation] = []
    seen: set[tuple[str, str]] = set()

    def scan(where: str, text: str) -> None:
        # 같은 글(쟁점 설명·답변)이 법령을 들고 있으면 계약에 없는 번호의 '제N조' 는 그 법령 조문이다 — 앞 문장에서 법을 밝히고
        # 뒤 문장에서 "제15조는 불리한 약정을 무효로 한다", "경영간섭(제18조)" 처럼 이어 쓴다(2026-12-04 시뮬 실측).
        # '본 계약 제N조' 처럼 계약이라고 밝힌 참조는 그대로 검사한다.
        law_ctx = bool(_RX_LAW_NAME.search(_s(text)))
        if arts:
            for k, raw in _refs(text):
                if law_ctx and k not in arts and not re.search(
                        rf"(?:본|이|당해|위|해당)\s*계약(?:서)?\s*{re.escape(raw)}", _s(text)):
                    continue
                if k not in arts and k not in created and (where, k) not in seen:
                    seen.add((where, k))
                    out.append(Violation("조항 참조 오류", where, f"계약에 없는 조항 '{raw}'"))
        if en_arts:
            for m in _RX_EN_REF.finditer(_s(text)):
                k = str(int(m.group(1)))
                if k not in en_arts and (where, "en" + k) not in seen:
                    seen.add((where, "en" + k))
                    out.append(Violation("조항 참조 오류", where, f"계약에 없는 조항 '{m.group(0)}'"))

    for it in getattr(brief, "cards", []) or []:
        where = _s(getattr(it, "no", "")) or _s(getattr(it, "title", ""))
        scan(where, " ".join(_s(c) for c in getattr(it, "clauses", []) or []))
        scan(where, " ".join(_s(getattr(it, f, "")) for f in ("title", "current", "problem", "action")))
    for e in getattr(brief, "appendix", []) or []:
        where = _s(getattr(e, "no", "")) or _s(getattr(e, "location", ""))
        scan(where, _s(getattr(e, "location", "")))
        scan(where, _s(getattr(e, "new_text", "")))
    for r in getattr(brief, "requests", []) or []:
        scan(f"요청 {_s(getattr(r, 'index', ''))}", _s(getattr(r, "answer", "")))
    return out, True


# ── 5. 수정 방향 위반 ───────────────────────────────────────────────────────

def check_direction(brief: Any, contract_text: str, ours: list[str], theirs: list[str]) -> tuple[list[Violation], bool]:
    from runtime.review.direction_gate import _added_part, check_added_text, expand_labels

    ours = expand_labels([x for x in ours or [] if x], contract_text)
    theirs = [x for x in expand_labels([x for x in theirs or [] if x], contract_text) if x not in ours]
    if not ours:
        return [], False
    out: list[Violation] = []
    for e in getattr(brief, "appendix", []) or []:
        new = _s(getattr(e, "new_text", ""))
        if not new.strip() or _s(getattr(e, "_compliance", "")).strip():
            continue   # 법령 준수를 위해 우리 권리를 좁히는 수정은 근거 법령을 밝혔으므로 방향 위반이 아니다
        added = _added_part(_s(getattr(e, "current_text", "")), new)
        for b in check_added_text(added, contract_text=contract_text, ours=ours, theirs=theirs):
            out.append(Violation("수정 방향 위반", _s(getattr(e, "no", "")) or _s(getattr(e, "location", "")),
                                 f"{b.get('kind')}{('(' + b['family'] + ')') if b.get('family') else ''} — '{_s(b.get('sentence'))[:80]}'"))
    return out, True


# ── 6. 도구 메시지 노출 ─────────────────────────────────────────────────────

_RX_CODE_IDS = re.compile(r"\b(?:KR|EN|CP|MI|MR|DLR)-\d[\w-]*|\b(?:counsel|clr|fnd|pkg)_[\w-]+|\{\s*['\"]\w+['\"]\s*:")


def check_tool_messages(text: str) -> list[Violation]:
    from runtime.review.delivery_docs import RX_TOOL_STATUS
    from runtime.review.verification_gate import RX_INTERNAL

    hits: list[str] = []
    for rx in (RX_TOOL_STATUS, RX_INTERNAL, _RX_CODE_IDS):
        hits += [m.group(0) for m in rx.finditer(_s(text))]
    hits = list(dict.fromkeys(hits))
    return [Violation("도구 메시지 노출", "전달본 본문", ", ".join(hits[:8]))] if hits else []


# ── 실행 ───────────────────────────────────────────────────────────────────

def run_gate(brief: Any, *, contract_text: str, clauses: list[Any] | None = None,
             ours: list[str] | None = None, theirs: list[str] | None = None) -> GateResult:
    from runtime.review.business_brief import brief_text

    res = GateResult()
    res.violations += check_requests(getattr(brief, "requests", []) or [])
    res.checked.append("질문 미답변")
    if _s(contract_text).strip():
        res.violations += check_quotes(brief, contract_text)
        res.checked.append("원문에 없는 인용")
        ref_v, ran = check_references(brief, contract_text, clauses)
        res.violations += ref_v
        if ran:
            res.checked.append("조항 참조 오류")
        dir_v, ran = check_direction(brief, contract_text, list(ours or []), list(theirs or []))
        res.violations += dir_v
        if ran:
            res.checked.append("수정 방향 위반")
    res.violations += check_blanks(brief)
    res.checked.append("가짜 공란")
    res.violations += check_tool_messages(brief_text(brief))
    res.checked.append("도구 메시지 노출")
    return res


# ── 표기 문제 자동 정정(2026-12-07) ─────────────────────────────────────────
#
# 오타 하나·설명 괄호 하나 때문에 검토의견서 전체가 나가지 않는 일이 반복됐다(요구사항 v10·v11). 전달본의 "설명 문장" 에서
# 생긴 표기 문제는 고쳐서 내보내고, 무엇을 고쳤는지 법무 참고용으로 남긴다. 보류는 계약서 수정 자체가 틀렸거나(수정 방향
# 위반·없는 조항 참조·고칠 문장이 원문에 없음) 요청에 답하지 못한 경우에만 한다.

_REPAIR_TEXT_FIELDS = ("current", "problem", "action", "title", "fallback", "recommendation", "existing", "limits", "loss")


def _items(brief: Any) -> list[Any]:
    cards = list(getattr(brief, "cards", []) or [])
    return cards + [d for d in getattr(brief, "decisions", []) or [] if d not in cards]


def _unquote_misquotes(brief: Any, contract_text: str) -> list[Violation]:
    """쟁점 설명에서 원문과 다른 따옴표 인용 — 따옴표만 걷어 내 '원문 그대로' 라고 내세우지 않게 한다(내용은 그대로 둔다)."""
    src = source_key(contract_text)
    fixed: list[Violation] = []
    for it in getattr(brief, "cards", []) or []:
        cur = _s(getattr(it, "current", ""))

        def repl(m: "re.Match[str]") -> str:
            q = _strip_glosses(m.group(1))
            if not (re.search(r"[가-힣]", q) or len(q.split()) >= 3):
                return m.group(0)
            if _in_source(q, src) or _tokens_in_source(q, contract_text):
                return m.group(0)
            fixed.append(Violation("원문에 없는 인용", _s(getattr(it, "no", "")) or _s(getattr(it, "title", "")),
                                   f"설명 문장의 인용 부호를 걷어 냄 — '{m.group(1)[:60]}'"))
            return m.group(1)

        new = _RX_QUOTED.sub(repl, cur)
        if new != cur:
            it.current = new
    return fixed


def _strip_tool_messages(brief: Any) -> list[Violation]:
    """내부 코드·도구 상태 문구를 본문에서 지운다."""
    from runtime.review.delivery_docs import RX_TOOL_STATUS
    from runtime.review.verification_gate import RX_INTERNAL

    hits: list[str] = []

    def clean(t: str) -> str:
        for rx in (RX_TOOL_STATUS, RX_INTERNAL, _RX_CODE_IDS):
            hits.extend(m.group(0) for m in rx.finditer(t))
            t = rx.sub("", t)
        return re.sub(r"\s{2,}", " ", t).strip()

    for it in _items(brief):
        for f in _REPAIR_TEXT_FIELDS:
            v = getattr(it, f, None)
            if isinstance(v, str) and v:
                setattr(it, f, clean(v))
    if isinstance(getattr(brief, "conclusion", None), list):
        brief.conclusion = [clean(_s(c)) for c in brief.conclusion]
    for r in getattr(brief, "requests", []) or []:
        if isinstance(getattr(r, "answer", None), str):
            r.answer = clean(r.answer)
    hits = list(dict.fromkeys(hits))
    return [Violation("도구 메시지 노출", "전달본 본문", "지움 — " + ", ".join(hits[:8]))] if hits else []


def _is_presentation(v: Violation) -> bool:
    """전달본 설명 문장의 표기 문제인지 — 보류하지 않고 고치거나 법무 참고로만 남긴다."""
    if v.category in ("도구 메시지 노출", "가짜 공란"):
        return True
    # 쟁점 설명 속 인용은 표기 문제다. 수정 문구의 '현재 문구'(바꿔 넣을 원문)가 원문에 없는 것은 실질 결함이다.
    return v.category == "원문에 없는 인용" and v.detail.startswith("따옴표로 인용한")


#: 답을 확정하지 못한 요청에 싣는 답 — 사업팀용 문장(도구 상태 문구 아님).
REQUEST_HOLD_ANSWER = "이 요청은 법무가 답을 확인한 뒤 따로 알려 드립니다. 그 전에는 이 부분을 확정하지 마십시오."


def _hold_violations(brief: Any, violations: list[Violation]) -> list[Violation]:
    """결함을 그 쟁점·요청에 묶어 보류한다. 묶은 것만 돌려준다."""
    from runtime.review.business_brief import hold_item, items_at

    held: list[Violation] = []
    for v in violations:
        m = re.match(r"요청\s*(\d+)", v.where)
        if m:
            for r in getattr(brief, "requests", []) or []:
                if _s(getattr(r, "index", "")) == m.group(1):
                    # 답한 쟁점 번호는 남긴다 — 답 문장의 결함 때문에 사업부가 받을 답(어느 쟁점이 이 요청의 답인지)까지
                    # 지우면 핵심 질문에 답하지 않은 검토가 된다(2026-12-21 실측: 요청 1 이 "따로 알려 드립니다" 로만 나감)
                    r.answer, r.status = REQUEST_HOLD_ANSWER, "확인 필요"
                    r.status_reason = (v.category + " — " + v.detail)[:160]
                    held.append(v)
            continue
        hit = items_at(brief, v.where) if hasattr(brief, "cards") else []
        if not hit:
            # 위치가 쟁점 번호가 아니면(조항 경로) 그 위치의 수정 문구를 가진 쟁점으로
            hit = [getattr(e, "_item") for e in getattr(brief, "appendix", []) or []
                   if getattr(e, "_item", None) is not None and v.where and v.where in (_s(e.location), _s(e.no))]
        for it in hit:
            hold_item(brief, it, f"{v.category} — {v.detail}")
            if v.category == "조항 참조 오류":
                # 설명 문장의 없는 조항 번호도 사업팀에 그대로 나가지 않게 지운다
                bad = re.search(r"'([^']+)'", v.detail)
                if bad:
                    for f in ("title", "current", "problem", "action", "fallback"):
                        t = _s(getattr(it, f, ""))
                        if bad.group(1) in t:
                            setattr(it, f, re.sub(r"\s{2,}", " ", t.replace(bad.group(1), "해당 조항")))
        if hit:
            held.append(v)
    return held


def apply_gate(brief: Any, **kw: Any) -> GateResult:
    """게이트를 돌려 결과를 전달본에 붙인다. 표기 문제(설명 문장 속 인용·도구 문구·공란 표현)는 고쳐서 내보내고,
    실질 결함만 사업팀 전달을 보류한다(사유는 법무에게만)."""
    res = run_gate(brief, **kw)
    if any(_is_presentation(v) for v in res.violations):
        repaired: list[Violation] = []
        if any(v.category == "원문에 없는 인용" for v in res.violations):
            repaired += _unquote_misquotes(brief, _s(kw.get("contract_text")))
        if any(v.category == "도구 메시지 노출" for v in res.violations):
            repaired += _strip_tool_messages(brief)
        # 공란 표현 오판은 고칠 문장이 정해져 있지 않다 — 내보내되 법무 참고로 남긴다
        repaired += [v for v in res.violations if v.category == "가짜 공란"]
        checked = res.checked
        res = run_gate(brief, **kw)
        res.checked = checked
        res.repaired = repaired
        # 고친 뒤에도 남은 표기 문제는 법무 참고로만 — 표기 문제로 전달본 전체를 막지 않는다
        res.repaired += [v for v in res.violations if _is_presentation(v)]
        res.violations = [v for v in res.violations if not _is_presentation(v)]
    if res.violations:
        # 실질 결함도 그 쟁점·그 요청만 보류한다(2026-12-07) — 문제 된 수정 문구는 거두고 나머지는 내보낸다.
        held = _hold_violations(brief, res.violations)
        if held:
            checked, repaired = res.checked, res.repaired
            res = run_gate(brief, **kw)
            res.checked, res.repaired = checked, repaired
            res.repaired += [v for v in res.violations if _is_presentation(v)]
            res.violations = [v for v in res.violations if not _is_presentation(v)]
            # 이미 문구를 거둔 쟁점에 남은 지적(쟁점 제목·조항 칸의 번호 등)은 그 쟁점의 보류로 충분하다
            again = _hold_violations(brief, res.violations)
            res.violations = [v for v in res.violations if v not in again]
            res.held = held + again
    brief.quality_gate = res.to_dict()
    if res.violations:
        # 어느 쟁점·요청에도 묶이지 않는 결함만 남는다 — 이때만 전체를 보류한다(최후 수단).
        brief.delivery_blocked = True
        brief.delivery_block_reasons = list(dict.fromkeys(list(brief.delivery_block_reasons or [])
                                                          + [v.line() for v in res.violations]))
    return res


__all__ = ["CATEGORIES", "GateResult", "PLACEHOLDER_WORDS", "Violation", "apply_gate", "contract_articles",
           "is_genuine_blank", "run_gate"]
