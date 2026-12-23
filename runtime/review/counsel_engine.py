"""사내변호사형 검토 엔진 — 심층 검토의 주 경로(2026-12-03).

기존 엔진은 룰·키워드로 쟁점을 만든 뒤 17개 남짓한 강등·삭제 게이트로 거르는 구조라, 근거 있는 쟁점까지
깎여 사업팀 전달본에 1~2건만 남는 일이 반복됐다(docs/review_output/159). 이 모듈은 심층 검토(AI 사용)일 때
그 대신 다음 절차로 검토 결과를 만든다.

  1. 절차 지침(runtime/prototype/procedure.md) + 계약 원문 전체 + 별첨 이미지 → 정형 JSON 한 번 호출
     (거래 구조 → 활동별 규제 → 질문 답변 → 전 조항 판정 → 쟁점·수정 문구 → 자기 점검)
  2. 원문 근거 검증 하나로 거른다(runtime.prototype.review.to_review)
     · 인용이 원문에 없는 쟁점은 싣지 않는다
     · 바꿀 문장이 원문에 없거나 우리 보호를 약하게 만드는 수정 문구는 걷어 낸다
     · 원문에 없는 상업조건 숫자는 [ ] 로 바꾼다
  3. 전 조항 판정 누락 검사 — 계약서의 조(條) 가운데 판정 기록이 없는 조가 있으면 그 조만 한 번 더 판정시킨다
  3-1. 시니어 재검토 — 1차가 '유지'로 넘긴 조를 반대 입장에서 다시 보고 놓친 쟁점만 더한다(같은 원문 근거 검증을 거친다)
  4. 결과를 기존 clause_results / user_review_coverage 형식으로 넘겨, 변경추적본·검증·전달본 생성기는 그대로 쓴다

AI 를 쓰지 않는 빠른 검토·회귀 시험·평가(ai=off)는 이 모듈을 거치지 않는다(기존 엔진 그대로).
호출이 실패하면(키 없음·비용 상한·응답 오류) 기존 엔진 결과를 그대로 두고 실패 사유만 meta 에 남긴다.

환경변수
  REVIEW_ENGINE   auto(기본) | counsel | legacy
                  auto    — 제공자 키가 있으면 사내변호사 엔진, 없으면 기존 엔진
                  counsel — 사내변호사 엔진(실패 시 기존 엔진 결과 + 실패 기록)
                  legacy  — 기존 엔진만
  COUNSEL_SECOND_PASS  on(기본) | off — 시니어 재검토(1차가 '유지'로 넘긴 조를 다시 보고 놓친 쟁점만 더한다)
  COUNSEL_PROVIDER  anthropic | openai (없으면 ANTHROPIC_API_KEY 가 있으면 anthropic, 없고 OPENAI_API_KEY 가 있으면 openai)
"""
from __future__ import annotations

import logging
import contextlib
import contextvars
import os
import re
from typing import Any

logger = logging.getLogger(__name__)

#: 조(條) 머리 — "제5조", "제 5 조의 2", "제5조의2", "제5의2조", "Article 5". 조 안의 참조("제5조에 따라")와
#: 구별하려고 줄 첫머리에 있는 것만 센다.
_RX_ARTICLE_HEAD = re.compile(
    r"^\s*(?:제\s*(\d+)\s*(?:조\s*(?:의\s*(\d+))?|의\s*(\d+)\s*조))(?=\s*[\(（【\[]|\s*$|\s+\S)", re.M)
_RX_ARTICLE_REF = re.compile(r"제\s*(\d+)\s*(?:조\s*(?:의\s*(\d+))?|의\s*(\d+)\s*조)")
_RX_EN_ARTICLE_HEAD = re.compile(r"^\s*(?:Article|ARTICLE|Section|SECTION)\s+(\d+)(?:\.(\d+))?\b", re.M)


def _key(num: str, sub: str | None) -> str:
    return f"{int(num)}-{int(sub)}" if sub else str(int(num))


def article_keys(contract_text: str) -> list[str]:
    """계약서 본문의 조 목록(나온 순서, 중복 제거). '5', '5-2' 형식."""
    out: list[str] = []
    for m in _RX_ARTICLE_HEAD.finditer(contract_text or ""):
        k = _key(m.group(1), m.group(2) or m.group(3))
        if k not in out:
            out.append(k)
    if not out:
        for m in _RX_EN_ARTICLE_HEAD.finditer(contract_text or ""):
            k = _key(m.group(1), None)
            if k not in out:
                out.append(k)
    return out


def swept_keys(clause_sweep: list[dict[str, Any]] | None) -> set[str]:
    keys: set[str] = set()
    for row in clause_sweep or []:
        path = str((row or {}).get("clause_path") or "")
        for m in _RX_ARTICLE_REF.finditer(path):
            keys.add(_key(m.group(1), m.group(2) or m.group(3)))
        for m in re.finditer(r"(?:Article|Section)\s+(\d+)", path, re.I):
            keys.add(_key(m.group(1), None))
    return keys


