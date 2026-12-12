"""Модель распределения студентов по проектам.

Для каждого проекта подбираются до трёх вариантов состава студентов.
Алгоритм выбирается настройкой settings["algorithm"]:

matching-v5: для каждого проекта независимо подбираются
до трёх непересекающихся вариантов. Студент не может попасть в два
варианта одного проекта, но может использоваться в разных проектах.

matching-v6: как matching-v5, но дополнительно студент может попасть
в вариант с одним и тем же номером только в одном проекте: в первом
варианте только в одном проекте, во втором только в другом, в третьем
только в третьем. Между разными номерами вариантов повторы разрешены.

matching-v4: дополнительно студент, попавший в любой вариант любого
проекта, не может быть выбран ни в одном другом проекте. Раздача идёт
раундами: сначала каждому проекту подбирается лучший вариант, затем
второй без уже занятых студентов, затем третий.

Преподаватель определяется владельцем проекта и может вести несколько
проектов. Проекты из settings["bound_project_teacher_ids"] жёстко
закрепляются за указанным преподавателем из выбранных. Проекты из
settings["unbound_project_ids"] отвязываются от владельца: преподаватель
подбирается из выбранных по близости навыков, примерно поровну
распределяя проекты между преподавателями.

Качество варианта оценивается среднеквадратичным отклонением группового
вектора покрытия от целевого вектора проекта. При равной ошибке
предпочитается вариант с меньшим числом студентов.
"""

import bisect
import math
from itertools import combinations

MODEL_VERSIONS = {
    "matching-v4": "matching-v4 уникальные варианты студентов",
    "matching-v5": "matching-v5 независимые варианты студентов между проектами",
    "matching-v6": "matching-v6 уникальные варианты студентов между слотами",
}
_DEFAULT_ALGORITHM = "matching-v6"
_ALGORITHMS = frozenset(MODEL_VERSIONS)
MODEL_VERSION = MODEL_VERSIONS[_DEFAULT_ALGORITHM]

_EPS = 1e-12
_MAX_PASSES = 200
_MAX_EVALS = 100_000
_EXACT_MAX_LEAVES = 250_000
_MAX_VARIANTS = 3
_MAX_SIZES = 10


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
            covered[key] = max(covered[key], value)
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
    k: int,
) -> list[tuple]:
    exact = _exact_candidates(pvecs, size, target, attrs, k)
    if exact is not None:
        return exact
    return _heuristic_candidates(pvecs, size, target, attrs, k)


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


def _project_search_space(student_records: list[dict], project: dict) -> dict:
    attrs = sorted(project["vector"])
    attr_set = set(attrs)
    pvecs = [
        {key: value for key, value in record["vector"].items() if key in attr_set}
        for record in student_records
    ]
    min_size, max_size = _project_sizes(project)
    return {
        "attrs": attrs,
        "target": {key: project["vector"][key] for key in attrs},
        "attr_set": attr_set,
        "pvecs": pvecs,
        "min_size": min_size,
        "max_size": max_size,
    }


def _best_variant(
    space: dict, available: list[int], skip_empty: bool, total: int
) -> tuple[tuple, float] | None:
    min_required = space["min_size"] if total >= space["min_size"] else 0
    if len(available) < min_required:
        return None
    sub_pvecs = [space["pvecs"][i] for i in available]
    candidates: dict[tuple, float] = {}
    for size in _candidate_sizes(space["min_size"], space["max_size"], len(available)):
        for error, combo in _size_candidates(
            sub_pvecs, size, space["target"], space["attrs"], 1
        ):
            candidates[combo] = error
    if skip_empty:
        candidates.pop((), None)
    if not candidates:
        return None
    combo, error = min(
        candidates.items(),
        key=lambda item: (item[1], len(item[0]), item[0]),
    )
    return tuple(sorted(available[i] for i in combo)), error


def _render_variant(
    combo: tuple, error: float, student_records: list[dict], attr_set: set[str]
) -> dict:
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
    return {
        "students": members,
        "size": len(combo),
        "error": round(error, 4),
    }


def _algorithm(settings: dict | None) -> str:
    raw = (settings or {}).get("algorithm")
    return raw if raw in _ALGORITHMS else _DEFAULT_ALGORITHM


def model_version_for(settings: dict | None) -> str:
    return MODEL_VERSIONS[_algorithm(settings)]


def _unbound_project_ids(settings: dict | None) -> set[int]:
    raw = (settings or {}).get("unbound_project_ids")
    if not isinstance(raw, list):
        return set()
    ids = set()
    for value in raw:
        if isinstance(value, bool):
            continue
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed >= 0:
            ids.add(parsed)
    return ids


def _bound_project_teacher_ids(settings: dict | None) -> dict[int, int]:
    raw = (settings or {}).get("bound_project_teacher_ids")
    if not isinstance(raw, dict):
        return {}
    bindings = {}
    for raw_project_id, raw_teacher_id in raw.items():
        if isinstance(raw_project_id, bool) or isinstance(raw_teacher_id, bool):
            continue
        try:
            project_id = int(raw_project_id)
            teacher_id = int(raw_teacher_id)
        except (TypeError, ValueError):
            continue
        if project_id >= 0 and teacher_id >= 0:
            bindings[project_id] = teacher_id
    return bindings


