"""Модель распределения студентов по проектам.

Для каждого проекта независимо подбираются до трёх вариантов состава
студентов: лучший по покрытию целевого вектора навыков, затем
следующие по качеству. Студенты могут повторяться в разных проектах
и вариантах. Преподаватель определяется владельцем проекта и может
вести несколько проектов.

Качество варианта оценивается среднеквадратичным отклонением группового
вектора покрытия от целевого вектора проекта. При равной ошибке
предпочитается вариант с меньшим числом студентов.
"""

import bisect
import math
from itertools import combinations

MODEL_VERSION = "matching-v3 варианты студентов"

_EPS = 1e-12
_MAX_PASSES = 200
_MAX_EVALS = 100_000
_EXACT_MAX_LEAVES = 250_000
_MAX_VARIANTS = 3
_MAX_SIZES = 10
_TOP_PER_SIZE = 3


def _skill_value(raw) -> float | None:
    if isinstance(raw, dict):
        raw = raw.get("value")
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return min(1.0, max(0.0, value))


def _entity_vector(skills_set) -> dict[str, float]:
    vector: dict[str, float] = {}
    if not isinstance(skills_set, dict):
        return vector
    for raw_name, raw_skill in skills_set.items():
        if not isinstance(raw_name, str):
            continue
        name = " ".join(raw_name.split())[:64]
        value = _skill_value(raw_skill)
        if name and value is not None and value > 0:
            vector[name] = value
    return vector


def _record(entity: dict) -> dict:
    return {
        "id": entity["id"],
        "name": entity.get("name") or "",
        "vector": _entity_vector(entity.get("skills_set")),
    }


def _non_negative_int(value) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def _project_sizes(project: dict) -> tuple[int, int | None]:
    constraints = project.get("constraints_set")
    if not isinstance(constraints, dict):
        return 0, None
    min_size = _non_negative_int(constraints.get("min_students"))
    max_size = _non_negative_int(constraints.get("max_students"))
    return (min_size or 0), max_size


def _covered(vectors: list[dict], attrs: list[str]) -> dict[str, float]:
    covered = {key: 0.0 for key in attrs}
    for vector in vectors:
        for key in attrs:
            value = vector.get(key, 0.0)
            if value > covered[key]:
                covered[key] = value
    return covered


def _h_error(target: dict, covered: dict, attrs: list[str]) -> float:
    if not attrs:
        return 0.0
    total = sum((covered[key] - target[key]) ** 2 for key in attrs)
    return math.sqrt(total / len(attrs))


def _subset_error(combo, pvecs: list[dict], target: dict, attrs: list[str]) -> float:
    covered = _covered([pvecs[i] for i in combo], attrs)
    return _h_error(target, covered, attrs)


def _push_top(top: list, item: tuple, k: int) -> None:
    if len(top) >= k and item >= top[-1]:
        return
    bisect.insort(top, item)
    if len(top) > k:
        top.pop()


def _exact_candidates(
    pvecs: list[dict],
    size: int,
    target: dict,
    attrs: list[str],
    k: int,
) -> list[tuple] | None:
    n = len(pvecs)
    if size <= 0:
        return [(_h_error(target, _covered([], attrs), attrs), ())]
    if size >= n:
        combo = tuple(range(n))
        return [(_subset_error(combo, pvecs, target, attrs), combo)]
    if math.comb(n, size) > _EXACT_MAX_LEAVES:
        return None
    top: list[tuple] = []
    for combo in combinations(range(n), size):
        err = _subset_error(combo, pvecs, target, attrs)
        _push_top(top, (err, combo), k)
    return top


def _heuristic_candidates(
    pvecs: list[dict],
    size: int,
    target: dict,
    attrs: list[str],
    k: int,
) -> list[tuple]:
    n = len(pvecs)
    top: list[tuple] = []
    if size <= 0:
        _push_top(top, (_h_error(target, _covered([], attrs), attrs), ()), k)
        return top
    if size >= n:
        combo = tuple(range(n))
        _push_top(top, (_subset_error(combo, pvecs, target, attrs), combo), k)
        return top

    members: list[int] = []
    covered = {key: 0.0 for key in attrs}
    available = set(range(n))
    for _ in range(size):
        best_index = None
        best_error = None
        best_covered = None
        for index in sorted(available):
            trial_covered = dict(covered)
            for key, value in pvecs[index].items():
                if value > trial_covered.get(key, 0.0):
                    trial_covered[key] = value
            error = _h_error(target, trial_covered, attrs)
            if best_error is None or error < best_error - _EPS:
                best_index = index
                best_error = error
                best_covered = trial_covered
        members.append(best_index)
        available.remove(best_index)
        covered = best_covered

    member_set = set(members)
    current = tuple(sorted(member_set))
    current_error = _subset_error(current, pvecs, target, attrs)
    _push_top(top, (current_error, current), k)

    evals = 0
    for _ in range(_MAX_PASSES):
        if evals > _MAX_EVALS:
            break
        best_move = None
        best_error = current_error
        for out in sorted(member_set):
            base = [i for i in member_set if i != out]
            for inner in sorted(available):
                trial = tuple(sorted(base + [inner]))
                error = _subset_error(trial, pvecs, target, attrs)
                evals += 1
                _push_top(top, (error, trial), k)
                if error < best_error - _EPS:
                    best_error = error
                    best_move = trial
        if best_move is None:
            break
        member_set = set(best_move)
        available = set(range(n)) - member_set
        current = best_move
        current_error = best_error

    return top