def _label(k: str) -> str:
    n, _, sub = k.partition("-")
    return f"제{n}조의{sub}" if sub else f"제{n}조"


# ── 엔진 선택 ────────────────────────────────────────────────────────────────

def pick_provider() -> str | None:
    forced = (os.environ.get("COUNSEL_PROVIDER") or "").strip().lower()
    has = {"anthropic": bool((os.environ.get("ANTHROPIC_API_KEY") or "").strip()),
           "openai": bool((os.environ.get("OPENAI_API_KEY") or "").strip())}
    if forced in has:
        return forced if has[forced] else None
    if has["anthropic"]:
        return "anthropic"
    if has["openai"]:
        return "openai"
    return None


def engine_mode() -> str:
    m = (os.environ.get("REVIEW_ENGINE") or "auto").strip().lower()
    return m if m in ("auto", "counsel", "legacy") else "auto"


def should_run() -> tuple[bool, str]:
    mode = engine_mode()
    if mode == "legacy":
        return False, "REVIEW_ENGINE=legacy"
    if pick_provider() is None:
        return False, "검토 모델 키 없음(ANTHROPIC_API_KEY / OPENAI_API_KEY)"
    return True, ""


# ── 실행 ────────────────────────────────────────────────────────────────────

def _sweep_followup_focus(review_focus: str, missing: list[str]) -> str:
    labels = ", ".join(_label(k) for k in missing)
    return ((review_focus or "").rstrip() + "\n\n" if review_focus else "") + (
        f"[보완 지시] 앞선 검토에서 다음 조를 판정하지 않았다: {labels}. "
        "이번에는 이 조들만 절차 5단계(전 조항 판정) 기준으로 판정해 clause_sweep 에 남기고, "
        "수정·삭제·확인으로 판정한 조만 issues 에 쓴다. 다른 조의 쟁점과 질문 답변은 다시 쓰지 않는다(answers 는 빈 배열).")


def second_pass_enabled() -> bool:
    return (os.environ.get("COUNSEL_SECOND_PASS") or "on").strip().lower() not in ("0", "off", "false", "no")


# 검토 단계: "full"(1차 + 누락 보완 + 시니어 재검토) / "first"(1차만 — 화면에 먼저 보여 주는 결과).
# 데모 화면은 first 로 결과를 먼저 띄우고 full 을 이어서 부른다. full 의 1차 호출은 first 가 남긴
# 응답 저장본(같은 입력 → 같은 키)을 다시 쓰므로 두 번 돈을 내지 않는다.
_STAGE: contextvars.ContextVar[str] = contextvars.ContextVar("counsel_stage", default="full")


@contextlib.contextmanager
def stage(name: str):
    tok = _STAGE.set("first" if name == "first" else "full")
    try:
        yield
    finally:
        _STAGE.reset(tok)


def current_stage() -> str:
    return _STAGE.get()


