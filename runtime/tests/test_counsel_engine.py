"""사내변호사 엔진(runtime.review.counsel_engine) — 심층 검토 주 경로 연결(2026-12-03).

모델 호출은 가짜 함수로 바꿔 끼운다(실호출·과금 없음).
"""
from __future__ import annotations

import pytest

from runtime.review import counsel_engine as CE
from runtime.review import loss_path_gate as LP
from runtime.review import redline_integrity as RI

CONTRACT = """용역 계약서

주식회사 가나(이하 "갑")와 주식회사 다라(이하 "을")는 다음과 같이 계약을 체결한다.

제1조 (목적) 본 계약은 갑이 을에게 서포터즈 운영을 위탁하는 데 필요한 사항을 정한다.
제2조 (대금) 갑은 을에게 용역대금 일천만 원을 지급한다.
제2조의2 (기한의 이익) 갑이 대금 지급을 1회라도 지체하면 갑은 기한의 이익을 상실한다.
제3조 (광고 표시) 을은 서포터즈 게시물에 광고 표시를 하지 않을 수 있다.
"""


def _issue(iid: str, quote: str, risk: str = "HIGH", **kw):
    base = {"id": iid, "clause_path": "", "clause_title": "", "quote": quote, "missing_clause": False,
            "title": f"쟁점 {iid}", "risk": risk, "action_type": "필수수정", "current": "현재", "problem": "문제",
            "action": "조치", "rewrite": {"location": "", "target_text": "", "replacement_text": ""}, "outside_actions": []}
    base.update(kw)
    return base


def _out(issues, sweep, answers=None):
    return {"our_party": {"label": "갑", "role": "위탁자", "basis_quote": ""}, "counterparty_label": "을",
            "deal_summary": "서포터즈 운영 위탁", "money_flows": [], "regulatory": [], "answers": answers or [],
            "issues": issues, "clause_sweep": sweep, "confirm_questions": ["대금 지급일을 정했는가"]}


def test_article_keys_reads_article_suffix_forms():
    assert CE.article_keys(CONTRACT) == ["1", "2", "2-2", "3"]
    assert CE.article_keys("제 5 조의 2 (보증)\n본문\n제5의3조 (기타)\n") == ["5-2", "5-3"]
    # 조 안의 참조는 조 머리가 아니다
    assert CE.article_keys("제1조 (목적) 제3조에 따라 정한다.\n") == ["1"]


def test_review_asks_again_for_unjudged_articles_and_merges(monkeypatch):
    monkeypatch.setenv("COUNSEL_SECOND_PASS", "off")
    calls = []

    def fake(**kw):
        calls.append(kw["review_focus"])
        if len(calls) == 1:
            return {"output": _out([_issue("I1", "갑은 을에게 용역대금 일천만 원을 지급한다")],
                                   [{"clause_path": "제1조", "verdict": "유지", "note": ""},
                                    {"clause_path": "제2조", "verdict": "수정", "note": ""}]),
                    "usd": 0.1, "seconds": 1.0, "provider": "fake", "model": "m"}
        return {"output": _out([_issue("I1", "갑은 기한의 이익을 상실한다")],
                               [{"clause_path": "제2조의2", "verdict": "수정", "note": ""},
                                {"clause_path": "제3조", "verdict": "수정", "note": ""}]),
                "usd": 0.05, "seconds": 1.0}

    run = CE.review(contract_text=CONTRACT, entity="가나", review_focus="표시광고법상 문제되나요?", answers={}, call=fake)
    assert len(calls) == 2
    assert "제2조의2" in calls[1] and "제3조" in calls[1] and "[보완 지시]" in calls[1]
    assert run["coverage"]["judged"] == 4 and run["coverage"]["unjudged"] == []
    ids = [c["finding_id"] for c in run["result"].clause_results]
    assert ids == ["I1", "S1"]          # 보완 판정 쟁점은 겹치지 않는 id 로 합친다
    assert run["usd"] == pytest.approx(0.15)


