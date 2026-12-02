"""시제품 수정 문구 점검(2026-12-02): 우리 보호 약화 차단, 미합의 상업조건 숫자 → [ ]."""
from runtime.prototype.review import blank_new_terms, to_review
from runtime.review.direction_gate import check_weakening

OURS, THEIRS = ["갑"], ["을"]


def test_adding_cure_period_to_our_right_is_weakening():
    t = "갑은 을이 계약을 위반한 경우 즉시 이 계약을 해지할 수 있다."
    r = "갑은 을이 계약을 위반하고 30일의 시정기간이 경과한 후에도 시정하지 않은 경우 이 계약을 해지할 수 있다."
    assert [x["kind"] for x in check_weakening(t, r, ours=OURS, theirs=THEIRS)] == ["우리 권리에 요건 추가"]


def test_making_their_duty_mutual_is_weakening():
    t = "을은 자신의 귀책으로 갑에게 발생한 손해를 배상하여야 한다."
    r = "각 당사자는 자신의 귀책으로 상대방에게 발생한 손해를 배상하여야 한다."
    assert check_weakening(t, r, ours=OURS, theirs=THEIRS)


def test_deleting_our_right_is_weakening_and_strengthening_is_not():
    t = "갑은 납품물을 검수하여 불합격품의 수령을 거절할 수 있다."
    assert check_weakening(t, "갑은 납품물을 검수한다.", ours=OURS, theirs=THEIRS)
    s = "갑은 납품물을 검수하여 불합격품의 수령을 거절할 수 있고, 을은 이를 지체 없이 교체하여야 한다."
    assert not check_weakening(t, s, ours=OURS, theirs=THEIRS)


def test_new_commercial_numbers_become_blanks():
    src = "을은 납품일로부터 7일 이내에 대금을 청구한다. 지연 시 연 6%의 이자를 지급한다."
    out, n = blank_new_terms("을은 납품일로부터 7일 이내에 청구하고, 보증기간은 24개월, 지연이자는 연 12%로 한다.", src)
    assert n == 2 and "7일" in out and "24개월" not in out and "12%" not in out and out.count("[ ]") == 2


def test_to_review_strips_weakening_rewrite():
    text = "갑(이하 \"갑\")과 을(이하 \"을\")은 다음과 같이 계약한다.\n제5조 (해지) 갑은 을이 계약을 위반한 경우 즉시 이 계약을 해지할 수 있다."
    out = {"our_party": {"label": "갑"}, "counterparty_label": "을", "issues": [{
        "id": "P1", "clause_path": "제5조", "quote": "갑은 을이 계약을 위반한 경우 즉시 이 계약을 해지할 수 있다.",
        "missing_clause": False, "title": "해지", "risk": "LOW", "action_type": "권장수정",
        "current": "", "problem": "", "action": "",
        "rewrite": {"location": "제5조", "target_text": "갑은 을이 계약을 위반한 경우 즉시 이 계약을 해지할 수 있다.",
                    "replacement_text": "갑은 을이 계약을 위반하고 상당한 기간을 정한 최고 후에도 시정하지 않은 경우 이 계약을 해지할 수 있다."},
        "outside_actions": []}]}
    pr = to_review(out, contract_text=text)
    assert pr.clause_results[0]["redline_instruction"] is None
    assert any("불리한 방향" in d["why"] for d in pr.dropped)