def _challenge_focus(review_focus: str, out: dict[str, Any], contract_text: str = "") -> str:
    """시니어 재검토 지시 — 첫 검토가 '유지'로 넘긴 조를 반대 입장에서 다시 본다(같은 절차·같은 출력 형식).
    우리 권리를 줄이는 1차 수정 문구는 근거와 대안을 다시 따지게 한다(our_side.weakening, 2026-12-18)."""
    from runtime.review.checklists.our_side import direction_focus, weakening

    kept = [str(r.get("clause_path") or "") for r in out.get("clause_sweep") or [] if str(r.get("verdict")) == "유지"]
    found = [f"- {i.get('clause_path')}: {i.get('title')}"
             + (f" — 지적: {str(i.get('problem') or '')[:220]}" if str(i.get("problem") or "").strip() else "")
             + ("" if str((i.get("rewrite") or {}).get("replacement_text") or "").strip() else " [수정 문구 없음]")
             for i in out.get("issues") or []]
    edits = [f"- {i.get('clause_path')}: {str((i.get('rewrite') or {}).get('replacement_text') or '')[:160]}"
             for i in out.get("issues") or [] if str((i.get("rewrite") or {}).get("replacement_text") or "").strip()]
    return ((review_focus or "").rstrip() + "\n\n" if review_focus else "") + (
        "[시니어 재검토 지시] 아래는 주니어 변호사의 1차 검토 결과다. 당신은 이를 감수하는 시니어 사내변호사다.\n"
        "1차 검토가 찾은 쟁점:\n" + ("\n".join(found) or "- (없음)") + "\n"
        "1차 검토가 '유지'로 판정한 조: " + (", ".join(kept) or "(없음)") + "\n"
        "'유지'로 판정된 조를 하나씩 다시 읽고 다음을 확인하라: ① 우리에게만 불리하거나 상대방에게만 유리한 권리·의무(일방 해지권, "
        "일방 상계·차감, 책임의 일방 전가, 기한의 이익 상실, 무제한 책임) ② 기준·금액·기한·절차가 정해지지 않아 분쟁이 될 부분 "
        "③ 다른 조항·별첨·금액과 맞지 않는 부분(조항 참조 번호, 합계, 비율, 거래 구조와 다른 대금·세금계산서·수금 주체) "
        "④ 거래 구조상 적용되는 법령의 금지·의무 위반 소지(요건이 거래 사실로 확인될 때만). "
        "또 1차 검토의 수정 문구를 아래에 적었다. 각 수정 문구와 부딪히는 같은 조·다른 조·표의 문장(넓힌 권리를 다시 좁히는 문장, "
        "새 의무와 충돌하는 '전적으로 상대방 권한' 문장, 표의 채널·분량·기간)이 남아 있으면 그 문장을 고치는 쟁점을 새로 쓴다. "
        "수정 문구가 계약에 없는 절차(예: 한 번뿐인 정산에 '다음 정산')를 가리키면 바로잡는 쟁점을 쓴다. "
        "상대방 미이행·노출 중단·해지 때 우리가 낸 돈을 돌려받는 근거가 없으면 쟁점으로 쓴다.\n"
        "또 다음을 사내 시니어 변호사 기준으로 확인하라: ⑤ 상대방에게만 있는 해지권·위약벌·지연손해금·자력구제(공급 중단·시설 이용 "
        "제한)·일방 판단 사유의 짝이 우리에게 있는가 — 없고 상대방 위반이 우리에게 큰 손해(투자금·보증금·선급금 회수 불가, 영업 중단)를 "
        "줄 수 있으면 상호 구조의 조항을 missing_clause 로 신설한다(절차 지침 원칙 14) ⑥ 1차 쟁점의 '지적' 에서 문제라고 든 계약 문장 "
        "가운데 수정 문구가 고치지 않은 문장(특히 법정 기준과 다른 숫자·요건, 같은 조의 다른 호)이 있으면 그 문장을 고치는 쟁점을 "
        "rewrite 와 함께 새로 쓴다(원칙 13) ⑦ 우리에게 불리한 해지·제재 사유 가운데 포괄 사유('의무를 위반한 경우')는 중대성·시정 기회를, "
        "상대방 판단 사유는 삭제를 요구한다(원칙 15) ⑧ 금액의 한글·숫자 표기, 합계, 연도·연차가 서로 맞는가(원칙 16) "
        "⑨ 우리가 요구한 담보·권리가 계약의 다른 금지·해지 조항에 걸리지 않는가 "
        "⑩ 우리 금전 노출을 문장마다 다시 찾는다 — 위약벌(손해배상과 별도), '특별손해·간접손해·예측 여부 불문·일체의 손해', "
        "상한 없는 책임, '발견한 날부터' 기산하는 하자기간, 보증보험·보험 가입, 지급 보류·상계. 1차 검토에 rewrite 가 없는 것은 "
        "HIGH 쟁점으로 새로 쓴다(원칙 19) ⑪ 1차 책임 상한 문구의 예외가 우리에게 불리하지 않은가 — 우리가 제공자면 고의·중과실만 "
        "(원칙 20) ⑫ 우리가 결과물을 넘기면 귀속 조항에 기보유 지식재산 유보가 있는가(원칙 21) ⑬ 공사·제조형 표준 조항이 실제 과업과 "
        "맞지 않으면 특약으로 적용 제외(원칙 22) ⑭ 우리가 대금을 받는 쪽이면 중도 해지 시 수행분 정산(원칙 23).\n"
        "1차 수정 문구:\n" + ("\n".join(edits) or "- (없음)") + "\n"
        "1차 검토가 놓친 쟁점만 issues 에 새로 쓴다. 1차 검토에 이미 있는 쟁점은 다시 쓰지 않는다. 문제가 없으면 issues 를 빈 배열로 둔다. "
        "통상적이고 우리에게 해가 없는 조항은 쟁점으로 만들지 않는다. answers 는 빈 배열로 둔다. "
        "clause_sweep 에는 다시 본 조의 최종 판정을 남긴다. 결과 문장(problem·current·action)에는 '1차 검토'·'재검토' 같은 "
        "검토 과정 말을 쓰지 않는다 — 사업팀과 상대방이 읽는 문장이다."
        + direction_focus(weakening(out, contract_text)))


def _merge(first: dict[str, Any], extra: dict[str, Any], prefix: str = "S") -> dict[str, Any]:
    out = dict(first)
    have = {str(i.get("id")) for i in first.get("issues") or []}
    seen = {(str(i.get("clause_path")), str(i.get("quote")).strip()) for i in first.get("issues") or []
            if str(i.get("quote") or "").strip()}
    add = []
    for n, it in enumerate(extra.get("issues") or [], 1):
        it = dict(it)
        if (str(it.get("clause_path")), str(it.get("quote") or "").strip()) in seen:
            continue   # 같은 조·같은 인용 — 이미 있는 쟁점
        if str(it.get("id")) in have or not str(it.get("id") or "").strip():
            it["id"] = f"{prefix}{n}"
        have.add(str(it["id"]))
        add.append(it)
    out["issues"] = list(first.get("issues") or []) + add
    out["clause_sweep"] = list(first.get("clause_sweep") or []) + list(extra.get("clause_sweep") or [])
    # 2차 검토가 1차 질문을 말만 바꿔 다시 묻는 경우("이 판은 이미 협의한 수정본인가요?" 두 번)도 한 번만(2026-12-07)
    from runtime.review.business_brief import _bigrams, _near_dup

    qs = list(first.get("confirm_questions") or [])
    kept = [_bigrams(q) for q in qs]
    for q in extra.get("confirm_questions") or []:
        if q in qs or _near_dup(q, kept):
            continue
        qs.append(q)
        kept.append(_bigrams(q))
    out["confirm_questions"] = qs
    return out


