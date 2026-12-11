from app.services.skill import _normalized_skill_name, _normalized_skills_set


def test_normalized_skill_name_positive():
    assert _normalized_skill_name("  python   dev  ") == "python"
    assert _normalized_skill_name("a" * 100) == "a" * 64
    assert _normalized_skill_name("python-developer") == "python developer"
    assert _normalized_skill_name("C++/Rust") == "C++ и Rust"
    assert _normalized_skill_name("Навык: Python") == "Python"
    assert _normalized_skill_name("использование фреймворка Django") == "Django"
    assert _normalized_skill_name("язык программирования Java") == "Java"
    assert _normalized_skill_name("r-язык программирования") == "r"
    assert _normalized_skill_name("r-язык") == "r"
    assert _normalized_skill_name("r-язык 2") == "r"
    assert _normalized_skill_name("r-язык 3") == "r"
    assert _normalized_skill_name("r-язык 3") == "r"
    assert _normalized_skill_name("c# .net") == "c# .net"
    assert (
        _normalized_skill_name("auto-testing")
        == _normalized_skill_name("auto_testing")
        == "auto testing"
    )


def test_normalized_skill_name_negative():
    assert _normalized_skill_name("") is None
    assert _normalized_skill_name("   ") is None
    assert _normalized_skill_name(123) is None
    assert _normalized_skill_name(None) is None
    assert _normalized_skill_name("Навык: dev") is None
    assert _normalized_skill_name("тестирование API") is None
    assert _normalized_skill_name("функция сортировки") is None
    assert _normalized_skill_name("лекция 1: введение") is None
    assert _normalized_skill_name("организация работы команды") is None
    assert _normalized_skill_name("bert_score_metrika_2") is None
    assert _normalized_skill_name("bert_score_metrika_5") is None
    assert _normalized_skill_name("bert-score--metrika  5") is None
    assert _normalized_skill_name("project documentation") is None
    assert _normalized_skill_name("project management") is None
    assert _normalized_skill_name("мониторинг серверов") is None
    assert _normalized_skill_name("security audit") is None


def test_normalized_skills_set():
    assert _normalized_skills_set(None) == {}
    assert _normalized_skills_set("python") == {}
    assert _normalized_skills_set({}) == {}
    assert _normalized_skills_set({"использование Python": 0.5}) == {"Python": 0.5}
    assert _normalized_skills_set({"python-dev": 0.4, "python": 0.9}) == {"python": 0.9}
    assert _normalized_skills_set({"тестирование API": 1.0}) == {}
    assert _normalized_skills_set({123: 0.5, "Java": 0.7}) == {"Java": 0.7}
    assert _normalized_skills_set({"Go": {"value": 0.8, "confidence": 0.5}}) == {
        "Go": {"value": 0.8, "confidence": 0.5}
    }
