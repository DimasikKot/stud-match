from types import SimpleNamespace

from app.core.db import FileStatus
from app.services.skill import _bounded_float, _skill_value
from app.services.student import _student_skills


def test_bounded_float_positive():
    assert _bounded_float(0.5) == 0.5
    assert _bounded_float(2) == 1.0
    assert _bounded_float(-1) == 0.0
    assert _bounded_float("0.25") == 0.25


def test_bounded_float_negative():
    assert _bounded_float(True) is None
    assert _bounded_float("abc") is None
    assert _bounded_float(None) is None
    assert _bounded_float(float("nan")) is None
    assert _bounded_float(float("inf")) is None
    assert _bounded_float([1]) is None


def test_skill_value_plain_number():
    assert _skill_value(0.8) == 0.8
    assert _skill_value(5) == 1.0


def test_skill_value_with_confidence():
    result = _skill_value({"value": 1.0, "confidence": 0.5})
    assert result == 0.25


def test_skill_value_negative_cases():
    assert _skill_value("abc") is None
    assert _skill_value(None) is None
    assert _skill_value({"value": "x", "confidence": 1}) is None
    assert _skill_value({"value": 1, "confidence": "bad"}) is None
    assert _skill_value(True) is None


def _make_student(files):
    return SimpleNamespace(files=files)


def _make_file(status, feature_set):
    return SimpleNamespace(
        rustfs_object=SimpleNamespace(id=1, status=status, feature_set=feature_set)
    )


def test_student_skills_collects_and_normalizes():
    student = _make_student(
        [
            _make_file(
                FileStatus.EXTRACTED,
                {"skills": {"  Python   Programming  ": 0.9}},
            ),
            _make_file(
                FileStatus.APPLIED,
                {"skills": [{"SQL": {"value": 1.0, "confidence": 0.5}}]},
            ),
        ]
    )
    skills = _student_skills(student)
    assert skills == {"Python Programming": 0.9, "SQL": 0.25}


def test_student_skills_skips_wrong_status():
    student = _make_student(
        [_make_file(FileStatus.NOT_EXTRACTED, {"skills": {"python": 1.0}})]
    )
    assert _student_skills(student) == {}


def test_student_skills_takes_max_value():
    student = _make_student(
        [
            _make_file(FileStatus.EXTRACTED, {"skills": {"python": 0.3}}),
            _make_file(FileStatus.EXTRACTED, {"skills": {"python": 0.7}}),
        ]
    )
    assert _student_skills(student)["python"] == 0.7


def test_student_skills_ignores_invalid_entries():
    student = _make_student(
        [
            _make_file(FileStatus.EXTRACTED, {"skills": {"": 1.0, 5: 1.0}}),
            _make_file(FileStatus.EXTRACTED, "not a dict"),
            _make_file(FileStatus.EXTRACTED, {"skills": [1, "x", None]}),
        ]
    )
    assert _student_skills(student) == {}