def test_quote_not_in_source_is_dropped_and_rest_kept():
    def fake(**kw):
        return {"output": _out([_issue("A", "을은 서포터즈 게시물에 광고 표시를 하지 않을 수 있다"),
                                _issue("B", "원문에 전혀 없는 지어낸 문장입니다 여기")],
                               [{"clause_path": f"제{n}", "verdict": "유지", "note": ""} for n in ("1조", "2조", "2조의2", "3조")]),
                "usd": 0, "seconds": 0}

    run = CE.review(contract_text=CONTRACT, entity="가나", review_focus="", answers={}, call=fake)
    assert [c["finding_id"] for c in run["result"].clause_results] == ["A"]
    assert run["result"].dropped[0]["id"] == "B"


def test_apply_replaces_results_and_keeps_findings_unfiltered():
    def fake(**kw):
        return {"output": _out([_issue("H", "을은 서포터즈 게시물에 광고 표시를 하지 않을 수 있다", "HIGH"),
                                _issue("M", "갑은 을에게 용역대금 일천만 원을 지급한다", "MEDIUM")],
                               [{"clause_path": p, "verdict": "확인", "note": ""} for p in ("제1조", "제2조", "제2조의2", "제3조")],
                               answers=[{"question": "표시광고법상 문제되나요?", "conclusion": "문제된다", "reasons": "추천·보증 심사지침",
                                         "risk": "과징금", "contract_actions": "표시 의무 명시", "outside_actions": "", "issue_ids": ["H"]}]),
                "usd": 0, "seconds": 0, "provider": "fake", "model": "m"}

    legacy = [{"clause_id": "KR-1", "risk_tier": "HIGH"}]
    meta: dict = {"deal_assessment": {"x": 1}}
    crs = CE.try_apply(clause_results=legacy, meta=meta, contract_text=CONTRACT, entity="가나",
                       review_focus="표시광고법상 문제되나요?", answers={}, call=fake)
    assert [c["finding_id"] for c in crs] == ["H", "M"]
    assert meta["counsel_engine"]["used"] is True and meta["legacy_engine"]["clause_results"] == 1
    assert [c["finding_id"] for c in meta["final_findings"]["high_issues"]] == ["H"]
    assert meta["user_review_coverage"][0]["matched_finding_ids"] == ["H"]
    assert "deal_assessment" not in meta
    # 전체 확인 질문은 첫 쟁점의 확인 사항으로 붙는다
    assert any(c["what"] == "대금 지급일을 정했는가" for c in crs[0]["brief_checks"])


def test_failure_keeps_legacy_result():
    def boom(**kw):
        raise RuntimeError("timeout")

    legacy = [{"clause_id": "KR-1"}]
    meta: dict = {}
    out = CE.try_apply(clause_results=legacy, meta=meta, contract_text=CONTRACT, entity="", review_focus="",
                       answers=None, call=boom)
    assert out is legacy
    assert meta["counsel_engine"]["used"] is False and "timeout" in meta["counsel_engine"]["error"]


def test_engine_selection(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "COUNSEL_PROVIDER", "REVIEW_ENGINE"):
        monkeypatch.delenv(k, raising=False)
    assert CE.should_run()[0] is False
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    assert CE.pick_provider() == "openai" and CE.should_run()[0] is True
    monkeypatch.setenv("ANTHROPIC_API_KEY", "y")
    assert CE.pick_provider() == "anthropic"
    monkeypatch.setenv("COUNSEL_PROVIDER", "openai")
    assert CE.pick_provider() == "openai"
    monkeypatch.setenv("REVIEW_ENGINE", "legacy")
    assert CE.should_run()[0] is False


def test_pipeline_uses_counsel_result_when_enabled(monkeypatch):
    """build_clause_level_result(counsel_engine=True) 가 사내변호사 엔진 결과를 정본으로 쓰고 전달본까지 만든다."""
    from runtime.evaluation.score import _service
    from runtime.prototype import review as P
    from runtime.review.clause_level import build_clause_level_result

    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.delenv("REVIEW_ENGINE", raising=False)

    def fake(**kw):
        return {"output": _out([_issue("H", "을은 서포터즈 게시물에 광고 표시를 하지 않을 수 있다", "HIGH",
                                       title="광고 표시 누락 허용", problem="표시광고법상 시정명령·과징금을 받을 수 있음")],
                               [{"clause_path": p, "verdict": "확인", "note": ""} for p in ("제1조", "제2조", "제2조의2", "제3조")]),
                "usd": 0, "seconds": 0, "provider": "fake", "model": "m"}

    monkeypatch.setattr(P, "call_claude", fake)
    res = build_clause_level_result(
        service=_service(), entity="가나", contract_type="all", text=CONTRACT, filename="t.txt", answers={},
        review_focus=None, law_service=None, ai_provider=None, ai_model=None, ai_timeout_sec=None, ai_max_tokens=None,
        ai_temperature=None, counsel_engine=True)
    assert res.meta["counsel_engine"]["used"] is True
    assert [c["finding_id"] for c in res.clause_results] == ["H"]
    brief = res.meta.get("business_brief") or {}
    assert "error" not in brief
    assert "광고 표시 누락 허용" in str(res.meta.get("business_brief_sections"))


