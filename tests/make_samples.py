"""Build three small, selectable-text PDF fixtures using the standard library."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = {
    "valid.pdf": ("INV-1042", "1180.00"),
    "wrong-total.pdf": ("INV-1043", "1280.00"),
    "missing-number.pdf": (None, "1180.00"),
}


def pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(invoice_number, total):
    lines = [
        (30, 725, "INVOICE"),
        (12, 680, "Orchard Office Supplies"),
        (11, 648, "Sample document - values in INR"),
        (11, 610, "Invoice date: 2026-12-01"),
        (11, 536, "Subtotal: 1000.00"),
        (11, 507, "Tax: 180.00"),
        (13, 472, f"Invoice total: {total}"),
    ]
    if invoice_number:
        lines.append((11, 580, f"Invoice number: {invoice_number}"))
    lines.sort(key=lambda line: line[1], reverse=True)
    commands = "0.1 0.3 0.26 rg\n" + "".join(
        f"BT /F1 {size} Tf 72 {y} Td ({pdf_escape(text)}) Tj ET\n"
        for size, y, text in lines
    )
    stream = commands.encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream",
    ]
    result = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, item in enumerate(objects, start=1):
        offsets.append(len(result))
        result += f"{number} 0 obj\n".encode() + item + b"\nendobj\n"
    xref = len(result)
    result += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    result += f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return result


if __name__ == "__main__":
    destination = ROOT / "public" / "samples"
    destination.mkdir(parents=True, exist_ok=True)
    for name, (invoice_number, total) in SAMPLES.items():
        (destination / name).write_bytes(make_pdf(invoice_number, total))
