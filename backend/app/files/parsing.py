"""Checks an upload and extracts its text.

Run as a separate program (python -m app.files.parsing PATH KIND) so that a broken
or hostile file cannot freeze or crash the worker.
"""
import io
import json
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.table import Table
from pypdf import PdfReader

MAX_PAGES = 50
MAX_CHARS = 500_000
MAX_UNZIPPED = 50 * 1024 * 1024
KINDS = ("pdf", "docx", "txt", "md")


class ParseError(Exception):
    """The message is shown to the user."""


def check_content(data: bytes, kind: str) -> bool:
    """Does the content really match the extension?"""
    if kind == "pdf":
        return data.startswith(b"%PDF-")
    if kind == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                return "word/document.xml" in archive.namelist()
        except zipfile.BadZipFile:
            return False
    try:
        return "\x00" not in data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False


def _pdf_pages(data: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ParseError("This PDF is password protected.")
    if len(reader.pages) > MAX_PAGES:
        raise ParseError(f"This PDF has more than {MAX_PAGES} pages.")
    return [page.extract_text() or "" for page in reader.pages]


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
            raise ParseError("This Word file is too large when unpacked.")
    document = Document(io.BytesIO(data))
    lines = [p.text for section in document.sections for p in section.header.paragraphs]
    for block in document.iter_inner_content():  # paragraphs and tables, in order
        if isinstance(block, Table):
            for row in block.rows:
                lines.append(" | ".join(dict.fromkeys(cell.text for cell in row.cells)))
        else:
            lines.append(block.text)
    return "\n".join(lines)


def extract(data: bytes, kind: str) -> list[str]:
    """Return the text of each page (formats without pages give one item)."""
    try:
        if kind == "pdf":
            pages = _pdf_pages(data)
        elif kind == "docx":
            pages = [_docx_text(data)]
        else:
            pages = [data.decode("utf-8-sig")]
    except ParseError:
        raise
    except Exception as exc:
        raise ParseError("The file is damaged or cannot be read.") from exc
    # PostgreSQL cannot store NUL characters.
    pages = [page.replace("\x00", "").strip() for page in pages]
    if not any(pages):
        raise ParseError("No selectable text found. Scanned images are not supported.")
    if sum(map(len, pages)) > MAX_CHARS:
        raise ParseError("The file contains too much text.")
    return pages


def main(path: str, kind: str) -> None:
    try:
        result = {"pages": extract(Path(path).read_bytes(), kind)}
    except ParseError as exc:
        result = {"error": str(exc)}
    print(json.dumps(result))  # ASCII only, so the Windows console encoding cannot break it


if __name__ == "__main__":
    main(*sys.argv[1:3])