def test_pipeline_without_counsel_flag_is_unchanged(monkeypatch):
    from runtime.evaluation.score import _service
    from runtime.review.clause_level import build_clause_level_result

    monkeypatch.setenv("OPENAI_API_KEY", "x")
    res = build_clause_level_result(
        service=_service(), entity="가나", contract_type="all", text=CONTRACT, filename="t.txt", answers={},
        review_focus=None, law_service=None, ai_provider=None, ai_model=None, ai_timeout_sec=None, ai_max_tokens=None,
        ai_temperature=None)
    assert "counsel_engine" not in res.meta


# ── 기존 게이트 기준 수정 ─────────────────────────────────────────────────────

def test_loss_path_keeps_high_when_statutory_sanction_is_stated():
    cr = {"clause_id": "c1", "risk_tier": "HIGH", "is_counsel_agent": True,
          "our_company_risk": "광고주 표시 누락 시 시정명령·과징금을 받을 수 있음", "legal_business_reason": "매출액의 2% 이내 과징금"}
    vague = {"clause_id": "c2", "risk_tier": "HIGH", "is_counsel_agent": True,
             "our_company_risk": "연대책임 범위가 불명확하여 손해까지 부담할 우려", "legal_business_reason": "책임소재 불분명"}
    rep = LP.apply_loss_path_gate([cr, vague])
    assert cr["risk_tier"] == "HIGH"
    assert vague["risk_tier"] == "MEDIUM"
    assert [d["clause_id"] for d in rep["downgraded"]] == ["c2"]


def test_statutory_role_gloss_is_not_contamination():
    from types import SimpleNamespace

    ctx = SimpleNamespace(text="갑은 을에게 개인정보 처리를 맡긴다.")
    assert RI._labels_missing("갑(위탁자)은 을(수탁자)을 관리·감독한다.", ctx) == []
    assert RI._labels_missing("수탁자는 위탁자에게 보고한다.", ctx) == ["위탁자", "수탁자"]


def test_temperature_zero_is_allowed():
    from runtime.ai.config import _coerce_float, _coerce_temperature

    assert _coerce_temperature("0", 0.2) == 0.0
    assert _coerce_temperature("-1", 0.2) == 0.2
    assert _coerce_float("0", 60.0) == 60.0   # 시간 제한 등은 0 을 허용하지 않는다


def test_senior_challenge_pass_adds_only_new_grounded_issues(monkeypatch):
    monkeypatch.delenv("COUNSEL_SECOND_PASS", raising=False)
    sweep = [{"clause_path": p, "verdict": "유지", "note": ""} for p in ("제1조", "제2조", "제2조의2", "제3조")]
    first = _issue("I1", "갑은 을에게 용역대금 일천만 원을 지급한다", clause_path="제2조")
    calls = []

    def fake(**kw):
        calls.append(kw["review_focus"])
        if len(calls) == 1:
            return {"output": _out([first], sweep), "usd": 0, "seconds": 0}
        return {"output": _out([dict(first, id="X"),   # 이미 있는 쟁점(같은 조·같은 인용) — 다시 넣지 않는다
                                _issue("I1", "갑은 기한의 이익을 상실한다", clause_path="제2조의2", title="일방적 기한의 이익 상실"),
                                _issue("Z", "지어낸 인용 문장이 여기에 있습니다", clause_path="제3조")],
                               [{"clause_path": "제2조의2", "verdict": "수정", "note": ""}]), "usd": 0, "seconds": 0}

    run = CE.review(contract_text=CONTRACT, entity="가나", review_focus="", answers={}, call=fake)
    assert len(calls) == 2 and "[시니어 재검토 지시]" in calls[1] and "제2조의2" in calls[1]
    assert [c["finding_id"] for c in run["result"].clause_results] == ["I1", "R2"]   # 지어낸 인용(Z)은 원문 검증에서 빠진다
    assert run["coverage"]["senior_challenge"] == {"added": 2}


