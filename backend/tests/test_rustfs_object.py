from urllib.parse import quote

from app.services import masking
from app.services.masking import mask_filename
from app.services.rustfs_object import (
    _content_disposition,
    _sanitize_json_value,
)


def test_content_disposition_utf8_encoding():
    header = _content_disposition("attachment", "работа.pdf")
    assert header.startswith("attachment; filename*=UTF-8''")
    assert "attachment" in header


def test_content_disposition_masks_filename(monkeypatch):
    monkeypatch.setattr(masking, "MASK_FILENAMES", True)
    header = _content_disposition("attachment", "Иванов Иван.pdf")
    assert quote(mask_filename("Иванов Иван.pdf")) in header
    assert quote("Иванов Иван.pdf") not in header


def test_content_disposition_returns_original_when_masking_disabled(monkeypatch):
    monkeypatch.setattr(masking, "MASK_FILENAMES", False)
    header = _content_disposition("attachment", "report.pdf")
    assert f"filename*=UTF-8''{quote('report.pdf')}" in header


def test_sanitize_json_value_strips_null_bytes():
    value = {"a": "x\x00y", "b": ["p\x00q", {"c": "z\x00"}], "d": 1}
    result = _sanitize_json_value(value)
    assert result == {"a": "xy", "b": ["pq", {"c": "z"}], "d": 1}
