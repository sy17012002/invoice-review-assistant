import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app

SAMPLES = Path(__file__).resolve().parents[1] / "public" / "samples"


class InvoiceApiTests(unittest.TestCase):
    def test_pdf_samples(self):
        with TestClient(create_app("local")) as client:
            for filename, status, difference in (
                ("valid.pdf", "Passed", "0.00"),
                ("wrong-total.pdf", "Needs review", "100.00"),
                ("missing-number.pdf", "Needs review", "0.00"),
            ):
                with self.subTest(filename=filename):
                    response = client.post("/api/invoices/review", files={
                        "invoice": (filename, (SAMPLES / filename).read_bytes(), "application/pdf"),
                    })
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["status"], status)
                    self.assertEqual(response.json()["difference"], difference)
                    self.assertEqual(response.json()["workflow"]["extraction_attempts"], 1)
                    self.assertEqual(response.json()["workflow"]["disposition"],
                                     "checks_passed" if status == "Passed" else "manual_review_required")

    def test_rejects_non_pdf(self):
        with TestClient(create_app("local")) as client:
            response = client.post("/api/invoices/review", files={
                "invoice": ("fake.pdf", b"not a PDF", "application/pdf"),
            })
            self.assertEqual(response.status_code, 422)
