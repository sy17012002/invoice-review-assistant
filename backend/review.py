"""Local invoice extraction and review rules."""
import re
from decimal import Decimal

FIELDS = {
    "invoice_number": "Invoice number",
    "invoice_date": "Invoice date",
    "subtotal": "Subtotal",
    "tax": "Tax",
    "total": "Invoice total",
}

LABELS = {
    "invoice_number": r"invoice\s*(?:number|no\.?|#|id)",
    "invoice_date": r"(?:invoice|issue)\s+date|date\s+issued",
    "subtotal": r"sub[ -]?total|net amount|amount before tax",
    "tax": r"(?:sales |total )?tax|(?:total )?gst|vat",
    "total": r"(?:invoice |grand )?total|total amount",
}

AMOUNT = re.compile(
    r"(?:(?:INR|USD|EUR|GBP|Rs\.?|[₹$€£])\s*)?"
    r"([+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})*,[0-9]{3})(?:\.[0-9]{1,2})?)\Z",
    re.IGNORECASE,
)


def extract_labels(text: str) -> dict[str, str | None]:
    fields = {}
    for field, label in LABELS.items():
        matches = re.findall(
            rf"^[ \t]*(?:{label})(?:[ \t]*[:=][ \t]*|[ \t]+)(\S[^\r\n]*)$",
            text,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        values = {item.strip() for item in matches if item.strip()}
        fields[field] = values.pop() if len(values) == 1 else None
    return fields


def parse_amount(raw: str | None) -> Decimal | None:
    match = AMOUNT.fullmatch(raw.strip()) if raw and len(raw) <= 32 else None
    if not match:
        return None
    amount = Decimal(match[1].replace(",", ""))
    return amount.quantize(Decimal("0.01")) if abs(amount) < Decimal("1e18") else None


def review(fields: dict[str, str | None]) -> dict:
    normalized = {field: (fields.get(field) or "").strip() or None for field in FIELDS}
    for field in ("invoice_number", "invoice_date"):
        value = normalized[field]
        if value and (len(value) > 120 or value.casefold() in {"n/a", "none", "null", "-", "missing"}):
            normalized[field] = None

    amounts = {field: parse_amount(normalized[field]) for field in ("subtotal", "tax", "total")}
    issues = []
    for field, label in FIELDS.items():
        if not normalized[field]:
            issues.append(f"{label} is missing or ambiguous.")
        elif field in amounts and amounts[field] is None:
            issues.append(f"{label} is not a supported decimal amount.")

    expected_total = difference = None
    subtotal, tax, printed_total = (amounts[field] for field in ("subtotal", "tax", "total"))
    if subtotal is not None and tax is not None:
        expected_total = subtotal + tax
        if printed_total is not None:
            difference = printed_total - expected_total
            if difference:
                issues.append(
                    f"Printed total {printed_total:.2f} differs from subtotal plus tax ({expected_total:.2f})."
                )

    return {
        "fields": {**normalized, **{field: str(amount) if amount is not None else None
                                     for field, amount in amounts.items()}},
        "status": "Needs review" if issues else "Passed",
        "expected_total": str(expected_total) if expected_total is not None else None,
        "difference": str(difference) if difference is not None else None,
        "issues": issues,
    }