def _safe_secs(fut: Any) -> float:
    try:
        return float(fut.result().get("seconds") or 0.0)
    except Exception:  # noqa: BLE001
        return 0.0


def review(*, contract_text: str, entity: str, review_focus: str, answers: dict[str, Any] | None,
           source_docx: bytes | None = None, call: Any = None, filename: str = "",
           notes: list[str] | None = None) -> dict[str, Any]:
    """사내변호사 엔진 실행. 반환: {'result': ProtoResult, 'output', 'coverage': {...}, 'usd', 'seconds', 'provider', 'model'}.
    call: 모델 호출 함수(시험에서 바꿔 끼운다) — 기본 runtime.prototype.review.call_claude."""
    from runtime.prototype import review as P

    call = call or P.call_claude
    provider = pick_provider()
    # 사업부 답변이 계약서의 명시적 사실 여러 개와 어긋나면 엔진에 미리 알린다 — 답변만 믿고 대가 구조를 바꾸지 않게(원칙 36,
    # 2026-12-23 숏폼 계약: "제품으로 대가 지급" 답변을 믿고 현금 계약금액·입금 계좌·대금 지연손해금을 지움)
    from runtime.review.checklists.answer_conflict import conflict_note, guard_consideration

    _note = conflict_note(contract_text, "\n".join([review_focus or "", *[str(v) for v in (answers or {}).values()]]))
    if _note:
        review_focus = ((review_focus or "").rstrip() + "\n\n" + _note).strip()
    kw = dict(contract_text=contract_text, entity=entity or "", answers=dict(answers or {}),
              source_path=source_docx, provider=provider)
    if str(filename or "").strip():
        # 파일명("…_수정본", "회신") — 이미 협의한 판인지 판단하는 단서(절차 지침 원칙 10, 2026-12-07)
        kw["filename"] = str(filename).strip()
    notes = [str(n).strip() for n in notes or [] if str(n).strip()]
    if notes:
        # 계약서 여백 메모(상대방·우리 쪽 의견) — 엔진이 모두 처리하도록 따로 넘긴다(절차 지침 원칙 11, 2026-12-09)
        kw["notes"] = notes
    rec = call(review_focus=review_focus or "", **kw)
    out = rec["output"]
    usd, secs = float(rec.get("usd") or 0.0), float(rec.get("seconds") or 0.0)

    arts = article_keys(contract_text)
    missing = [k for k in arts if k not in swept_keys(out.get("clause_sweep"))]
    first_only = current_stage() == "first"
    followup = None
    if missing and not first_only:
        try:
            rec2 = call(review_focus=_sweep_followup_focus(review_focus, missing), **kw)
            out = _merge(out, rec2["output"])
            usd += float(rec2.get("usd") or 0.0)
            secs += float(rec2.get("seconds") or 0.0)
            followup = {"asked": [_label(k) for k in missing]}
        except Exception as exc:  # noqa: BLE001 - 보완 판정 실패는 첫 결과를 버리지 않는다
            followup = {"asked": [_label(k) for k in missing], "error": str(exc)[:300]}
    # 시니어 재검토와 거래 운영 장치 보완은 서로의 결과가 필요 없다 — 동시에 돌려 기다리는 시간을 줄인다(2026-12-17 실측: 순차로
    # 23~28초 + 82~171초). 운영 장치 빈틈은 1차(+조항 보완) 결과로 판단한다.
    from concurrent.futures import ThreadPoolExecutor

    from runtime.review.checklists.deal_operations import operations_gaps, ops_followup_focus, ops_issue_ids, prioritize

    gaps = operations_gaps(out, contract_text) if not first_only else []
    jobs: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        if second_pass_enabled() and not first_only:
            jobs["challenge"] = pool.submit(call, review_focus=_challenge_focus(review_focus, out, contract_text), **kw)
        if gaps:
            # 거래 운영 장치(검수 연동 대금·확정 납기·지체상금·하자 보완·비용 한도·지급기한·종료 정산·중립 분쟁 해결) — 우리가 대금을
            # 내는 계약에서 계약서에 없고 엔진도 다루지 않았으면 그 항목만 다시 맡겨 문구까지 받는다(절차 지침 원칙 26, 2026-12-17)
            jobs["ops"] = pool.submit(call, review_focus=ops_followup_focus(review_focus, gaps), **kw)
    challenge = None
    if "challenge" in jobs:
        try:
            rec3 = jobs["challenge"].result()
            n0 = len(out.get("issues") or [])
            # 우리 권리를 줄인 1차 수정과 같은 원문 문장을 재검토가 다시 썼으면 그 문구로 바꾼다(원칙 29)
            from runtime.review.checklists.our_side import supersede, weakening

            out, extra3, superseded = supersede(out, rec3["output"], {f["id"] for f in weakening(out, contract_text)})
            out = _merge(out, extra3, prefix="R")
            usd += float(rec3.get("usd") or 0.0)
            secs += float(rec3.get("seconds") or 0.0)
            challenge = {"added": len(out.get("issues") or []) - n0, **({"superseded": superseded} if superseded else {})}
        except Exception as exc:  # noqa: BLE001 - 재검토 실패는 1차 결과를 버리지 않는다
            challenge = {"error": str(exc)[:300]}
    operations = None
    if "ops" in jobs:
        try:
            rec4 = jobs["ops"].result()
            n0 = len(out.get("issues") or [])
            # 보완 쟁점은 OP 번호로 — 엔진이 앞선 쟁점과 겹치는 번호("I-03a")를 쓰면 다른 쟁점의 나뉜 수정으로 읽혔다
            ops_out = {**rec4["output"], "issues": ops_issue_ids(rec4["output"].get("issues") or [], gaps)}
            out = _merge(out, ops_out, prefix="OP")
            usd += float(rec4.get("usd") or 0.0)
            # 동시에 돌렸으므로 걸린 시간은 둘 중 긴 쪽만 더한다
            secs += max(0.0, float(rec4.get("seconds") or 0.0) - float((jobs.get("challenge") and _safe_secs(jobs["challenge"])) or 0.0))
            operations = {"asked": [g["key"] for g in gaps], "added": len(out.get("issues") or []) - n0}
        except Exception as exc:  # noqa: BLE001 - 보완 실패는 앞선 결과를 버리지 않는다
            operations = {"asked": [g["key"] for g in gaps], "error": str(exc)[:300]}
    if out.get("ops_handled"):
        operations = {**(operations or {}), "already_handled": list(out["ops_handled"])}
    still = [k for k in arts if k not in swept_keys(out.get("clause_sweep"))]
    # 우리가 임차인인 임대차: 보증금 담보권(전세권·근저당권) 설정 조항이 없으면 엔진이 빠뜨려도 신설 쟁점을 낸다(2026-12-08)
    from runtime.review.checklists.lease_deposit_security import ensure_deposit_security

    out = ensure_deposit_security(out, contract_text)
    # 모든 계약: 금액의 한글 표기와 숫자 표기가 다르면 엔진이 놓쳐도 정정 쟁점을 낸다(2026-12-10)
    from runtime.review.checklists.amount_words import ensure_amount_consistency

    out = ensure_amount_consistency(out, contract_text)
    # 모든 계약: 상대방 해지권 조항만 있고 우리 해지권이 없으면 상호 구조의 해지권을 신설한다(2026-12-10)
    from runtime.review.checklists.one_sided_termination import ensure_our_termination

    out = ensure_our_termination(out, contract_text)
    # 모든 계약: 본문이 인용한 별첨이 없거나 "추후 변경 예정" 같은 미확정 문구가 남으면 체결 전 확인 쟁점을 낸다(2026-12-10)
    # 모든 계약: 사업부가 이미 답한 사실(계약 법인 등)은 다시 묻지 않고 계약서에 바로 반영한다(2026-12-17)
    from runtime.review.checklists.answered_facts import ensure_answered_facts

    out = ensure_answered_facts(out, contract_text, answers, review_focus or "")
    from runtime.review.checklists.attachments import ensure_attachments

    out = ensure_attachments(out, contract_text)
    # 우리 금전 노출(위약벌·무제한 손해·상한 예외·기보유 지식재산·열린 하자기간·과업과 맞지 않는 보증보험) — 엔진 수정 문구가
    # 다루지 않은 문장에만 쟁점을 더한다(2026-12-16 실측: 상대방 표준 양식의 컨설팅 용역계약)
    from runtime.review.checklists.provider_exposure import ensure_exposure

    out = ensure_exposure(out, contract_text)
    # 성과물 권리를 우리에게 넘기는 계약: 2차적저작물작성권(저작권법 제45조 제2항)·저작인격권 불행사(2026-12-21)
    from runtime.review.checklists.ip_transfer import ensure_derivative_rights

    out = ensure_derivative_rights(out, contract_text)
    # 법무팀 수정본에서 일반화한 결함(2026-12-21): 폐지된 도산 용어, 통지 침묵 승낙 간주, 선급금-보증서 순서
    from runtime.review.checklists.legal_hygiene import ensure_hygiene

    out = ensure_hygiene(out, contract_text)
    # 견적서 원용 한정을 넣었으면 다른 문서(과업내용서)의 같은 "갈음" 문장에도(2026-12-21)
    from runtime.review.checklists.attachments import incorporation_mirror

    out = {**out, "issues": list(out.get("issues") or []) + incorporation_mirror(out, contract_text)}
    # 실행마다 달라지면 안 되는 보정(2026-12-21 재검토): 요청·계약서에 있는 날짜를 빈칸으로 두지 않고, 법령 준수 목록에서 법령을 빼지 않는다
    # 답변을 전제로 현금 지급 장치를 지운 수정은 빼고, 대가 구조를 체결 전 확인 쟁점으로 올린다(원칙 36)
    out = guard_consideration(out, contract_text, answers, review_focus or "")
    from runtime.review.checklists.fixed_points import apply_fixed_points

    out = apply_fixed_points(out, "\n".join([contract_text or "", review_focus or "", *[str(v) for v in (answers or {}).values()]]))
    # 결과물 정확성(원칙 30·31, 2026-12-18): 주민등록번호 가림, 같은 문장 중복 수정 정리, 근거 없는 우리 권리 약화 제거,
    # 원문 호 번호 유지, 검토 과정 말 제거
    from runtime.review.checklists.our_side import (dedupe_rewrites, drop_noop, drop_unfounded, keep_item_number,
                                                    mask_rrn, renumber_inserts, strip_process_words)

    out = mask_rrn(out, contract_text)
    out = dedupe_rewrites(out)
    out, direction_dropped = drop_unfounded(out, contract_text)
    fixed_issues = []
    for it in out.get("issues") or []:
        it = dict(it)
        rw = dict(it.get("rewrite") or {})
        if rw.get("target_text") and rw.get("replacement_text"):
            rw["replacement_text"] = keep_item_number(str(rw["target_text"]), str(rw["replacement_text"]))
            it["rewrite"] = rw
        for f in ("problem", "current", "action", "title"):
            if it.get(f):
                it[f] = strip_process_words(str(it[f]))
        # 조치가 "별도 수정하지 않는다 / 현행 유지 / 다른 조 보완으로 갈음" 인데 수정 문구가 붙어 있으면 메모와 변경추적본이 어긋난다
        # (2026-12-21 실측: 제12조 제4호 메모는 '수정하지 않음' 인데 변경추적본에는 문구가 들어감) — 조치를 따른다
        if it.get("rewrite") and re.search(r"별도\s*수정하지\s*않|^\s*(?:이\s*조항은\s*)?(?:수정하지\s*않|현행\s*유지)|보완으로\s*갈음",
                                           str(it.get("action") or "")):
            it["rewrite"] = {}
        fixed_issues.append(it)
    out = drop_noop({**out, "issues": fixed_issues})
    # 사내변호사의 우선순위 — 협상 요구를 사업팀이 쓸 분량으로, 확인 질문은 서명 전에 꼭 필요한 것만(원칙 27, 2026-12-17)
    from runtime.review.checklists.deal_operations import is_affiliate_deal

    out = prioritize(out, affiliate=is_affiliate_deal(review_focus or "", *[str(v) for v in (answers or {}).values()]))
    # 신설 항 번호는 우선순위 정리 뒤에 — 기타 정리(LOW)로 내려가 변경추적본에 들어가지 않는 신설 항의 번호를 잡아 두면 번호가
    # 비었다(2026-12-18 실측: 제13조 ③·④ 가 정리로 내려가고 ⑤ 만 들어감)
    out = renumber_inserts(out, contract_text)
    # 위치 바로잡기(2026-12-21 교육계약): 메모 위치를 대상 문장의 실제 조·항·호로, 호 신설의 기준 단락과 번호를 계약서 구조로
    from runtime.review.checklists.placement import place

    out = place(out, contract_text)
    # 사용자 답변·요청·계약서 메모에 나온 값은 지어낸 숫자가 아니다 — 빈칸으로 바꾸지 않는다
    allowed = "\n".join([review_focus or "", *[str(v) for v in (answers or {}).values()], *notes])
    pr = P.to_review(out, contract_text=contract_text, allowed_text=allowed)
    pr.dropped.extend(direction_dropped)
    # 한 쟁점의 여러 문장 수정은 전달본에서 한 쟁점으로(쟁점 수를 문장 수로 세지 않는다 — 원칙 27, 2026-12-17)
    from runtime.review.checklists.deal_operations import group_for_brief

    grouped = group_for_brief(pr.clause_results)
    coverage = {"articles": len(arts), "judged": len(arts) - len(still),
                "unjudged": [_label(k) for k in still], "followup": followup, "senior_challenge": challenge,
                "operations": operations, "triage": out.get("triage"), "grouped": grouped,
                "stage": "first" if first_only else "full"}
    pr.meta["prototype"]["sweep_coverage"] = coverage
    return {"result": pr, "output": out, "coverage": coverage, "usd": round(usd, 4), "seconds": round(secs, 1),
            "provider": rec.get("provider") or provider, "model": rec.get("model"), "cached": bool(rec.get("cached"))}


