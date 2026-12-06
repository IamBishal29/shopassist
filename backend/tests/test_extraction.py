import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.services.extraction import ExtractionError, extract_text, normalize


def make_pdf(*pages: str) -> bytes:
    """A real PDF with one text line per page (empty string = a page with no text layer)."""
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        if text:
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode())
            page[NameObject("/Contents")] = writer._add_object(stream)
            page[NameObject("/Resources")] = DictionaryObject(
                {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
            )
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_extracts_utf8_text_and_markdown_with_bom_and_windows_newlines() -> None:
    data = "﻿# Returns\r\n\r\n\r\n\r\nWithin 30 days.   \r\nRefund in 5 days.".encode()

    assert extract_text("Policy.MD", data) == "# Returns\n\nWithin 30 days.\nRefund in 5 days."
    assert extract_text("faq.txt", "Où est ma commande ?".encode()) == "Où est ma commande ?"


def test_rejects_non_utf8_text() -> None:
    with pytest.raises(ExtractionError, match="UTF-8"):
        extract_text("faq.txt", "café".encode("cp1252"))


@pytest.mark.parametrize("name", ["policy.docx", "image.png", "noextension", "evil.pdf.exe"])
def test_rejects_unsupported_types(name: str) -> None:
    with pytest.raises(ExtractionError, match="unsupported file type"):
        extract_text(name, b"whatever")


def test_extracts_text_from_every_pdf_page() -> None:
    data = make_pdf("Returns are accepted within 30 days.", "Shipping takes 3 days.")

    text = extract_text("policy.pdf", data)

    assert "Returns are accepted within 30 days." in text
    assert "Shipping takes 3 days." in text
    assert "\n\n" in text  # page break becomes a paragraph break


def test_rejects_pdf_without_text_layer() -> None:
    with pytest.raises(ExtractionError, match="scanned PDFs"):
        extract_text("scan.pdf", make_pdf(""))


def test_rejects_fake_and_corrupted_pdfs() -> None:
    with pytest.raises(ExtractionError, match="not a PDF"):
        extract_text("policy.pdf", b"PK\x03\x04 actually a zip")
    with pytest.raises(ExtractionError, match="could not be read"):
        extract_text("policy.pdf", b"%PDF-1.7\n garbage without objects")


def test_rejects_empty_text_files() -> None:
    with pytest.raises(ExtractionError, match="no text found"):
        extract_text("empty.md", b"  \n\n \r\n")


def test_normalize_removes_nul_bytes() -> None:
    assert normalize("a\x00b") == "ab"
