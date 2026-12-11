from app import task as task_module
from app.task import (
    _already_extracted,
    _result,
    merge_categories,
)


def test_already_extracted_positive():
    body = {
        "status": "extracted",
        "model_version": task_module.MODEL_VERSION,
    }
    assert _already_extracted(body) is True


def test_already_extracted_old_format():
    body = {
        "status": "extracted",
        "model_version": f"2026-01-01 10:00:00 {task_module.MODEL_VERSION}",
    }
    assert _already_extracted(body) is True


def test_already_extracted_negative():
    assert _already_extracted({"status": "queued"}) is False
    assert (
        _already_extracted(
            {"status": "extracted", "model_version": "2020-01-01 old-v0"}
        )
        is False
    )


def test_result_fields():
    payload = _result(1, "extracted", {"skills": {}})
    assert payload["rustfs_object_id"] == 1
    assert payload["status"] == "extracted"
    assert payload["model_version"] == task_module.MODEL_VERSION


def test_merge_categories_unions_tags():
    per_chunk = [
        {"языки": ["python"]},
        {"языки": ["sql", "Python"], "инструменты": ["docker"]},
    ]
    merged = merge_categories(per_chunk)
    assert merged["языки"] == ["python", "sql"]
    assert merged["инструменты"] == ["docker"]
