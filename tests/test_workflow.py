import unittest

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.workflow import build_graph, response_payload

VALID = {
    "invoice_number": "INV-1", "invoice_date": "2026-12-01",
    "subtotal": "1000.00", "tax": "180.00", "total": "1180.00",
}


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_pass_and_manual_routes(self):
        for total, disposition, node in (
            ("1180.00", "checks_passed", "checks_passed"),
            ("1280.00", "manual_review_required", "manual_review"),
        ):
            async def extract(_):
                return {**VALID, "total": total}
            state = await build_graph(extract).ainvoke({"text": "fake", "trace": []})
            self.assertEqual(state["disposition"], disposition)
            self.assertEqual(state["trace"], ["extract_attempt_1", "validate", node])

    async def test_retries_transient_failure(self):
        calls = 0
        async def extract(_):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise HTTPException(504, "timeout")
            return VALID
        state = await build_graph(extract).ainvoke({"text": "fake"})
        self.assertEqual(calls, 2)
        self.assertEqual(response_payload(state, "gemini")["workflow"]["extraction_attempts"], 2)
        self.assertEqual(state["disposition"], "checks_passed")

    async def test_retry_exhaustion_preserves_http_status(self):
        calls = 0
        async def extract(_):
            nonlocal calls
            calls += 1
            raise HTTPException(502, "unavailable")
        with self.assertRaises(HTTPException) as caught:
            await build_graph(extract).ainvoke({"text": "fake"})
        self.assertEqual(caught.exception.status_code, 502)
        self.assertEqual(calls, 2)

    async def test_rate_limit_not_retried(self):
        calls = 0
        async def extract(_):
            nonlocal calls
            calls += 1
            raise HTTPException(429, "rate limit")
        with self.assertRaises(HTTPException) as caught:
            await build_graph(extract).ainvoke({"text": "fake"})
        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(calls, 1)

    async def test_manual_never_extracts(self):
        async def extract(_):
            self.fail("manual revalidation called extraction")
        state = await build_graph(extract).ainvoke({
            "manual": True, "fields": VALID, "trace": ["human_transcription"]
        })
        self.assertEqual(state["trace"], ["human_transcription", "validate", "checks_passed"])


class RevalidationApiTests(unittest.TestCase):
    def test_manual_recheck_labels_provenance(self):
        with TestClient(create_app("local")) as client:
            payload = client.post("/api/invoices/revalidate", json=VALID)
            self.assertEqual(payload.status_code, 200)
            self.assertEqual(payload.json()["mode"], "manual")
            self.assertEqual(payload.json()["workflow"]["extraction_attempts"], 0)
            self.assertEqual(payload.json()["status"], "Passed")

    def test_manual_recheck_does_not_approve_inconsistent_total(self):
        with TestClient(create_app("local")) as client:
            payload = client.post("/api/invoices/revalidate", json={**VALID, "total": "1280"})
            self.assertEqual(payload.status_code, 200)
            self.assertEqual(payload.json()["status"], "Needs review")
            self.assertEqual(payload.json()["difference"], "100.00")

    def test_rejects_oversized_manual_field(self):
        with TestClient(create_app("local")) as client:
            payload = client.post("/api/invoices/revalidate", json={**VALID, "total": "1"*33})
            self.assertEqual(payload.status_code, 422)
