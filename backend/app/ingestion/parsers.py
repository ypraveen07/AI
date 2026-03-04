"""
Parse: extract plain text from uploaded files.

Why: Chunking and embedding need text. PDF/HTML have structure; we normalize to one string
so the rest of the pipeline is format-agnostic. Adding new types = add a branch here.
"""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader


def parse_file(content: bytes, filename: str) -> str:
    """
    Extract plain text from file content by extension.
    Supports .txt, .md, .pdf. Raises ValueError for unsupported types.
    """
    path = Path(filename)
    suffix = (path.suffix or "").lower()

    if suffix in (".txt", ".md", ".text", ""):
        return _decode_text(content)
    if suffix == ".pdf":
        return _parse_pdf(content)
    raise ValueError(f"Unsupported file type: {suffix or '(no extension)'}")


def _decode_text(content: bytes) -> str:
    """Decode bytes as UTF-8; replace bad bytes."""
    return content.decode("utf-8", errors="replace").strip()


def _parse_pdf(content: bytes) -> str:
    """Extract text from all pages of a PDF."""
    reader = PdfReader(io.BytesIO(content))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text.strip())
    return "\n\n".join(parts) if parts else ""
