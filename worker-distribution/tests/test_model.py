import pytest
from app.model import (
    _entity_vector,
    _error,
    _greedy_group,
    _non_negative_int,
    _project_sizes,
    _record,
    _resolve_conflicts,
    _skill_value,
    run_distribution,
)


def test_skill_value_positive():
    assert _skill_value(0.7) == 0.7
    assert _skill_value({"value": 0.9}) == 0.9
    assert _skill_value(10) == 1.0
    assert _skill_value(-5) == 0.0


def test_skill_value_negative():
    assert _skill_value("abc") is None
    assert _skill_value(None) is None
    assert _skill_value(True) is None
    assert _skill_value(float("nan")) is None
    assert _skill_value({"other": 1}) is None


def test_entity_vector_normalizes_names_and_filters():
    vector = _entity_vector(
        {"  Python   ML ": 0.8, "zero": 0, "bad": "x", 5: 1, "  ": 0.5}
    )
    assert vector == {"Python ML": 0.8}
    assert _entity_vector(None) == {}
    assert _entity_vector([1, 2]) == {}


def test_non_negative_int():
    assert _non_negative_int(3) == 3
    assert _non_negative_int("4") == 4
    assert _non_negative_int(-1) is None
    assert _non_negative_int(True) is None
    assert _non_negative_int("x") is None
    assert _non_negative_int(None) is None


def test_project_sizes_defaults_and_values():
    assert _project_sizes({}) == (0, None)
    assert _project_sizes({"constraints_set": "x"}) == (0, None)
    assert _project_sizes(
        {"constraints_set": {"min_students": 2, "max_students": 5}}
    ) == (2, 5)
    assert _project_sizes(
        {"constraints_set": {"min_students": -1, "max_students": "bad"}}
    ) == (0, None)
    assert _project_sizes({"constraints_set": {"min_students": 2}}) == (2, None)
    assert _project_sizes({"constraints_set": {"max_students": -5}}) == (0, None)


def test_error_zero_when_covered():
    target = {"python": 0.5}
    members = [{"python": 0.8}]
    assert _error(target, members) == 0.0


def test_error_counts_uncovered():
    target = {"python": 0.8, "sql": 0.5}
    members = [{"python": 0.4}]
    assert _error(target, members) == pytest.approx(0.9)


def test_greedy_group_respects_min_size():
    target = {"python": 1.0}
    records = [
        _record({"id": 1, "name": "a", "skills_set": {"python": 0.5}}),
        _record({"id": 2, "name": "b", "skills_set": {"python": 0.9}}),
    ]
    group, error = _greedy_group(target, records, [], min_size=2)
    assert len(group) == 2
    assert error == pytest.approx(0.1)


def test_greedy_group_respects_max_size():
    target = {"python": 1.0, "sql": 1.0}
    records = [
        _record({"id": 1, "name": "a", "skills_set": {"python": 1.0}}),
        _record({"id": 2, "name": "b", "skills_set": {"sql": 1.0}}),
        _record({"id": 3, "name": "c", "skills_set": {"python": 0.5}}),
    ]
    group, _ = _greedy_group(target, records, [], max_size=1)
    assert len(group) == 1


def _student(sid, skills):
    return {"id": sid, "name": f"S{sid}", "skills_set": skills}


def _project(pid, skills, constraints=None):
    return {
        "id": pid,
        "name": f"P{pid}",
        "skills_set": skills,
        "constraints_set": constraints or {},
    }


def _teacher(tid, skills):
    return {"id": tid, "name": f"T{tid}", "skills_set": skills}


def test_run_distribution_assigns_students_to_projects():
    students = [
        _student(1, {"python": 1.0}),
        _student(2, {"sql": 1.0}),
        _student(3, {"python": 0.5, "sql": 0.5}),
    ]
    teachers = [_teacher(10, {"python": 1.0}), _teacher(11, {"sql": 1.0})]
    projects = [
        _project(100, {"python": 1.0}),
        _project(101, {"sql": 1.0}),
    ]
    result = run_distribution(students, teachers, projects)
    assert result["students_total"] == 3
    assert result["students_assigned"] == 2
    assert len(result["projects"]) == 2
    assigned_ids = {s["student_id"] for p in result["projects"] for s in p["students"]}
    assert assigned_ids == {1, 2}
    assert result["unassigned_students"] == [{"student_id": 3, "name": "S3"}]


def test_run_distribution_respects_min_students():
    students = [_student(i, {"python": 0.5}) for i in range(1, 6)]
    projects = [_project(100, {"python": 1.0}, {"min_students": 3})]
    result = run_distribution(students, [], projects)
    project = result["projects"][0]
    assert len(project["students"]) == 3
    assert project["teacher_id"] is None


def test_run_distribution_respects_max_students():
    students = [_student(i, {"python": 0.9 - i * 0.01}) for i in range(1, 8)]
    projects = [_project(100, {"python": 1.0}, {"max_students": 2})]
    result = run_distribution(students, [], projects)
    assert len(result["projects"][0]["students"]) <= 2


def test_run_distribution_empty_inputs():
    result = run_distribution([], [], [])
    assert result["projects"] == []
    assert result["students_total"] == 0
    assert result["max_error"] == 0.0


def test_run_distribution_no_matching_skills_leaves_unassigned():
    students = [_student(1, {"python": 1.0})]
    projects = [_project(100, {"cooking": 1.0})]
    result = run_distribution(students, [], projects)
    project = result["projects"][0]
    assert project["error"] > 0


def test_resolve_conflicts_removes_duplicates():
    targets = [{"python": 1.0}, {"python": 1.0}]
    shared = {"id": 1, "name": "a", "vector": {"python": 1.0}}
    groups = [[shared, {"id": 2, "name": "b", "vector": {"python": 0.5}}], [shared]]
    _resolve_conflicts(targets, groups)
    all_ids = [r["id"] for g in groups for r in g]
    assert all_ids.count(1) == 1


def test_run_distribution_picks_best_teacher():
    students = [_student(1, {"python": 1.0})]
    teachers = [
        _teacher(10, {"python": 0.1}),
        _teacher(11, {"python": 0.9}),
    ]
    projects = [_project(100, {"python": 1.0})]
    result = run_distribution(students, teachers, projects)
    assert result["projects"][0]["teacher_id"] == 11
