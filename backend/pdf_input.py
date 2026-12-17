from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PAGES = 5
MAX_TEXT = 25_000


def read_invoice(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise ValueError("Choose a valid PDF invoice.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("This PDF is password-protected. Upload an unlocked copy.")
        if len(reader.pages) > MAX_PAGES:
            raise ValueError(f"Choose a PDF with no more than {MAX_PAGES} pages.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except (PyPdfError, RecursionError, OverflowError, TypeError, KeyError) as exc:
        raise ValueError("The PDF could not be read. Try a fresh export.") from exc

    if not text:
        raise ValueError("This PDF has no selectable text. Upload a text-based invoice.")
    if len(text) > MAX_TEXT:
        raise ValueError("This PDF contains too much text. Upload only the invoice pages.")
    return text
