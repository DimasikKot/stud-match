import pytest
from app.llm import (
    _clamp,
    _normalize_name,
    merge_skills,
    parse_skills,
)


def test_clamp_bounds_and_rounding():
    assert _clamp(0.5) == 0.5
    assert _clamp(2.0) == 1.0
    assert _clamp(-1.0) == 0.0
    assert _clamp(0.456) == 0.46


def test_normalize_name_lowercases_and_trims():
    assert _normalize_name("  Python   ML ") == "python ml"
    assert _normalize_name("A" * 100) == "a" * 64


def test_parse_skills_valid_dict_answer():
    answer = '{"python": {"value": 0.9, "confidence": 0.8}, "sql": 0.5}'
    skills = parse_skills(answer)
    assert skills["python"] == {"value": 0.9, "confidence": 0.8}
    assert skills["sql"] == {"value": 0.5, "confidence": 0.5}


def test_parse_skills_extracts_json_from_surrounding_text():
    answer = 'Вот ответ: {"python": 0.7} конец'
    skills = parse_skills(answer)
    assert skills["python"]["value"] == 0.7


def test_parse_skills_empty_object():
    assert parse_skills("{}") == {}


def test_parse_skills_no_json_raises():
    with pytest.raises(ValueError):
        parse_skills("просто текст без json")


def test_parse_skills_skips_invalid_items():
    answer = '{"good": 0.5, "bad": "x", "zero": 0, "neg": -1, "noconf": {"value": 0.3}}'
    skills = parse_skills(answer)
    assert "good" in skills
    assert "noconf" in skills
    assert "bad" not in skills
    assert "zero" not in skills
    assert "neg" not in skills


def test_parse_skills_clamps_values():
    answer = '{"a": 5, "b": {"value": -2, "confidence": 3}}'
    skills = parse_skills(answer)
    assert skills["a"]["value"] == 1.0
    assert "b" not in skills


def test_merge_skills_takes_max_value_and_avg_confidence():
    per_chunk = [
        {"python": {"value": 0.5, "confidence": 0.4}},
        {
            "python": {"value": 0.9, "confidence": 0.8},
            "sql": {"value": 0.3, "confidence": 0.6},
        },
    ]
    merged = merge_skills(per_chunk)
    assert merged["python"]["value"] == 0.9
    assert merged["python"]["confidence"] == 0.6
    assert merged["sql"]["value"] == 0.3


def test_merge_skills_empty():
    assert merge_skills([]) == {}