def _teacher_project_error(project_vector: dict, teacher_vector: dict) -> float:
    attrs = set(project_vector) | set(teacher_vector)
    if not attrs:
        return 0.0
    total = sum(
        (teacher_vector.get(key, 0.0) - project_vector.get(key, 0.0)) ** 2
        for key in attrs
    )
    return math.sqrt(total / len(attrs))


def _assign_teachers(
    project_records: list[dict], teacher_records: list[dict]
) -> dict[int, dict]:
    """Подбирает преподавателя для каждого проекта из списка выбранных.

    Основной критерий: близость векторов навыков проекта и преподавателя.
    Чтобы проекты распределялись примерно поровну, преподаватель не может
    получить больше ceil(n / m) проектов, пока есть преподаватели со
    свободным лимитом. При равной ошибке выбирается менее загруженный
    преподаватель."""
    if not project_records or not teacher_records:
        return {}
    loads = {record["id"]: 0 for record in teacher_records}
    cap = math.ceil(len(project_records) / len(teacher_records))
    assignment: dict[int, dict] = {}
    for project in sorted(project_records, key=lambda record: record["id"]):
        open_slots = [record for record in teacher_records if loads[record["id"]] < cap]
        candidates = open_slots or teacher_records
        best = min(
            candidates,
            key=lambda record: (
                _teacher_project_error(project["vector"], record["vector"]),
                loads[record["id"]],
                record["id"],
            ),
        )
        assignment[project["id"]] = best
        loads[best["id"]] += 1
    return assignment


def _pick_variant(entry: dict, available: list[int], total: int) -> tuple | None:
    best = _best_variant(entry["space"], available, entry["has_empty"], total)
    if best is None:
        return None
    combo, error = best
    if not combo:
        entry["has_empty"] = True
    entry["project"]["variants"].append(
        _render_variant(combo, error, entry["records"], entry["space"]["attr_set"])
    )
    return combo


def _distribute_global(entries: list[dict], total: int) -> None:
    used: set[int] = set()
    for _ in range(_MAX_VARIANTS):
        for entry in entries:
            available = [i for i in range(total) if i not in used]
            combo = _pick_variant(entry, available, total)
            if combo is not None:
                used.update(combo)


def _distribute_per_project(entries: list[dict], total: int) -> None:
    for entry in entries:
        used: set[int] = set()
        for _ in range(_MAX_VARIANTS):
            available = [i for i in range(total) if i not in used]
            combo = _pick_variant(entry, available, total)
            if combo is not None:
                used.update(combo)


def _distribute_per_variant(entries: list[dict], total: int) -> None:
    own_used = {id(entry): set() for entry in entries}
    for _ in range(_MAX_VARIANTS):
        round_used: set[int] = set()
        for entry in entries:
            blocked = own_used[id(entry)] | round_used
            available = [i for i in range(total) if i not in blocked]
            combo = _pick_variant(entry, available, total)
            if combo is not None:
                own_used[id(entry)].update(combo)
                round_used.update(combo)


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
    teacher_records = []
    for entity in teachers:
        record = _record(entity)
        teacher_names[record["id"]] = record["name"]
        teacher_records.append(record)

    unbound_ids = _unbound_project_ids(settings)
    teachers_by_id = {record["id"]: record for record in teacher_records}
    bound_assignments = {
        project_id: teachers_by_id[teacher_id]
        for project_id, teacher_id in _bound_project_teacher_ids(settings).items()
        if teacher_id in teachers_by_id
    }
    unbound_records = [
        record
        for record in project_records
        if record["id"] in unbound_ids and record["id"] not in bound_assignments
    ]
    assignments = {
        **_assign_teachers(unbound_records, teacher_records),
        **bound_assignments,
    }

    groups: dict = {}
    group_order: list = []
    entries = []
    for index, record in enumerate(project_records):
        source = projects[index]
        assigned = assignments.get(record["id"])
        owner_id = assigned["id"] if assigned else source.get("user_id")
        key = owner_id if owner_id is not None else "__none__"
        if key not in groups:
            groups[key] = {
                "teacher_id": owner_id,
                "teacher_name": ((assigned["name"] or None) if assigned else None)
                or source.get("owner_name")
                or teacher_names.get(owner_id),
                "projects": [],
            }
            group_order.append(key)
        project_out = {
            "project_id": record["id"],
            "name": record["name"],
            "skills": {
                skill: round(value, 4) for skill, value in record["vector"].items()
            },
            "variants": [],
        }
        groups[key]["projects"].append(project_out)
        entries.append(
            {
                "project": project_out,
                "records": student_records,
                "space": _project_search_space(student_records, record),
                "has_empty": False,
            }
        )

    total = len(student_records)
    algorithm = _algorithm(settings)
    if algorithm == "matching-v4":
        _distribute_global(entries, total)
    elif algorithm == "matching-v6":
        _distribute_per_variant(entries, total)
    else:
        _distribute_per_project(entries, total)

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
