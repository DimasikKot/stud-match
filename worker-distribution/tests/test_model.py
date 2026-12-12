import math
import random

import pytest
from app.model import (
    _assign_teachers,
    _bound_project_teacher_ids,
    _candidate_sizes,
    _covered,
    _entity_vector,
    _h_error,
    _non_negative_int,
    _project_sizes,
    _skill_value,
    _teacher_project_error,
    _unbound_project_ids,
    model_version_for,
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
    assert _project_sizes(
        {"constraints_set": {"min_teachers": 1, "max_teachers": 2}}
    ) == (0, None)


def test_covered_takes_elementwise_max():
    vectors = [{"python": 0.4, "sql": 0.9}, {"python": 0.8}]
    attrs = ["python", "sql"]
    covered = _covered(vectors, attrs)
    assert covered == {"python": 0.8, "sql": 0.9}
    assert _covered([], attrs) == {"python": 0.0, "sql": 0.0}


def test_h_error_is_rmse():
    target = {"a": 1.0, "b": 0.0}
    covered = {"a": 0.5, "b": 0.5}
    assert _h_error(target, covered, ["a", "b"]) == pytest.approx(
        math.sqrt((0.25 + 0.25) / 2)
    )
    assert _h_error(target, target, ["a", "b"]) == 0.0
    assert _h_error(target, covered, []) == 0.0


def test_candidate_sizes_bounds():
    assert _candidate_sizes(0, None, 0) == []
    assert _candidate_sizes(2, 4, 10) == [2, 3, 4]
    assert _candidate_sizes(5, 3, 10) == [3]
    assert _candidate_sizes(1, None, 4) == [1, 2, 3, 4]
    sizes = _candidate_sizes(0, None, 50)
    assert len(sizes) <= 10
    assert sizes[0] == 0 and sizes[-1] == 50


def _student(sid, skills):
    return {"id": sid, "name": f"S{sid}", "skills_set": skills}


def _teacher(tid, skills=None):
    return {
        "id": tid,
        "name": f"T{tid}",
        "skills_set": skills or {},
    }


def _project(pid, skills, constraints=None, user_id=None, owner_name=None):
    project = {
        "id": pid,
        "name": f"P{pid}",
        "skills_set": skills,
        "constraints_set": constraints or {},
    }
    if user_id is not None:
        project["user_id"] = user_id
    if owner_name is not None:
        project["owner_name"] = owner_name
    return project


def _all_variants(result):
    return [
        variant
        for group in result
        for project in group["projects"]
        for variant in project["variants"]
    ]


def _variant_student_ids(variant):
    return [s["student_id"] for s in variant["students"]]


def test_run_distribution_empty_projects():
    assert run_distribution([], [], []) == []
    assert run_distribution([_student(1, {"a": 1})], [], []) == []


def test_run_distribution_groups_by_project_owner():
    students = [_student(1, {"python": 1.0})]
    projects = [
        _project(100, {"python": 1.0}, user_id=10, owner_name="Иванов"),
        _project(101, {"python": 0.5}, user_id=10, owner_name="Иванов"),
        _project(102, {"python": 0.5}, user_id=20, owner_name="Петров"),
    ]
    result = run_distribution(students, [], projects)
    assert [g["teacher_id"] for g in result] == [10, 20]
    assert result[0]["teacher_name"] == "Иванов"
    assert [p["project_id"] for p in result[0]["projects"]] == [100, 101]
    assert [p["project_id"] for p in result[1]["projects"]] == [102]


def test_run_distribution_teacher_name_fallback():
    projects = [_project(100, {"python": 1.0}, user_id=10)]
    teachers = [_teacher(10)]
    result = run_distribution([], teachers, projects)
    assert result[0]["teacher_name"] == "T10"


def test_run_distribution_returns_up_to_three_variants():
    students = [_student(i, {"python": 0.9 - i * 0.01}) for i in range(1, 6)]
    projects = [
        _project(
            100,
            {"python": 1.0},
            {"min_students": 2, "max_students": 3},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    assert 1 <= len(variants) <= 3
    errors = [v["error"] for v in variants]
    assert errors == sorted(errors)
    for variant in variants:
        assert 2 <= variant["size"] <= 3
        assert variant["size"] == len(variant["students"])


def test_run_distribution_best_variant_covers_target():
    students = [
        _student(1, {"python": 1.0, "sql": 0.1}),
        _student(2, {"python": 0.2, "sql": 1.0}),
        _student(3, {"python": 0.1, "sql": 0.1}),
    ]
    projects = [_project(100, {"python": 1.0, "sql": 1.0}, user_id=1)]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    best = variants[0]
    ids = _variant_student_ids(best)
    assert set(ids) == {1, 2}
    assert best["error"] == pytest.approx(0.0, abs=1e-4)


def test_run_distribution_respects_min_students():
    students = [_student(i, {"python": 0.5}) for i in range(1, 6)]
    projects = [_project(100, {"python": 1.0}, {"min_students": 3}, user_id=1)]
    result = run_distribution(students, [], projects)
    for variant in result[0]["projects"][0]["variants"]:
        assert variant["size"] >= 3


def test_run_distribution_respects_max_students():
    students = [_student(i, {"python": 0.9 - i * 0.01}) for i in range(1, 8)]
    projects = [_project(100, {"python": 1.0}, {"max_students": 2}, user_id=1)]
    result = run_distribution(students, [], projects)
    for variant in result[0]["projects"][0]["variants"]:
        assert variant["size"] <= 2


def test_run_distribution_ignores_teacher_constraints():
    students = [_student(i, {"python": 0.8}) for i in range(1, 4)]
    projects = [
        _project(
            100,
            {"python": 1.0},
            {"min_students": 1, "min_teachers": 5, "max_teachers": 9},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    assert len(result) == 1
    assert result[0]["teacher_id"] == 1
    assert result[0]["projects"][0]["variants"]


def test_run_distribution_students_do_not_repeat_across_projects_v4():
    students = [_student(1, {"python": 1.0}), _student(2, {"sql": 1.0})]
    projects = [
        _project(100, {"python": 1.0}, user_id=1),
        _project(101, {"sql": 1.0}, user_id=2),
    ]
    result = run_distribution(students, [], projects, {"algorithm": "matching-v4"})
    first_ids = {
        s["student_id"]
        for v in result[0]["projects"][0]["variants"]
        for s in v["students"]
    }
    second_ids = {
        s["student_id"]
        for v in result[1]["projects"][0]["variants"]
        for s in v["students"]
    }
    assert first_ids and second_ids
    assert first_ids.isdisjoint(second_ids)


def test_run_distribution_students_may_repeat_across_projects_v5():
    students = [_student(1, {"python": 1.0}), _student(2, {"sql": 1.0})]
    projects = [
        _project(100, {"python": 1.0}, user_id=1),
        _project(101, {"python": 1.0, "sql": 1.0}, user_id=2),
    ]
    result = run_distribution(students, [], projects, {"algorithm": "matching-v5"})
    first_ids = {
        s["student_id"]
        for v in result[0]["projects"][0]["variants"]
        for s in v["students"]
    }
    second_ids = {
        s["student_id"]
        for v in result[1]["projects"][0]["variants"]
        for s in v["students"]
    }
    assert 1 in first_ids
    assert 1 in second_ids or 2 in second_ids


def test_run_distribution_v5_gives_each_project_three_disjoint_variants():
    students = [_student(i, {"python": round(0.95 - i * 0.01, 2)}) for i in range(1, 7)]
    projects = [
        _project(100, {"python": 1.0}, {"min_students": 2}, user_id=1),
        _project(101, {"python": 1.0}, {"min_students": 2}, user_id=2),
    ]
    result = run_distribution(students, [], projects, {"algorithm": "matching-v5"})
    for group in result:
        for project in group["projects"]:
            variants = project["variants"]
            assert len(variants) == 3
            seen = set()
            for variant in variants:
                ids = set(_variant_student_ids(variant))
                assert ids.isdisjoint(seen)
                seen |= ids


def test_model_version_for_algorithm():
    assert model_version_for(None).startswith("matching-v6")
    assert model_version_for({}).startswith("matching-v6")
    assert model_version_for({"algorithm": "matching-v4"}).startswith("matching-v4")
    assert model_version_for({"algorithm": "matching-v5"}).startswith("matching-v5")
    assert model_version_for({"algorithm": "unknown"}).startswith("matching-v6")


def test_run_distribution_v6_unique_students_per_variant_slot():
    students = [
        _student(1, {"python": 1.0}),
        _student(2, {"python": 0.9}),
        _student(3, {"sql": 1.0}),
        _student(4, {"sql": 0.9}),
    ]
    projects = [
        _project(100, {"python": 1.0}, user_id=1),
        _project(101, {"python": 1.0}, user_id=2),
    ]
    result = run_distribution(students, [], projects, {"algorithm": "matching-v6"})
    projects_out = [group["projects"][0] for group in result]

    for slot in range(3):
        seen = set()
        for project in projects_out:
            if slot >= len(project["variants"]):
                continue
            ids = {s["student_id"] for s in project["variants"][slot]["students"]}
            assert ids.isdisjoint(seen)
            seen |= ids

    first_project = projects_out[0]["variants"]
    second_project = projects_out[1]["variants"]
    assert 1 in _variant_student_ids(first_project[0])
    assert 1 in _variant_student_ids(second_project[1])


def test_run_distribution_variants_within_project_are_disjoint():
    students = [_student(i, {"python": round(0.9 - i * 0.01, 2)}) for i in range(1, 9)]
    projects = [
        _project(
            100,
            {"python": 1.0},
            {"min_students": 1, "max_students": 2},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    assert len(variants) == 3
    seen = set()
    for variant in variants:
        ids = set(_variant_student_ids(variant))
        assert ids.isdisjoint(seen)
        seen |= ids


def test_run_distribution_later_variant_excludes_earlier_students():
    students = [
        _student(1, {"python": 1.0, "sql": 1.0}),
        _student(2, {"python": 0.9, "sql": 0.9}),
        _student(3, {"python": 0.1, "sql": 0.1}),
    ]
    projects = [
        _project(
            100,
            {"python": 1.0, "sql": 1.0},
            {"min_students": 2, "max_students": 2},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    assert variants
    first_ids = set(_variant_student_ids(variants[0]))
    for variant in variants[1:]:
        assert set(_variant_student_ids(variant)).isdisjoint(first_ids)


def test_run_distribution_student_skills_are_matched_to_project():
    students = [
        _student(1, {"python": 1.0, "sql": 0.5, "other": 0.9}),
    ]
    projects = [_project(100, {"python": 1.0, "sql": 1.0}, user_id=1)]
    result = run_distribution(students, [], projects)
    member = result[0]["projects"][0]["variants"][0]["students"][0]
    assert member["student_id"] == 1
    assert member["name"] == "S1"
    assert set(member["skills"]) == {"python", "sql"}
    assert member["skills"]["python"] == 1.0
    assert member["skills"]["sql"] == 0.5


def test_run_distribution_no_students_gives_empty_variants():
    projects = [_project(100, {"python": 1.0}, user_id=1)]
    result = run_distribution([], [], projects)
    assert result[0]["projects"][0]["variants"] == []


def test_run_distribution_variants_are_distinct():
    rng = random.Random(42)
    skills = ["a", "b", "c"]
    students = [
        _student(i + 1, {s: round(rng.random(), 2) for s in skills}) for i in range(8)
    ]
    projects = [
        _project(
            100,
            {s: round(rng.random(), 2) for s in skills},
            {"min_students": 2, "max_students": 3},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    seen = set()
    for variant in variants:
        key = tuple(sorted(_variant_student_ids(variant)))
        assert key not in seen
        seen.add(key)


def test_run_distribution_deterministic():
    rng = random.Random(7)
    skills = ["a", "b", "c", "d"]
    students = [
        _student(i + 1, {s: round(rng.random(), 2) for s in skills}) for i in range(12)
    ]
    projects = [
        _project(
            200 + p,
            {s: round(rng.random(), 2) for s in skills},
            {"min_students": 1, "max_students": 3},
            user_id=1 + p,
        )
        for p in range(3)
    ]
    first = run_distribution(students, [], projects)
    second = run_distribution(students, [], projects)
    assert first == second


def test_run_distribution_large_case_uses_heuristic():
    rng = random.Random(13)
    skills = [f"sk{j}" for j in range(6)]
    students = [
        _student(i + 1, {s: round(rng.random(), 2) for s in skills}) for i in range(40)
    ]
    projects = [
        _project(
            300,
            {s: round(rng.random(), 2) for s in skills},
            {"min_students": 3, "max_students": 6},
            user_id=1,
        )
    ]
    result = run_distribution(students, [], projects)
    variants = result[0]["projects"][0]["variants"]
    assert len(variants) == 3
    for variant in variants:
        assert 3 <= variant["size"] <= 6
    errors = [v["error"] for v in variants]
    assert errors == sorted(errors)


def test_unbound_project_ids_parses_settings():
    assert _unbound_project_ids(None) == set()
    assert _unbound_project_ids({}) == set()
    assert _unbound_project_ids({"unbound_project_ids": "x"}) == set()
    assert _unbound_project_ids(
        {"unbound_project_ids": [1, "2", 2.0, True, "a", -3]}
    ) == {1, 2}


def test_teacher_project_error_rmse():
    project = {"python": 1.0, "sql": 0.0}
    assert _teacher_project_error(project, {"python": 1.0, "sql": 0.0}) == 0.0
    assert _teacher_project_error(
        project, {"python": 0.0, "sql": 1.0}
    ) == pytest.approx(1.0)
    assert _teacher_project_error({}, {}) == 0.0


def _teacher_record(tid, skills):
    return {"id": tid, "name": f"T{tid}", "vector": _entity_vector(skills)}


def _project_record(pid, skills):
    return {"id": pid, "name": f"P{pid}", "vector": _entity_vector(skills)}


def test_assign_teachers_matches_by_skills():
    teachers = [
        _teacher_record(1, {"python": 1.0}),
        _teacher_record(2, {"sql": 1.0}),
    ]
    projects = [_project_record(10, {"sql": 1.0})]
    assignment = _assign_teachers(projects, teachers)
    assert assignment[10]["id"] == 2


def test_assign_teachers_balances_project_counts():
    teachers = [
        _teacher_record(1, {"a": 1.0}),
        _teacher_record(2, {"a": 0.9}),
        _teacher_record(3, {"a": 0.8}),
    ]
    projects = [_project_record(10 + i, {"a": 1.0}) for i in range(7)]
    assignment = _assign_teachers(projects, teachers)
    counts = {tid: 0 for tid in (1, 2, 3)}
    for record in assignment.values():
        counts[record["id"]] += 1
    assert sorted(counts.values()) == [1, 3, 3]
    assert all(record["id"] in counts for record in assignment.values())


def test_assign_teachers_empty_inputs():
    assert _assign_teachers([], [_teacher_record(1, {})]) == {}
    assert _assign_teachers([_project_record(1, {})], []) == {}


def test_run_distribution_unbound_project_gets_selected_teacher():
    students = [_student(1, {"python": 1.0})]
    teachers = [
        _teacher(10, {"python": 1.0}),
        _teacher(20, {"sql": 1.0}),
    ]
    projects = [
        _project(100, {"python": 1.0}, user_id=99, owner_name="Владелец"),
    ]
    result = run_distribution(
        students,
        teachers,
        projects,
        {"unbound_project_ids": [100]},
    )
    assert len(result) == 1
    assert result[0]["teacher_id"] == 10
    assert result[0]["teacher_name"] == "T10"
    assert result[0]["projects"][0]["project_id"] == 100


def test_run_distribution_bound_project_keeps_owner():
    students = [_student(1, {"python": 1.0})]
    teachers = [_teacher(10, {"python": 1.0}), _teacher(20, {"python": 1.0})]
    projects = [
        _project(100, {"python": 1.0}, user_id=99, owner_name="Владелец"),
    ]
    result = run_distribution(
        students, teachers, projects, {"unbound_project_ids": [999]}
    )
    assert result[0]["teacher_id"] == 99
    assert result[0]["teacher_name"] == "Владелец"


def test_run_distribution_unbound_without_teachers_keeps_owner():
    projects = [_project(100, {"python": 1.0}, user_id=99)]
    result = run_distribution([], [], projects, {"unbound_project_ids": [100]})
    assert result[0]["teacher_id"] == 99


def test_bound_project_teacher_ids_parses_settings():
    assert _bound_project_teacher_ids(None) == {}
    assert _bound_project_teacher_ids({}) == {}
    assert _bound_project_teacher_ids({"bound_project_teacher_ids": "x"}) == {}
    assert _bound_project_teacher_ids(
        {
            "bound_project_teacher_ids": {
                "1": 10,
                2: "20",
                "bad": 5,
                3: "x",
                True: 1,
                4: True,
                -1: 2,
            }
        }
    ) == {1: 10, 2: 20}


def test_run_distribution_bound_project_gets_pinned_teacher():
    students = [_student(1, {"python": 1.0})]
    teachers = [
        _teacher(10, {"python": 1.0}),
        _teacher(20, {"sql": 1.0}),
    ]
    projects = [
        _project(100, {"python": 1.0}, user_id=99, owner_name="Владелец"),
        _project(101, {"python": 0.5}, user_id=99, owner_name="Владелец"),
    ]
    result = run_distribution(
        students,
        teachers,
        projects,
        {"bound_project_teacher_ids": {100: 20}},
    )
    groups = {group["teacher_id"]: group for group in result}
    assert groups[20]["teacher_name"] == "T20"
    assert [p["project_id"] for p in groups[20]["projects"]] == [100]
    assert [p["project_id"] for p in groups[99]["projects"]] == [101]


def test_run_distribution_bound_overrides_unbound():
    teachers = [_teacher(10, {}), _teacher(20, {})]
    projects = [_project(100, {"python": 1.0}, user_id=99)]
    result = run_distribution(
        [],
        teachers,
        projects,
        {
            "unbound_project_ids": [100],
            "bound_project_teacher_ids": {100: 20},
        },
    )
    assert result[0]["teacher_id"] == 20


def test_run_distribution_bound_to_unselected_teacher_falls_back():
    teachers = [_teacher(10, {"python": 1.0})]
    projects = [_project(100, {"python": 1.0}, user_id=99)]
    result = run_distribution(
        [],
        teachers,
        projects,
        {
            "unbound_project_ids": [100],
            "bound_project_teacher_ids": {100: 77},
        },
    )
    assert result[0]["teacher_id"] == 10
