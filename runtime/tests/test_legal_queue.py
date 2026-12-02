"""법무 승인 대기열·쟁점 피드백(2026-12-02) — 임시 DB 로 돌린다(운영 DB 를 건드리지 않는다)."""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from runtime.review import legal_queue as lq

SECTIONS = [["1. 검토 결론", [["k", "판단: 조건부 진행 가능"], ["m", "요청 1. 표시광고법상 문제되는지 표시광고법."]]],
            ["3. 쟁점별 요약 (위험도순)", [["h", "쟁점 1 [HIGH · 필수수정] 대금 지급 (제2조)"], ["k", "조치: 기한을 줄입니다."],
                                         ["d", json.dumps([["=", "대금은 "], ["-", "30일"], ["+", "20일"]], ensure_ascii=False)]]]]


def _meta(sections=SECTIONS, blocked=True):
    return {"business_brief_sections": sections, "business_brief": {"title": "계약 검토 결과", "verdict": "조건부 진행 가능"},
            "business_brief_delivery": {"blocked": blocked, "reasons": ["[출력 품질 게이트] 질문 미답변 — 요청 1: …"],
                                        "quality_gate": {"violations": [{"category": "질문 미답변"}]}}}


class _TmpDb(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "t.db"

    def tearDown(self) -> None:
        self.tmp.cleanup()


class QueueTest(_TmpDb):
    def test_only_blocked_briefs_are_queued(self) -> None:
        self.assertIsNone(lq.sync("s0", _meta(blocked=False), db_path=self.db))
        q = lq.sync("s1", _meta(), filename="a.docx", entity="우리", db_path=self.db)
        self.assertEqual(q["status"], lq.PENDING)
        self.assertTrue(q["reasons"][0].startswith("[출력 품질 게이트]"))
        self.assertEqual([x["session_id"] for x in lq.list_queue(db_path=self.db)], ["s1"])

    def test_approval_with_edits_is_served_only_for_same_brief(self) -> None:
        q = lq.sync("s1", _meta(), db_path=self.db)
        edited = json.loads(json.dumps(SECTIONS))
        edited[0][1][1][1] = "요청 1. 표시광고법상 추천·보증 표시 의무가 있습니다 — 쟁점 1 참고."
        lq.decide("s1", status=lq.APPROVED, reviewer="법무 담당", sections=edited, expected_fingerprint=q["brief_fingerprint"],
                  db_path=self.db)
        self.assertEqual(lq.approved_sections("s1", _meta(), db_path=self.db), edited)
        # 다시 검토해 전달본이 바뀌면 승인은 무효 — 다시 대기
        changed = json.loads(json.dumps(SECTIONS))
        changed[1][1][1][1] = "조치: 기한을 15일로 줄입니다."
        self.assertIsNone(lq.approved_sections("s1", _meta(changed), db_path=self.db))
        q2 = lq.sync("s1", _meta(changed), db_path=self.db)
        self.assertEqual(q2["status"], lq.PENDING)
        self.assertIsNone(q2["approved_sections"])
        # 법무가 보던 판이 바뀌었으면 승인 거절
        with self.assertRaises(RuntimeError):
            lq.decide("s1", status=lq.APPROVED, reviewer="법무 담당", expected_fingerprint=q["brief_fingerprint"],
                      db_path=self.db)

    def test_reject_and_validation(self) -> None:
        lq.sync("s1", _meta(), db_path=self.db)
        with self.assertRaises(ValueError):
            lq.decide("s1", status=lq.APPROVED, reviewer="", db_path=self.db)
        with self.assertRaises(ValueError):
            lq.decide("s1", status=lq.APPROVED, reviewer="x", sections=[["제목", [["zz", "줄"]]]], db_path=self.db)
        with self.assertRaises(KeyError):
            lq.decide("nope", status=lq.REJECTED, reviewer="x", db_path=self.db)
        r = lq.decide("s1", status=lq.REJECTED, reviewer="x", note="근거 부족", db_path=self.db)
        self.assertEqual(r["status"], lq.REJECTED)
        self.assertIsNone(lq.approved_sections("s1", _meta(), db_path=self.db))

    def test_feedback(self) -> None:
        lq.add_feedback("s1", item_no="쟁점 1 [HIGH · 필수수정] 대금 지급", verdict="incorrect", comment="등급 과다",
                        reviewer="법무", db_path=self.db)
        with self.assertRaises(ValueError):
            lq.add_feedback("s1", item_no="쟁점 1", verdict="maybe", db_path=self.db)
        rows = lq.list_feedback("s1", db_path=self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["verdict"], "incorrect")


class BriefFromSectionsTest(unittest.TestCase):
    def test_docx_and_pdf_render_approved_sections(self) -> None:
        import io
        import zipfile

        from runtime.review.business_brief import build_business_brief_docx, build_business_brief_pdf

        docx = build_business_brief_docx(None, sections=SECTIONS, title="계약 검토 결과")
        xml = zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode("utf-8")
        self.assertIn("대금 지급", xml)
        self.assertIn("20일", xml)
        self.assertTrue(build_business_brief_pdf(None, sections=SECTIONS, title="t").startswith(b"%PDF"))


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.patch = mock.patch("runtime.db.sqlite.DB_PATH", Path(cls.tmp.name) / "srv.db")
        cls.patch.start()
        from runtime.api.server import build_httpd
        from runtime.rules.loader import RuleLoader
        from runtime.services.query_service import RuleQueryService

        cls.httpd = build_httpd("127.0.0.1", 0, RuleQueryService(RuleLoader()))
        cls.port = cls.httpd.server_port
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.patch.stop()
        cls.tmp.cleanup()

    def _get(self, path: str):
        with urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
            return r.status, r.read()

    def _post(self, path: str, body: dict):
        req = Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(req) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code, json.loads(e.read())

    def test_page_list_decide_feedback(self) -> None:
        st, html = self._get("/admin/legal-queue")
        self.assertEqual(st, 200)
        self.assertIn("법무 승인 대기열", html.decode("utf-8"))
        q = lq.sync("sx", _meta(), filename="계약.docx")
        st, body = self._get("/api/legal_queue?status=pending")
        self.assertIn("sx", [i["session_id"] for i in json.loads(body)["items"]])
        st, out = self._post("/api/legal_queue/sx/decision", {"status": "approved", "reviewer": "법무",
                                                              "brief_fingerprint": q["brief_fingerprint"], "sections": SECTIONS})
        self.assertEqual(st, 200, out)
        self.assertEqual(out["status"], "approved")
        st, out = self._post("/api/legal_queue/sx/decision", {"status": "approved", "reviewer": ""})
        self.assertEqual(st, 400)
        st, out = self._post("/api/feedback", {"session_id": "sx", "item_no": "쟁점 1", "verdict": "correct", "reviewer": "법무"})
        self.assertEqual(st, 200, out)
        st, out = self._post("/api/feedback", {"session_id": "sx", "item_no": "쟁점 1", "verdict": "x"})
        self.assertEqual(st, 400)
        st, body = self._get("/api/legal_queue/sx")
        self.assertEqual(len(json.loads(body)["feedback"]), 1)


if __name__ == "__main__":
    unittest.main()