def _bare_label(label: str) -> str:
    """'광고주(㈜일룸)' → '광고주', '“Company”' → 'Company'."""
    return re.sub(r"\s*[(（].*$", "", str(label or "")).strip(" ‘’'\"“”")


def _use_counsel_parties(meta: dict[str, Any], role: dict[str, Any], contract_text: str) -> None:
    """마지막 검증(verification_gate.ensure_current)이 쓸 우리·상대방 호칭을 엔진이 정한 호칭으로 바꾼다.

    검증 입력은 기존 엔진의 당사자 추정에서 왔는데, 그 추정이 틀리면(2026-12-04 시뮬: 임차인 계약에서 우리=임대인,
    해외 딜러 계약에서 우리=Dealer) 우리에게 유리한 수정이 '우리 보호 축소'·'책임 방향 역전' 으로 막혔다.
    엔진의 호칭이 계약서에 실제로 쓰였을 때만 바꾼다."""
    from runtime.review.direction_gate import resolve_party_label

    ours = resolve_party_label(str(role.get("our_label") or ""), contract_text) or _bare_label(role.get("our_label"))
    theirs = resolve_party_label(str(role.get("counterparty_label") or ""), contract_text) \
        or _bare_label(role.get("counterparty_label"))
    if not ours or not theirs or ours == theirs or ours not in contract_text or theirs not in contract_text:
        return
    vg = meta.get("verification_gate") if isinstance(meta.get("verification_gate"), dict) else None
    if vg is None:
        return
    inp = vg.setdefault("inputs", {})
    old_o, old_t = list(inp.get("ours") or []), list(inp.get("theirs") or [])
    inp["ours"] = list(dict.fromkeys([ours, *[x for x in old_o if x not in (theirs,) and x not in old_t]]))
    inp["theirs"] = list(dict.fromkeys([theirs, *[x for x in old_t if x not in (ours,) and x not in old_o]]))
    inp["party_confirmed"] = True
    vg["version"] = None   # 호칭이 바뀌었으니 저장된 검증은 무효 — 출력 직전에 다시 검증한다
    meta["counsel_parties"] = {"ours": ours, "theirs": theirs, "replaced": {"ours": old_o, "theirs": old_t}}


