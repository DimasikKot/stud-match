from app.services.skill import _normalized_skill_name


def test_normalized_skill_name_positive():
    assert _normalized_skill_name("  python   dev  ") == "python dev"
    assert _normalized_skill_name("a" * 100) == "a" * 64


def test_normalized_skill_name_negative():
    assert _normalized_skill_name("") is None
    assert _normalized_skill_name("   ") is None
    assert _normalized_skill_name(123) is None
    assert _normalized_skill_name(None) is None
