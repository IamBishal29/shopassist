"""Extract plain text from uploaded knowledge files (PDF, TXT, MD).

Fails loudly: a document that silently extracts to nothing would later look like
"the shop has no policy on that", which is worse than an upload error.
"""

import io
import logging
import re
from pathlib import PurePath

from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".txt", ".md"})


class ExtractionError(ValueError):
    """The file cannot be turned into text. The message is safe to show to the admin."""


def extract_text(filename: str, data: bytes) -> str:
    extension = PurePath(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ExtractionError(f"unsupported file type {extension or '(none)'}; allowed: {allowed}")
    raw = _extract_pdf(data) if extension == ".pdf" else _decode_text(data)
    text = normalize(raw)
    if not text:
        hint = (
            " (scanned PDFs without a text layer are not supported)" if extension == ".pdf" else ""
        )
        raise ExtractionError(f"no text found in {PurePath(filename).name}{hint}")
    return text


def _decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")  # -sig strips a BOM written by Windows editors
    except UnicodeDecodeError as exc:
        raise ExtractionError("text files must be UTF-8 encoded") from exc


def _extract_pdf(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise ExtractionError("file has a .pdf extension but is not a PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("password-protected PDFs are not supported")
        # Blank line between pages so a page break also counts as a paragraph break.
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        logger.warning("pdf extraction failed", extra={"error": type(exc).__name__})
        raise ExtractionError("the PDF could not be read (corrupted or unsupported)") from exc


_TRAILING_SPACE = re.compile(r"[ \t]+\n")
_MANY_BLANK_LINES = re.compile(r"\n{3,}")


def normalize(text: str) -> str:
    """Unify line endings, drop NULs, trim trailing spaces and collapse blank-line runs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = _TRAILING_SPACE.sub("\n", text)
    return _MANY_BLANK_LINES.sub("\n\n", text).strip()
