from app.services.rustfs_object import (
    _content_disposition,
    _sanitize_json_value,
)


def test_content_disposition_utf8_encoding():
    header = _content_disposition("attachment", "работа.pdf")
    assert header.startswith("attachment; filename*=UTF-8''")
    assert "attachment" in header


def test_sanitize_json_value_strips_null_bytes():
    value = {"a": "x\x00y", "b": ["p\x00q", {"c": "z\x00"}], "d": 1}
    result = _sanitize_json_value(value)
    assert result == {"a": "xy", "b": ["pq", {"c": "z"}], "d": 1}
