"""임차인 쪽 임대차 검토 — 보증금 담보권(전세권·근저당권) 설정 조항이 수정의견에 빠지지 않는다(2026-12-08 지시).

"선순위 근저당이 없으면 임차인은 전세권 또는 근저당권을 설정할 수 있고 임대인은 협조한다" — 보증금이 수억 원인
상가 임대차에서 임차인이 기본으로 요구할 조항이다. 엔진이 빠뜨려도 신설 쟁점이 나가야 한다.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from runtime.review.checklists.lease_deposit_security import (
    ISSUE_ID, deposit_amount, deposit_article, deposit_security_issue, ensure_deposit_security)

LEASE = """상가 임대차계약서
임대인 주식회사 갑프라퍼티(이하 "임대인")와 임차인 주식회사 을(이하 "임차인")은 아래와 같이 임대차계약을 체결한다.
제1조[목적물] 임대인은 아래 건물을 임차인에게 임대하고, 임차인은 이를 임차하기로 한다.
제2조[임대차기간] 임대차기간은 2027년 02월 01일부터 2030년 01월 31일까지로 한다.
제3조[임대보증금]
(1)임차인은 아래와 같이 임대보증금을 임대차계약기간 동안 무이자로 예탁하기로 한다.
계약금 일금삼천이백만원정(\\32,000,000)
잔 금 일금이억팔천팔백만원정(\\288,000,000)
합 계 일금삼억이천만원정(\\320,000,000)
(2)임대인은 임대차 종료 후 목적물을 인도받음과 동시에 임대보증금을 임차인에게 반환한다.
제4조[임대료] 임차인은 임대인에게 매월 임대료를 지급한다.
"""

WITH_MORTGAGE = LEASE + "특약사항 제6조 임대인은 임차인이 요구할 경우 임대보증금의 120%에 해당하는 근저당권을 설정할 수 있도록 서류를 교부한다.\n"

TENANT = {"our_party": {"label": "임차인(주식회사 을)", "role": "상가 임차인"}, "counterparty_label": "임대인(주식회사 갑프라퍼티)",
          "issues": [{"id": "I-1", "title": "원상복구 범위 불명확", "action": "범위를 정한다", "rewrite": {}}]}
LANDLORD = {"our_party": {"label": "임대인(주식회사 갑프라퍼티)", "role": "건물 소유자"}, "counterparty_label": "임차인", "issues": []}


class DepositSecurityIssueTest(unittest.TestCase):
    def test_reads_deposit_article_and_total(self) -> None:
        self.assertEqual(deposit_article(LEASE), "제3조")
        self.assertEqual(deposit_amount(LEASE), 320_000_000)

    def test_tenant_without_security_clause_gets_new_clause(self) -> None:
        it = deposit_security_issue(TENANT, LEASE)
        self.assertIsNotNone(it)
        self.assertEqual(it["id"], ISSUE_ID)
        self.assertEqual(it["risk"], "HIGH")
        self.assertTrue(it["missing_clause"])
        new = it["rewrite"]["replacement_text"]
        for must in ("선순위 담보권이 없음", "전세권 또는", "근저당권", "임대인은", "협조한다"):
            self.assertIn(must, new)
        self.assertIn("3억 2,000만원", it["current"])
        self.assertIn("양보안:", it["action"])
        self.assertEqual(it["rewrite"]["location"], "제3조 끝에 항 신설")

    def test_not_for_landlord(self) -> None:
        self.assertIsNone(deposit_security_issue(LANDLORD, LEASE))

    def test_existing_security_clause_is_left_to_engine(self) -> None:
        self.assertIsNone(deposit_security_issue(TENANT, WITH_MORTGAGE))

    def test_engine_already_raised_it(self) -> None:
        out = {**TENANT, "issues": [{"id": "I-9", "title": "보증금 담보 없음", "action": "근저당권 설정 조항을 넣는다"}]}
        self.assertIsNone(deposit_security_issue(out, LEASE))

    def test_small_deposit_skipped(self) -> None:
        small = LEASE.replace("320,000,000", "30,000,000").replace("288,000,000", "28,000,000").replace("32,000,000", "2,000,000")
        self.assertIsNone(deposit_security_issue(TENANT, small))

    def test_not_a_lease(self) -> None:
        self.assertIsNone(deposit_security_issue(TENANT, "물품공급계약서\n제1조 공급자는 물품을 공급한다."))

    def test_survives_engine_conversion_with_rewrite(self) -> None:
        """엔진 출력 → 검토 결과 변환(인용·방향 검사)을 지나도 수정 문구가 살아 있어야 한다."""
        from runtime.prototype.review import to_review

        out = ensure_deposit_security(TENANT, LEASE)
        pr = to_review(out, contract_text=LEASE)
        cr = next(c for c in pr.clause_results if c["finding_id"] == ISSUE_ID)
        self.assertTrue(cr["has_rewrite_change"], pr.dropped)
        self.assertIn("전세권 또는", cr["suggested_rewrite"])
        self.assertEqual(cr["risk_tier"], "HIGH")
        self.assertTrue(cr["brief_checks"])

    def test_checklist_requires_it(self) -> None:
        md = (Path(__file__).resolve().parents[1] / "prototype" / "type_checklists.md").read_text(encoding="utf-8")
        self.assertIn("전세권 또는 근저당권", md)
        self.assertIn("임대인은 설정에 필요한 서류 교부 등 이에 협조한다", md)


if __name__ == "__main__":
    unittest.main()
