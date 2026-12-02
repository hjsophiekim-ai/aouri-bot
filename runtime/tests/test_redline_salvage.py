"""원문을 통째로 다시 쓴 수정안(2026-12-02): 보류해 검토의견서 전체를 막지 않고, 원문은 두고 새 문장만 항 신설로 살린다.
새 문장이 없으면 문구는 보류하되 쟁점은 확인 항목으로 전달한다(전체 보류 없음). (가상 계약 문안)"""
from runtime.review import redline_integrity as RI

TEXT = ("제2조 (계약의 내용)\n1. 본 계약은 ‘을’이 아래 업무를 수행하고 ‘갑’은 이에 대한 대가를 지불하는 것을 내용으로 한다.\n"
        "가. 가상 업무 하나의 대행\n나. 가상 업무 둘의 대행\n"
        "2. ‘갑’은 필요에 따라 ‘을’에게 건별 업무를 요청할 수 있다.\n"
        "제3조 (기간) 본 계약의 기간은 1년으로 한다.")
ORIG = ("1. 본 계약은 ‘을’이 아래 업무를 수행하고 ‘갑’은 이에 대한 대가를 지불하는 것을 내용으로 한다.\n"
        "가. 가상 업무 하나의 대행\n나. 가상 업무 둘의 대행\n2. ‘갑’은 필요에 따라 ‘을’에게 건별 업무를 요청할 수 있다.")


def _cr(new: str) -> dict:
    return {"clause_id": "c2", "finding_id": "f2", "display_path": "제2조", "clause_title": "계약의 내용",
            "rewrite_reason": "비용 청구는 사전 서면 합의된 항목으로 한정하고 정산 근거를 확보해야 한다.",
            "original_text": ORIG, "suggested_rewrite": new, "has_rewrite_change": True, "risk_tier": "HIGH",
            "redline_instruction": {"edit_type": "replace", "target_text": ORIG, "replacement_text": new,
                                    "edit_location": "제2조"}}


def _run(cr: dict) -> dict:
    RI.run(clause_results=[cr], clauses=[{"path": "제2조", "article_number": "2", "text": TEXT.split("제3조")[0]}],
           contract_text=TEXT, ours=["갑"], theirs=["을"])
    return cr


def test_rewrite_that_drops_existing_items_becomes_new_paragraph():
    new = ("1. 본 계약은 ‘을’이 아래 업무를 수행하고 ‘갑’은 이에 대한 대가를 지급하는 것을 내용으로 한다. "
           "단, 비용 부담은 사전에 양사가 서면 합의한 항목에 한정하며 항목별 정산 근거를 첨부하여야 한다.\n"
           "2. ‘갑’은 필요에 따라 ‘을’에게 건별 업무를 요청할 수 있다.")
    cr = _run(_cr(new))
    ri = cr["redline_instruction"]
    assert not ri.get("held"), ri.get("hold_reason")
    assert ri["edit_type"] == "insert_after" and ri["edit_location"] == "제2조 제3항 신설"
    assert ri["replacement_text"].startswith("3. 단, 비용 부담은")
    assert "가상 업무 하나" not in ri["replacement_text"]        # 원문(업무 목록)은 건드리지 않는다


def test_pure_paraphrase_is_held_but_marked_for_check_delivery():
    new = ("1. 본 계약은 ‘을’이 아래 업무를 수행하고 ‘갑’은 그 대가를 지급하는 것을 내용으로 한다.\n"
           "2. ‘갑’은 필요하면 ‘을’에게 건별 업무를 요청할 수 있다.")
    cr = _run(_cr(new))
    ri = cr["redline_instruction"]
    # 새 문장이 없으면 문구는 보류(원문 유지) — 검토의견서는 integrity_held 항목을 확인 항목으로 전달하고 전체를 막지 않는다
    assert ri.get("held") and cr.get("integrity_held") and not cr.get("has_rewrite_change")


def test_salvage_ignores_paraphrases():
    assert RI.salvage_additions("‘갑’은 대가를 지급한다.", "‘갑’은 대가를 지급하여야 한다.") == ""
    assert "상계" in RI.salvage_additions("‘갑’은 대가를 지급한다.", "‘갑’은 대가를 지급한다. ‘갑’은 확정된 채권으로 상계할 수 있다.")