def _size_candidates(
    pvecs: list[dict],
    size: int,
    target: dict,
    attrs: list[str],
) -> list[tuple]:
    exact = _exact_candidates(pvecs, size, target, attrs, _TOP_PER_SIZE)
    if exact is not None:
        return exact
    return _heuristic_candidates(pvecs, size, target, attrs, _TOP_PER_SIZE)


def _candidate_sizes(min_size: int, max_size: int | None, n: int) -> list[int]:
    if n <= 0:
        return []
    hi = n if max_size is None else min(max_size, n)
    lo = min(min_size, hi)
    sizes = list(range(lo, hi + 1))
    if len(sizes) <= _MAX_SIZES:
        return sizes
    indexes = sorted(
        {round(i * (len(sizes) - 1) / (_MAX_SIZES - 1)) for i in range(_MAX_SIZES)}
    )
    return [sizes[i] for i in indexes]


def _project_variants(student_records: list[dict], project: dict) -> list[dict]:
    attrs = sorted(project["vector"])
    target = {key: project["vector"][key] for key in attrs}
    attr_set = set(attrs)
    pvecs = [
        {key: value for key, value in record["vector"].items() if key in attr_set}
        for record in student_records
    ]

    min_size, max_size = _project_sizes(project)
    candidates: dict[tuple, float] = {}
    for size in _candidate_sizes(min_size, max_size, len(pvecs)):
        for error, combo in _size_candidates(pvecs, size, target, attrs):
            candidates[combo] = error

    ranked = sorted(
        candidates.items(),
        key=lambda item: (item[1], len(item[0]), item[0]),
    )

    variants = []
    for combo, error in ranked[:_MAX_VARIANTS]:
        members = []
        for index in sorted(combo):
            record = student_records[index]
            skills = {
                key: round(value, 4)
                for key, value in record["vector"].items()
                if key in attr_set
            }
            members.append(
                {
                    "student_id": record["id"],
                    "name": record["name"],
                    "skills": skills,
                }
            )
        variants.append(
            {
                "students": members,
                "size": len(combo),
                "error": round(error, 4),
            }
        )
    return variants


def run_distribution(
    students: list[dict],
    teachers: list[dict],
    projects: list[dict],
    settings: dict | None = None,
) -> list[dict]:
    """Подбирает варианты студентов для каждого проекта.

    Возвращает массив преподавателей (владельцев проектов), каждый из
    которых хранит массив своих проектов, а каждый проект хранит до
    трёх вариантов подобранных студентов с их навыками."""
    project_records = []
    for project in projects:
        record = _record(project)
        constraints = project.get("constraints_set")
        record["constraints_set"] = constraints if isinstance(constraints, dict) else {}
        project_records.append(record)
    if not project_records:
        return []

    student_records = [_record(entity) for entity in students]
    teacher_names = {}
    for entity in teachers:
        record = _record(entity)
        teacher_names[record["id"]] = record["name"]

    groups: dict = {}
    group_order: list = []
    for index, record in enumerate(project_records):
        source = projects[index]
        owner_id = source.get("user_id")
        key = owner_id if owner_id is not None else "__none__"
        if key not in groups:
            groups[key] = {
                "teacher_id": owner_id,
                "teacher_name": source.get("owner_name") or teacher_names.get(owner_id),
                "projects": [],
            }
            group_order.append(key)
        groups[key]["projects"].append(
            {
                "project_id": record["id"],
                "name": record["name"],
                "skills": {
                    skill: round(value, 4) for skill, value in record["vector"].items()
                },
                "variants": _project_variants(student_records, record),
            }
        )

    result = [groups[key] for key in group_order]
    result.sort(
        key=lambda group: (
            group["teacher_id"] is None,
            group["teacher_id"] or 0,
        )
    )
    for group in result:
        group["projects"].sort(
            key=lambda project: (
                project["project_id"] is None,
                project["project_id"] or 0,
            )
        )
    return result
