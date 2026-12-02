from runtime.evaluation.deidentify import mask, name_variants, residual


def test_masks_numbers_and_contacts():
    src = ("연락처 010-1234-5678, 02-123-4567, 사업자등록번호 123-45-67890, 주민등록번호 900101-1234567, "
           "a.b@example.com, 입금 계좌: 국민은행 123456-01-234567")
    t, c = mask(src)
    for raw in ("010-1234-5678", "02-123-4567", "123-45-67890", "900101-1234567", "a.b@example.com", "123456-01-234567"):
        assert raw not in t
    assert not residual(t)
    assert c["account"] == 1


def test_masks_address_and_representative():
    src = "주소: 서울특별시 강남구 테헤란로 123, 5층\n대표이사: 홍길동\n대표이사 김철수 (인)"
    t, _ = mask(src)
    assert "테헤란로 123" not in t and "홍길동" not in t and "김철수" not in t


def test_masks_partial_and_english_addresses():
    src = "본점: 서울특별시 가나중앙로 105, 소재지 강서구 다라동 12-3, US office 4801 Wilshire Blvd, Suite 200, 1 North 2nd Ring Road, 역삼동 651-2"
    t, _ = mask(src)
    assert "Ring Road" not in t and "651-2" not in t and "가나중앙로 105" not in t and "다라동 12-3" not in t and "Wilshire" not in t


def test_counterparty_variants_and_keeps_dates():
    assert "가나다" in name_variants("(주)가나다")
    t, c = mask("주식회사 가나다(이하 '을')는 2026-12-01 까지 납품한다. 가나다는 …", counterparty_names=["주식회사 가나다"])
    assert "가나다" not in t and "2026-12-01" in t and c["counterparty"] >= 2


def test_plain_clause_numbers_untouched():
    t, _ = mask("제3조 제2항에 따라 1,000,000원을 30일 이내 지급한다.")
    assert t == "제3조 제2항에 따라 1,000,000원을 30일 이내 지급한다."


def test_placeholders_are_not_bracketed():
    t, _ = mask("대표이사: 홍길동, 010-1234-5678", counterparty_names=["가나"])
    assert "[" not in t
