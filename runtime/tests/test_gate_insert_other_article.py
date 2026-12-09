"""다른 조항 쟁점이 이 조항에 항을 신설해도 원래 항들이 '삭제'로 읽히지 않는다 (2026-12-09 실사례 회귀)."""
from runtime.review.verification_gate import build_maps

CLAUSES = [
    {"display_path": "제4조", "text": "을의 의무 ① 을은 자료를 제공한다. ③ 콘텐츠의 편집권은 전적으로 갑에게 있다."},
    {"display_path": "제5조", "text": "갑의 권리와 의무 ① 갑은 콘텐츠를 제작한다. ⑥ 다만 쿠폰의 발급은 을의 시스템에서 처리한다. ⑦ 갑은 결과 리포트를 을에게 제공한다."},
]


def _ins(path, loc, text):
    return {"display_path": path, "has_rewrite_change": True, "risk_tier": "MEDIUM", "original_text": "x",
            "redline_instruction": {"edit_type": "insert_after", "target_text": "", "edit_location": loc,
                                    "replacement_text": text}}


def test_insert_from_other_issue_appends_to_existing_article():
    crs = [_ins("제5조", "제5조 ⑦ 뒤에 ⑧을 신설", "⑧ 갑은 쿠폰 정보를 회원 채널에서만 안내한다."),
           _ins("제4조 ③", "제5조 ⑧ 뒤에 ⑨를 신설", "⑨ 갑은 집행 전 시안을 을에게 공유한다.")]
    orig, rev, owners = build_maps(CLAUSES, crs)
    assert rev["제5조"].startswith(orig["제5조"])
    assert "⑧" in rev["제5조"] and "⑨" in rev["제5조"]
    assert "결과 리포트" in rev["제5조"]
