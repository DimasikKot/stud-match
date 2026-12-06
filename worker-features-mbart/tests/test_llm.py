from app.llm import (
    _normalize_category,
    _normalize_tag,
    extract_chunk_categories_text,
    extract_tags,
)


def test_normalize_tag_strips_and_limits():
    assert _normalize_tag("  <Python>  ") == "Python"
    assert _normalize_tag("A" * 100) == "A" * 64
    assert _normalize_tag("///") == ""


def test_normalize_category_lowercases():
    assert _normalize_category("  Языки Программирования: ") == "языки программирования"


def test_extract_tags_from_json():
    tags = extract_tags('{"python": 1, "sql": 2}')
    assert "python" in tags
    assert "sql" in tags


def test_extract_tags_from_angle_brackets():
    tags = extract_tags("навыки: <python> <sql>")
    assert "python" in tags
    assert "sql" in tags


def test_extract_tags_from_bio_prefix():
    tags = extract_tags("B-python I-sql O-test")
    assert "python" in tags
    assert "sql" in tags
    assert "test" not in tags


def test_extract_tags_fallback_to_lines():
    tags = extract_tags("python\nsql")
    assert "python" in tags
    assert "sql" in tags


def test_extract_tags_empty():
    assert extract_tags("") == []
    assert extract_tags("   \n  ") == []


def test_extract_chunk_categories_from_json():
    text = '{"языки": ["python", "sql"], "инструменты": "docker"}'
    categories = extract_chunk_categories_text(text)
    assert categories["языки"] == ["python", "sql"]
    assert categories["инструменты"] == ["docker"]


def test_extract_chunk_categories_from_lines():
    text = "языки: python, sql\nинструменты: docker"
    categories = extract_chunk_categories_text(text)
    assert "python" in categories["языки"]
    assert "sql" in categories["языки"]
    assert "docker" in categories["инструменты"]


def test_extract_chunk_categories_plain_goes_to_default():
    categories = extract_chunk_categories_text("python sql")
    assert "прочее" in categories


def test_extract_chunk_categories_empty():
    assert extract_chunk_categories_text("") == {}
    assert extract_chunk_categories_text("  \n ") == {}


def test_extract_chunk_categories_dedupes_tags():
    text = "языки: python, Python, python"
    categories = extract_chunk_categories_text(text)
    assert categories["языки"].count("python") == 1
