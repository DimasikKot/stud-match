from app.services.project import normalize_constraints_set


def test_normalize_constraints_set_removes_teacher_keys():
    assert normalize_constraints_set(
        {
            "min_students": 2,
            "max_students": 5,
            "min_teachers": None,
            "max_teachers": None,
        }
    ) == {"min_students": 2, "max_students": 5}


def test_normalize_constraints_set_removes_teacher_values():
    assert normalize_constraints_set(
        {"min_teachers": 1, "max_teachers": 3, "min_students": 1}
    ) == {"min_students": 1}


def test_normalize_constraints_set_drops_none_values():
    assert normalize_constraints_set(
        {"min_students": None, "max_students": 4, "custom": None}
    ) == {"max_students": 4}


def test_normalize_constraints_set_invalid_input():
    assert normalize_constraints_set(None) == {}
    assert normalize_constraints_set("x") == {}
    assert normalize_constraints_set([]) == {}