def test_network_drop_is_retryable_but_auth_error_is_not():
    from runtime.prototype.review import _is_network_drop

    try:
        try:
            raise ConnectionResetError(10054, "reset")
        except ConnectionResetError as inner:
            raise RuntimeError("stream read failed") from inner
    except RuntimeError as exc:
        assert _is_network_drop(exc) is True
    assert _is_network_drop(ValueError("invalid x-api-key")) is False


def test_first_stage_runs_only_first_review(monkeypatch):
    """데모 화면은 1차 결과를 먼저 보여 준다 — first 단계는 누락 보완·시니어 재검토를 부르지 않는다."""
    monkeypatch.delenv("COUNSEL_SECOND_PASS", raising=False)
    calls = []

    def fake(**kw):
        calls.append(kw["review_focus"])
        return {"output": _out([_issue("I1", "갑은 을에게 용역대금 일천만 원을 지급한다", clause_path="제2조")],
                               [{"clause_path": "제2조", "verdict": "수정", "note": ""}]), "usd": 0.1, "seconds": 1}

    with CE.stage("first"):
        run = CE.review(contract_text=CONTRACT, entity="가나", review_focus="", answers={}, call=fake)
    assert len(calls) == 1
    assert run["coverage"]["stage"] == "first" and run["coverage"]["followup"] is None
    assert CE.current_stage() == "full"          # 블록을 나오면 정본 단계로 돌아간다
    calls.clear()
    run = CE.review(contract_text=CONTRACT, entity="가나", review_focus="", answers={}, call=fake)
    assert len(calls) == 3 and run["coverage"]["stage"] == "full"   # 1차 + 누락 보완 + 시니어 재검토


def test_model_and_effort_env_override(monkeypatch):
    from runtime.prototype import review as P

    monkeypatch.delenv("AI_MODEL_REASONING", raising=False)
    monkeypatch.setenv("COUNSEL_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("COUNSEL_EFFORT", "medium")
    cfg = P.load_config("anthropic")
    assert cfg["model"] == "claude-sonnet-5-5" and cfg["effort"] == "medium"
    assert "claude-sonnet-5-5" in cfg["price_per_mtok"]
    monkeypatch.setenv("COUNSEL_EFFORT", "turbo")      # 모르는 값은 무시한다
    assert P.load_config("anthropic")["effort"] != "turbo"


def test_entity_criteria_selects_company_section(monkeypatch):
    """법무팀 법인별 기준문서 — 의뢰 법인의 절만 검토 요청에 붙인다(2026-12-04)."""
    from runtime.prototype import entity_criteria as EC
    from runtime.prototype import review as P

    assert EC.section_for("시디즈") == 5 and EC.section_for("Sidiz America") == 9
    assert EC.section_for("일룸(데스커)") == 6 and EC.section_for("Fursys Vietnam") == 8
    assert EC.section_for("퍼시스홀딩스") is None and EC.section_for("all") is None
    t = EC.criteria_text("시디즈")
    assert "공통 적용 원칙" in t and "금형" in t and "일룸 법률검토" not in t
    assert "해외 자회사 공통" in EC.criteria_text("Fursys Vietnam")
    assert "현주" not in (EC.SOURCE.read_text(encoding="utf-8"))   # 작성자 인명은 옮기지 않았다

    monkeypatch.delenv("COUNSEL_ENTITY_CRITERIA", raising=False)
    on = P.user_text(contract_text="본문", entity="바로스", review_focus="", answers={})
    assert "[회사 검토 기준" in on and "3PL" in on
    monkeypatch.setenv("COUNSEL_ENTITY_CRITERIA", "off")
    off = P.user_text(contract_text="본문", entity="바로스", review_focus="", answers={})
    assert "[회사 검토 기준" not in off