def _checklist_titles() -> dict[str, str]:
    """type_checklists.md 의 '## F. IT 용역…' 제목 → {'F': 'F. IT 용역…'}."""
    from pathlib import Path

    try:
        text = (Path(__file__).resolve().parents[1] / "prototype" / "type_checklists.md").read_text(encoding="utf-8")
    except OSError:
        return {}
    return {m.group(1): m.group(0)[3:].strip() for m in re.finditer(r"^## ([A-Z])\.[^\n]*", text, re.M)}


def counsel_type_label(checklist: list[dict[str, Any]]) -> str:
    """유형별 체크리스트에서 엔진이 고른 유형 — 가장 많이 판정한 유형 이름("K. 광고 게재·콘텐츠 제작(…)" → "광고 게재·콘텐츠 제작")."""
    counts: dict[str, int] = {}
    titles = _checklist_titles()
    for row in checklist or []:
        raw = str(row.get("type") or "").strip()
        # 유형 기호만 쓴 경우("F") — 체크리스트 절 제목으로 바꾼다(문서 머리에 "F 계약" 이 찍히던 문제, 2026-12-09)
        if re.fullmatch(r"[A-Z][.)]?", raw):
            raw = titles.get(raw[0], "")
        # "K. 광고…", "K) 광고…", "K 광고…" 모두 — 문서 머리에 "K 광고 게재…" 로 기호가 새던 문제(2026-12-09)
        t = re.sub(r"^\s*[A-Z](?:\s*[.)]|\s)\s*", "", raw).strip()
        t = re.sub(r"\s*[(（].*$", "", t).strip()
        t = re.sub(r"\s*—.*$", "", t).strip()
        # 뼈대 점검 줄(연결·구조·의무)은 계약 유형이 아니다 — 유형 이름으로 쓰지 않는다(2026-12-18)
        if t and t not in ("공통", "연결", "구조", "의무"):
            counts[t] = counts.get(t, 0) + 1
    return max(counts, key=counts.get) if counts else ""


