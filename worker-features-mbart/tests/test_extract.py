import io

import pytest
from app.extract import (
    SkippedFile,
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


def test_extract_text_docx_positive():
    content = _docx_bytes(["Первый абзац", "Второй абзац"])
    text = extract_text(".docx", content)
    assert "Первый абзац" in text
    assert "Второй абзац" in text


def test_extract_text_txt_not_supported():
    with pytest.raises(SkippedFile):
        extract_text(".txt", b"text")


def test_extract_text_unsupported_extension():
    with pytest.raises(SkippedFile):
        extract_text(".exe", b"data")
    with pytest.raises(SkippedFile):
        extract_text("", b"data")


def test_extract_text_empty_docx_skipped():
    content = _docx_bytes(["   "])
    with pytest.raises(SkippedFile):
        extract_text(".docx", content)


def test_split_chunks_covers_text():
    text = "word " * 100
    chunks = split_chunks(text, size=100, overlap=10)
    assert len(chunks) > 1


def test_split_chunks_small_text():
    assert split_chunks("короткий текст", size=100, overlap=10) == ["короткий текст"]


def test_split_chunks_empty():
    assert split_chunks("", size=10, overlap=2) == []


def test_limit_chunks_under_limit():
    chunks = ["a", "b"]
    assert limit_chunks(chunks, 5) == chunks


def test_limit_chunks_over_limit():
    chunks = [str(i) for i in range(20)]
    result = limit_chunks(chunks, 5)
    assert len(result) == 5
    assert result[0] == "0"
    assert result[-1] == "19"
