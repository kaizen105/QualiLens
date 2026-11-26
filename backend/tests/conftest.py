import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.main import app


def make_text_pdf_bytes(text: str) -> bytes:
    """Creates a valid in-memory PDF containing the given text wrapped within page bounds."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(72, 72, 520, 750), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_blank_pdf_bytes() -> bytes:
    """Creates a valid in-memory PDF with zero extractable text (simulating a scanned PDF)."""
    doc = pymupdf.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_encrypted_pdf_bytes(text: str = "Confidential complaint report") -> bytes:
    """Creates a password-protected in-memory PDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner-secret",
    )
    doc.close()
    return pdf_bytes


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