def _use_counsel_type(meta: dict[str, Any], checklist: list[dict[str, Any]]) -> None:
    label = counsel_type_label(checklist)
    cs = meta.get("canonical_state") if isinstance(meta.get("canonical_state"), dict) else None
    if not label or cs is None:
        return
    if cs.get("contract_type_label") and cs.get("contract_type_label") != label:
        cs["legacy_contract_type_label"] = cs.get("contract_type_label")
    cs["contract_type_label"] = f"{label} 계약" if not label.endswith("계약") else label


def apply(*, clause_results: list[dict[str, Any]], meta: dict[str, Any], run: dict[str, Any]) -> list[dict[str, Any]]:
    """기존 엔진 결과(clause_results·meta)를 사내변호사 엔진 결과로 바꾼다. 새 clause_results 를 돌려준다.
    기존 엔진의 결과는 버리지 않고 meta['legacy_engine'] 에 건수만 남긴다(법무 비교용)."""
    pr = run["result"]
    crs = pr.clause_results
    high = [c for c in crs if str(c.get("risk_tier")) == "HIGH"]
    med = [c for c in crs if str(c.get("risk_tier")) == "MEDIUM"]
    low = [c for c in crs if str(c.get("risk_tier")) == "LOW"]
    general = [{"what": q, "who": "사업부", "when": "서명 전"} for q in (pr.meta["prototype"].get("confirm_questions") or [])
               if str(q).strip()]
    # 유형별 필수 조항 가운데 없음·불충분인데 어느 쟁점에도 잇지 않은 항목 — 모델이 쟁점으로 만들지 않았어도 조용히 빠지지 않게
    # 체결 전 확인 사항으로 싣는다(2026-12-04 시뮬: 경쟁사 출연 금지·반부패 조항 부재를 체크리스트에만 적고 쟁점에서 빠뜨림)
    ids = {str(c.get("counsel_issue_id") or c.get("finding_id") or c.get("clause_id") or "") for c in crs}
    for row in pr.meta["prototype"].get("checklist") or []:
        st = str(row.get("status") or "")
        item = re.sub(r"^\s*필수\s*[:：]\s*", "", str(row.get("item") or "")).strip()
        if not item or item.startswith("함정") or st not in ("없음", "불충분"):
            continue
        if str(row.get("type") or "").strip() in ("연결", "구조", "의무"):
            continue   # 뼈대 점검 줄은 보완 호출(structure_gaps)이 문구까지 받는다 — 여기서 확인 사항으로 따로 싣지 않는다
        if any(str(i) in ids for i in row.get("issue_ids") or []):
            continue
        # 항목 이름만으로 무엇을 넣을지 알 수 없는 줄("정의·예외 — 불충분")은 사업팀이 할 일이 없다 — 법무 기록에만 둔다(2026-12-09)
        if len(re.sub(r"[\s·,/()]", "", item)) < 5 or re.fullmatch(
                r"[\s·,/]*(?:정의|예외|기타|일반|공통)(?:[\s·,/]+(?:정의|예외|기타|일반|공통))*[\s·,/]*", item):
            continue
        general.append({"what": f"{item} — 계약서에 {'없음' if st == '없음' else '불충분'}. 보완할지 법무와 정한다",
                        "who": "법무·사업부", "when": "서명 전"})
    if general and crs:
        crs[0].setdefault("brief_checks", []).extend(general)
    meta["legacy_engine"] = {"clause_results": len(clause_results),
                             "high": sum(1 for c in clause_results if isinstance(c, dict) and str(c.get("risk_tier")).upper() == "HIGH")}
    meta["user_review_coverage"] = pr.coverage
    meta["final_findings"] = {"high_issues": high, "medium_issues": med + low, "top_risks": high[:5],
                              "source": "counsel_engine"}
    meta["party_role"] = {**(meta.get("party_role") or {}), **pr.meta["party_role"]} \
        if isinstance(meta.get("party_role"), dict) else pr.meta["party_role"]
    _use_counsel_parties(meta, pr.meta["party_role"], run.get("contract_text") or "")
    _use_counsel_type(meta, pr.meta["prototype"].get("checklist") or [])
    # 기존 엔진의 거래 판단·시나리오 서술은 다른 쟁점 목록을 전제로 쓴 것이라 섞으면 서로 어긋난다
    for k in ("deal_assessment", "deal_scenarios", "overall_recommendation"):
        meta.pop(k, None)
    meta["counsel_engine"] = {"used": True, "provider": run.get("provider"), "model": run.get("model"),
                              "usd": run.get("usd"), "seconds": run.get("seconds"), "cached": run.get("cached"),
                              "issues": len(crs), "high": len(high), "medium": len(med), "low": len(low),
                              "dropped": pr.dropped, "sweep_coverage": run.get("coverage"),
                              **{k: pr.meta["prototype"].get(k) for k in
                                 ("deal_summary", "money_flows", "regulatory", "clause_sweep", "confirm_questions",
                                  "checklist", "criteria_check")}}
    return crs


