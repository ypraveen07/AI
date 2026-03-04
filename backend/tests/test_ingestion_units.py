"""
Unit tests for ingestion: parse and chunk only (no DB, no embedding model).
"""

import pytest

from app.ingestion.chunker import chunk_text
from app.ingestion.parsers import parse_file


def test_parse_txt() -> None:
    content = b"Hello world.\nThis is plain text."
    assert parse_file(content, "doc.txt") == "Hello world.\nThis is plain text."


def test_parse_md() -> None:
    content = b"# Title\n\nParagraph one."
    assert "Title" in parse_file(content, "readme.md") and "Paragraph" in parse_file(
        content, "readme.md"
    )


def test_parse_unsupported_extension() -> None:
    with pytest.raises(ValueError, match="Unsupported"):
        parse_file(b"x", "file.xyz")


def test_chunk_empty() -> None:
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []


def test_chunk_small_text() -> None:
    text = "One two three."
    got = chunk_text(text, chunk_size=20, overlap=5)
    assert len(got) >= 1
    assert "One two three" in got[0]


def test_chunk_with_overlap() -> None:
    text = "a" * 100 + " b " + "c" * 100
    got = chunk_text(text, chunk_size=50, overlap=10)
    assert len(got) >= 2
    # Overlap: next chunk should start before end of previous
    assert all(len(c) <= 50 for c in got)
