import unittest

from backend.review import extract_labels, parse_amount, review


EXAMPLE = """Invoice date: 2026-12-01
Invoice number: INV-1042
Subtotal: 1000.00
Tax: 180.00
Invoice total: 1180.00
"""


class ReviewTests(unittest.TestCase):
    def test_valid_invoice(self):
        result = review(extract_labels(EXAMPLE))
        self.assertEqual(result["status"], "Passed")
        self.assertEqual(result["expected_total"], "1180.00")
        self.assertEqual(result["difference"], "0.00")

    def test_wrong_total(self):
        result = review(extract_labels(EXAMPLE.replace("1180.00", "1280.00")))
        self.assertEqual(result["status"], "Needs review")
        self.assertEqual(result["difference"], "100.00")

    def test_absent_invoice_number(self):
        result = review(extract_labels(EXAMPLE.replace("Invoice number: INV-1042\n", "")))
        self.assertIn("Invoice number is missing or ambiguous.", result["issues"])

    def test_conflicting_totals_require_review(self):
        result = review(extract_labels(EXAMPLE + "Grand total: 1420.00\n"))
        self.assertIsNone(result["fields"]["total"])
        self.assertEqual(result["status"], "Needs review")

    def test_invalid_and_grouped_values(self):
        self.assertIsNone(parse_amount("1,20.00"))
        self.assertIsNone(parse_amount("NaN"))
        self.assertEqual(str(parse_amount("INR 1,20,000.50")), "120000.50")

    def test_fractional_amounts_use_exact_decimals(self):
        result = review(extract_labels(
            "Invoice No: INV-1\nIssue Date: today\nSubtotal: 0.10\nVAT: 0.20\nTotal: 0.30"
        ))
        self.assertEqual(result["status"], "Passed")
        self.assertEqual(result["expected_total"], "0.30")


if __name__ == "__main__":
    unittest.main()