def try_apply(*, clause_results: list[dict[str, Any]], meta: dict[str, Any], contract_text: str, entity: str,
              review_focus: str | None, answers: dict[str, Any] | None, source_docx: bytes | None = None,
              filename: str = "", notes: list[str] | None = None,
              call: Any = None) -> list[dict[str, Any]]:
    """실행 조건이 맞으면 엔진을 돌려 결과를 바꾸고, 아니면(또는 실패하면) 기존 결과를 그대로 돌려준다."""
    ok, why = should_run() if call is None else (True, "")
    if not ok:
        meta["counsel_engine"] = {"used": False, "reason": why}
        return clause_results
    try:
        run = review(contract_text=contract_text, entity=entity, review_focus=review_focus or "", answers=answers,
                     source_docx=source_docx, call=call, filename=filename, notes=notes)
    except Exception as exc:  # noqa: BLE001 - 실패하면 기존 엔진 결과로 계속
        logger.warning("counsel engine failed — legacy result kept: %s", exc)
        meta["counsel_engine"] = {"used": False, "reason": "실행 실패 — 기존 엔진 결과 사용", "error": str(exc)[:500]}
        return clause_results
    return apply(clause_results=clause_results, meta=meta, run={**run, "contract_text": contract_text})


__all__ = ["apply", "article_keys", "engine_mode", "pick_provider", "review", "should_run", "swept_keys", "try_apply"]
