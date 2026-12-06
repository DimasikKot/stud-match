import io

import pytest
from app.extract import (
    SkippedFile,
    _normalize,
    extract_text,
    limit_chunks,
    split_chunks,
)
from docx import Document


def _docx_bytes(paragraphs):
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_extract_text_txt_positive():
    text = extract_text(".txt", "  привет   мир  ".encode())
    assert "привет" in text


def test_extract_text_md_positive():
    text = extract_text(".MD", b"# Title\n\ncontent")
    assert "Title" in text


def test_extract_text_docx_positive():
    content = _docx_bytes(["Первый абзац", "Второй абзац"])
    text = extract_text(".docx", content)
    assert "Первый абзац" in text
    assert "Второй абзац" in text


def test_extract_text_unsupported_extension():
    with pytest.raises(SkippedFile):
        extract_text(".exe", b"data")
    with pytest.raises(SkippedFile):
        extract_text("", b"data")


def test_extract_text_empty_content_skipped():
    with pytest.raises(SkippedFile):
        extract_text(".txt", b"")
    with pytest.raises(SkippedFile):
        extract_text(".txt", b"   \n\n  ")


def test_extract_text_corrupted_docx_skipped():
    with pytest.raises(SkippedFile):
        extract_text(".docx", b"not a docx")


def test_normalize_strips_nulls_and_collapses_spaces():
    assert _normalize("a\x00b   c\n\n\n d") == "ab c\n\n d"


def test_split_chunks_covers_text():
    text = "word " * 100
    chunks = split_chunks(text, size=100, overlap=10)
    assert len(chunks) > 1
    joined = " ".join(chunks)
    assert "word" in joined


def test_split_chunks_small_text_single_chunk():
    chunks = split_chunks("короткий текст", size=100, overlap=10)
    assert chunks == ["короткий текст"]


def test_split_chunks_empty_text():
    assert split_chunks("", size=10, overlap=2) == []
    assert split_chunks("   ", size=10, overlap=2) == []


def test_limit_chunks_under_limit_returns_all():
    chunks = ["a", "b", "c"]
    assert limit_chunks(chunks, 5) == chunks


def test_limit_chunks_over_limit_selects_subset():
    chunks = [str(i) for i in range(20)]
    result = limit_chunks(chunks, 5)
    assert len(result) == 5
    assert result[0] == "0"
    assert result[-1] == "19"


def test_limit_chunks_max_one():
    chunks = ["a", "b", "c"]
    assert limit_chunks(chunks, 1) == ["a"]
    assert limit_chunks(chunks, 0) == ["a"]
