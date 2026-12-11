import math
import random
from itertools import product

import pytest

from app.model import (
    _covered,
    _entity_vector,
    _h_error,
    _non_negative_int,
    _normalize_settings,
    _project_limits,
    _project_sizes,
    _s1_stats,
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


def test_project_limits_defaults_and_values():
    assert _project_limits({}) == (0, None, 1, 1)
    assert _project_limits({"constraints_set": "x"}) == (0, None, 1, 1)
    assert _project_limits(
        {
            "constraints_set": {
                "min_students": 1,
                "max_students": 4,
                "min_teachers": 0,
                "max_teachers": 2,
            }
        }
    ) == (1, 4, 0, 2)
    assert _project_limits(
        {"constraints_set": {"min_teachers": "bad", "max_teachers": -1}}
    ) == (0, None, 1, 1)


def test_normalize_settings_defaults():
    cfg = _normalize_settings(None)
    assert cfg == {
        "cover_all_students": False,
        "cover_all_teachers": False,
        "noise_scale": 0.1,
        "seed": None,
        "max_projects_per_teacher": 1,
    }


def test_normalize_settings_values():
    cfg = _normalize_settings(
        {
            "cover_all_students": True,
            "cover_all_teachers": 1,
            "noise_scale": 0.3,
            "seed": "7",
            "max_projects_per_teacher": 2,
        }
    )
    assert cfg["cover_all_students"] is True
    assert cfg["cover_all_teachers"] is False
    assert cfg["noise_scale"] == 0.3
    assert cfg["seed"] == 7
    assert cfg["max_projects_per_teacher"] == 2


def test_normalize_settings_invalid_falls_back():
    cfg = _normalize_settings(
        {
            "noise_scale": 5,
            "seed": "abc",
            "max_projects_per_teacher": 0,
        }
    )
    assert cfg["noise_scale"] == 0.1
    assert cfg["seed"] is None
    assert cfg["max_projects_per_teacher"] == 1
    cfg = _normalize_settings({"noise_scale": "bad"})
    assert cfg["noise_scale"] == 0.1


def _pool_record(index, role, vector):
    return {
        "_i": index,
        "id": index,
        "name": f"{role}{index}",
        "role": role,
        "pvec": vector,
    }


def test_covered_takes_elementwise_max():
    pool = [
        _pool_record(0, "student", {"python": 0.4, "sql": 0.9}),
        _pool_record(1, "teacher", {"python": 0.8}),
    ]
    attrs = ["python", "sql"]
    covered = _covered(pool, [0, 1], attrs)
    assert covered == {"python": 0.8, "sql": 0.9}
    assert _covered(pool, [], attrs) == {"python": 0.0, "sql": 0.0}


def test_h_error_is_rmse():
    target = {"a": 1.0, "b": 0.0}
    covered = {"a": 0.5, "b": 0.5}
    assert _h_error(target, covered, ["a", "b"]) == pytest.approx(
        math.sqrt((0.25 + 0.25) / 2)
    )
    assert _h_error(target, target, ["a", "b"]) == 0.0


def test_s1_stats_signed_sum_and_weighted():
    target = {"a": 0.5, "b": 1.0}
    covered = {"a": 1.0, "b": 0.0}
    total, weighted = _s1_stats(target, covered, ["a", "b"])
    assert total == pytest.approx(-0.5)
    assert weighted == pytest.approx(-0.75)


def _student(sid, skills):
    return {"id": sid, "name": f"S{sid}", "skills_set": skills}


def _teacher(tid, skills):
    return {"id": tid, "name": f"T{tid}", "skills_set": skills}


def _project(pid, skills, constraints=None):
    return {
        "id": pid,
        "name": f"P{pid}",
        "skills_set": skills,
        "constraints_set": constraints or {},
    }


def _brute_vector(entity):
    return {
        key: float(value)
        for key, value in (entity.get("skills_set") or {}).items()
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 < float(value) <= 1
    }


def _brute_attrs(projects):
    return sorted({key for project in projects for key in _brute_vector(project)})


def _brute_target(project, attrs):
    vector = _brute_vector(project)
    return {key: vector.get(key, 0.0) for key in attrs}


def _brute_covered(vectors, attrs):
    covered = {key: 0.0 for key in attrs}
    for vector in vectors:
        for key in attrs:
            covered[key] = max(covered[key], vector.get(key, 0.0))
    return covered


def _brute_h(target, covered, attrs):
    if not attrs:
        return 0.0
    return math.sqrt(
        sum((covered[key] - target[key]) ** 2 for key in attrs) / len(attrs)
    )


def _brute_counts(members, roles):
    return (
        sum(1 for i in members if roles[i] == "student"),
        sum(1 for i in members if roles[i] == "teacher"),
    )


def _brute_multi_best(executors, projects):
    """Независимый полный перебор для сценариев 2 и 3.

    executors: список (role, vector). Возвращает минимальный ключ
    (H, отсортированные ошибки, сумма ошибок) и разбиение."""
    K = len(projects)
    attrs = _brute_attrs(projects)
    targets = [_brute_target(p, attrs) for p in projects]
    roles = [role for role, _ in executors]
    vectors = [vector for _, vector in executors]
    limits = []
    for project in projects:
        constraints = project.get("constraints_set") or {}
        limits.append(
            (
                int(constraints.get("min_students") or 0),
                constraints.get("max_students"),
                int(constraints.get("min_teachers", 1)),
                int(constraints.get("max_teachers", 1)),
            )
        )
    best = None
    for assign in product(range(K + 1), repeat=len(executors)):
        groups = [[] for _ in range(K)]
        for i, p in enumerate(assign):
            if p < K:
                groups[p].append(i)
        ok = True
        for p in range(K):
            s, t = _brute_counts(groups[p], roles)
            min_s, max_s, min_t, max_t = limits[p]
            if s < min_s or t < min_t or t > max_t:
                ok = False
                break
            if max_s is not None and s > max_s:
                ok = False
                break
        if not ok:
            continue
        errors = [
            _brute_h(
                targets[p],
                _brute_covered([vectors[i] for i in groups[p]], attrs),
                attrs,
            )
            for p in range(K)
        ]
        key = (max(errors), tuple(sorted(errors, reverse=True)), sum(errors))
        if best is None or key < best[0]:
            best = (key, groups)
    return best


def _random_case(rng, n_exec, K, n_projects_attrs=3):
    skills = [f"sk{j}" for j in range(n_projects_attrs)]
    executors = []
    students, teachers, projects = [], [], []
    for i in range(n_exec):
        if i % 3 == 2:
            entity = _teacher(100 + i, {s: round(rng.random(), 2) for s in skills})
            teachers.append(entity)
            executors.append(("teacher", _brute_vector(entity)))
        else:
            entity = _student(i + 1, {s: round(rng.random(), 2) for s in skills})
            students.append(entity)
            executors.append(("student", _brute_vector(entity)))
    for p in range(K):
        projects.append(
            _project(
                200 + p,
                {s: round(rng.random(), 2) for s in skills},
            )
        )
    return students, teachers, projects, executors


def test_run_distribution_case2_matches_brute_force():
    rng = random.Random(7)
    for _ in range(10):
        students, teachers, projects, executors = _random_case(rng, n_exec=6, K=2)
        result = run_distribution(students, teachers, projects)
        best = _brute_multi_best(executors, projects)
        assert result["case"] == 2
        assert result["max_error"] == pytest.approx(best[0][0], abs=1e-4)
        project_errors = sorted(p["error"] for p in result["projects"])
        assert project_errors == pytest.approx(sorted(best[0][1]), abs=1e-4)


def test_run_distribution_case1_matches_brute_force():
    rng = random.Random(11)
    skills = ["a", "b", "c"]
    for _ in range(10):
        students = [
            _student(i + 1, {s: round(rng.random(), 2) for s in skills})
            for i in range(4)
        ]
        teachers = [
            _teacher(50 + i, {s: round(rng.random(), 2) for s in skills})
            for i in range(2)
        ]
        projects = [_project(300, {s: round(rng.random(), 2) for s in skills})]
        attrs = _brute_attrs(projects)
        target = _brute_target(projects[0], attrs)
        executors = [("student", _brute_vector(s)) for s in students] + [
            ("teacher", _brute_vector(t)) for t in teachers
        ]
        roles = [r for r, _ in executors]
        vectors = [v for _, v in executors]
        best = None
        for mask in range(1 << len(executors)):
            members = [i for i in range(len(executors)) if mask >> i & 1]
            _s, t = _brute_counts(members, roles)
            if t < 1 or t > 1:
                continue
            covered = _brute_covered([vectors[i] for i in members], attrs)
            total, weighted = _s1_stats(target, covered, attrs)
            key = (total, -weighted, -len(members))
            if best is None or key > best[0]:
                best = (key, members)
        result = run_distribution(students, teachers, projects)
        assert result["case"] == 1
        chosen = {
            s["student_id"] for p in result["projects"] for s in p["students"]
        } | {t["teacher_id"] for p in result["projects"] for t in p["teachers"]}
        all_entities = students + teachers
        expected_ids = {all_entities[i]["id"] for i in best[1]}
        assert len(chosen) == len(expected_ids)
        project = result["projects"][0]
        assert project["sum_d"] == pytest.approx(best[0][0], abs=1e-4)
        assert project["weighted_sum"] == pytest.approx(-best[0][1], abs=1e-4)


def test_run_distribution_groups_are_disjoint():
    rng = random.Random(3)
    students, teachers, projects, _ = _random_case(rng, n_exec=9, K=3)
    projects[0]["constraints_set"] = {"min_students": 1, "max_students": 3}
    projects[1]["constraints_set"] = {"min_teachers": 1, "max_teachers": 1}
    result = run_distribution(students, teachers, projects)
    student_ids = [s["student_id"] for p in result["projects"] for s in p["students"]]
    assert len(student_ids) == len(set(student_ids))
    for project in result["projects"]:
        assert len(project["students"]) <= 3
        assert len(project["teachers"]) <= 1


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


def test_run_distribution_teacher_limits():
    students = [_student(1, {"python": 1.0})]
    teachers = [
        _teacher(10, {"python": 0.9}),
        _teacher(11, {"python": 0.8}),
    ]
    projects = [
        _project(100, {"python": 1.0}),
        _project(101, {"python": 1.0}),
    ]
    result = run_distribution(students, teachers, projects)
    teacher_counts = [len(p["teachers"]) for p in result["projects"]]
    assert sum(teacher_counts) == 2
    assert all(count <= 1 for count in teacher_counts)


def test_run_distribution_teacher_shortage_warns():
    students = [_student(i, {"python": 0.5}) for i in range(1, 4)]
    teachers = [_teacher(10, {"python": 0.9})]
    projects = [
        _project(100, {"python": 1.0}),
        _project(101, {"python": 1.0}),
        _project(102, {"python": 1.0}),
    ]
    result = run_distribution(students, teachers, projects)
    assert result["teachers_assigned"] == 1
    assert any("преподавател" in w.lower() for w in result["warnings"])


def test_run_distribution_empty_inputs():
    result = run_distribution([], [], [])
    assert result["projects"] == []
    assert result["students_total"] == 0
    assert result["max_error"] == 0.0
    assert result["case"] is None
    result = run_distribution([], [], [_project(1, {"python": 1.0})])
    assert result["projects"][0]["students"] == []
    assert result["max_error"] > 0


def test_run_distribution_case3_covers_flagged_role():
    students = [
        _student(1, {"python": 1.0}),
        _student(2, {"python": 0.1}),
        _student(3, {"sql": 1.0}),
    ]
    teachers = [_teacher(10, {"python": 0.9})]
    projects = [
        _project(100, {"python": 1.0}),
        _project(101, {"sql": 1.0}),
    ]
    base = run_distribution(students, teachers, projects)
    covered = run_distribution(
        students,
        teachers,
        projects,
        {"cover_all_students": True, "seed": 5},
    )
    assert covered["case"] == 3
    assert covered["students_assigned"] == covered["students_total"] == 3
    assert covered["max_error_noisy"] is not None
    assert covered["seed"] == 5
    assert base["students_assigned"] <= covered["students_assigned"]


def test_run_distribution_case3_deterministic_with_seed():
    rng = random.Random(21)
    students, teachers, projects, _ = _random_case(rng, n_exec=7, K=2)
    settings = {"cover_all_students": True, "cover_all_teachers": True, "seed": 9}
    first = run_distribution(students, teachers, projects, settings)
    second = run_distribution(students, teachers, projects, settings)
    assert first == second


def test_run_distribution_case3_invalid_settings_no_crash():
    students = [_student(1, {"python": 1.0})]
    teachers = [_teacher(10, {"python": 0.9})]
    projects = [_project(100, {"python": 1.0}), _project(101, {"sql": 1.0})]
    result = run_distribution(
        students,
        teachers,
        projects,
        {"cover_all_students": "yes", "noise_scale": 99, "seed": object()},
    )
    assert result["case"] == 2
    assert result["noise_scale"] == 0.1
    assert result["seed"] is None


def test_run_distribution_max_projects_per_teacher():
    students = [_student(i, {"python": 0.5}) for i in range(1, 4)]
    teachers = [_teacher(10, {"python": 0.9})]
    projects = [
        _project(100, {"python": 1.0}),
        _project(101, {"python": 1.0}),
    ]
    result = run_distribution(
        students, teachers, projects, {"max_projects_per_teacher": 2}
    )
    teacher_projects = [
        p["project_id"]
        for p in result["projects"]
        if any(t["teacher_id"] == 10 for t in p["teachers"])
    ]
    assert len(teacher_projects) == 2


def _brute_greedy_multi(executors, projects):
    """Простое жадное назначение без локального поиска для сценария 2."""
    K = len(projects)
    attrs = _brute_attrs(projects)
    targets = [_brute_target(p, attrs) for p in projects]
    roles = [role for role, _ in executors]
    vectors = [vector for _, vector in executors]
    limits = []
    for project in projects:
        constraints = project.get("constraints_set") or {}
        limits.append(
            (
                int(constraints.get("min_students") or 0),
                constraints.get("max_students"),
                int(constraints.get("min_teachers", 1)),
                int(constraints.get("max_teachers", 1)),
            )
        )
    groups = [[] for _ in range(K)]
    for i, vector in enumerate(vectors):
        best_p = K
        best_key = None
        for p in range(K + 1):
            trial = [list(g) for g in groups]
            if p < K:
                trial[p].append(i)
            ok = True
            for q in range(K):
                s, t = _brute_counts(trial[q], roles)
                _, max_s, _, max_t = limits[q]
                if t > max_t or (max_s is not None and s > max_s):
                    ok = False
                    break
            if not ok:
                continue
            errors = [
                _brute_h(
                    targets[q],
                    _brute_covered([vectors[j] for j in trial[q]], attrs),
                    attrs,
                )
                for q in range(K)
            ]
            key = (max(errors), sum(errors))
            if best_key is None or key < best_key:
                best_key = key
                best_p = p
        if best_p < K:
            groups[best_p].append(i)
    errors = [
        _brute_h(
            targets[p],
            _brute_covered([vectors[i] for i in groups[p]], attrs),
            attrs,
        )
        for p in range(K)
    ]
    return max(errors) if errors else 0.0


def test_run_distribution_case2_heuristic_not_worse_than_greedy():
    rng = random.Random(31)
    students, teachers, projects, executors = _random_case(rng, n_exec=14, K=3)
    for project in projects:
        project["constraints_set"] = {"min_teachers": 0, "max_teachers": 1}
    result = run_distribution(students, teachers, projects)
    assert result["solver"] == "heuristic"
    greedy_h = _brute_greedy_multi(executors, projects)
    assert result["max_error"] <= greedy_h + 1e-4
    student_ids = [s["student_id"] for p in result["projects"] for s in p["students"]]
    assert len(student_ids) == len(set(student_ids))


def test_run_distribution_case1_heuristic_respects_limits():
    rng = random.Random(5)
    skills = ["a", "b", "c", "d"]
    students = [
        _student(i + 1, {s: round(rng.random(), 2) for s in skills}) for i in range(20)
    ]
    teachers = [
        _teacher(50 + i, {s: round(rng.random(), 2) for s in skills}) for i in range(8)
    ]
    projects = [
        _project(
            300,
            {s: round(rng.random(), 2) for s in skills},
            {"max_students": 8, "max_teachers": 3},
        )
    ]
    result = run_distribution(students, teachers, projects)
    assert result["case"] == 1
    assert result["solver"] == "heuristic"
    project = result["projects"][0]
    assert len(project["students"]) <= 8
    assert len(project["teachers"]) <= 3
    assert project["sum_d"] is not None
    assert project["weighted_sum"] is not None


def test_run_distribution_result_contract_fields():
    students = [_student(1, {"python": 1.0})]
    teachers = [_teacher(10, {"python": 0.9})]
    projects = [_project(100, {"python": 1.0})]
    result = run_distribution(students, teachers, projects)
    for key in (
        "case",
        "solver",
        "seed",
        "noise_scale",
        "attributes",
        "projects",
        "unassigned_students",
        "unassigned_teachers",
        "students_total",
        "students_assigned",
        "teachers_total",
        "teachers_assigned",
        "max_error",
        "max_error_noisy",
        "warnings",
    ):
        assert key in result
    project = result["projects"][0]
    assert project["teacher_id"] == 10
    assert project["teacher_name"] == "T10"
    assert project["teachers"] == [{"teacher_id": 10, "name": "T10"}]
    assert project["sum_d"] is not None
    assert project["weighted_sum"] is not None
