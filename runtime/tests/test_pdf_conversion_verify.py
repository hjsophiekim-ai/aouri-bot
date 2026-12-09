"""PDF 변환본 대조 — 조항 제목 정규화 차이로 '확인 못한 조항'이 쏟아지던 오탐 회귀 방지 (2026-12-09)."""
from runtime.review.source_docx import build_docx_from_text, verify_conversion

TEXT = (
    "용역위탁계약서\n"
    "갑과 을은 다음과 같이 계약을 체결한다.\n"
    "제 1조 (목적) 본 계약은 “갑”이 운영하는 서비스의 콘텐츠 제작을 “을”에게 위탁하는 데 필요한 사항을 정한다.\n"
    "제 2조 (계약기간) 계약기간은 계약 체결일로부터 1년으로 하며, 당사자 합의로 연장할 수 있다.\n"
)
CLAUSES = [
    {"display_path": "제1조", "text": "목적 본 계약은 “갑”이 운영하는 서비스의 콘텐츠 제작을 “을”에게 위탁하는 데 필요한 사항을 정한다."},
    {"display_path": "제2조", "text": "계약기간 계약기간은 계약 체결일로부터 1년으로 하며, 당사자 합의로 연장할 수 있다."},
]


def test_normalized_heading_is_not_reported_missing():
    v = verify_conversion(build_docx_from_text(TEXT), CLAUSES)
    assert v["clauses_checked"] == 2
    assert v["missing"] == [] and v["ok"]


def test_really_missing_clause_still_reported():
    text = TEXT.split("제 2조")[0]
    v = verify_conversion(build_docx_from_text(text), CLAUSES)
    assert v["missing"] == ["제2조"] and not v["ok"]
