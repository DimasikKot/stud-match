import math

MODEL_VERSION = "matching-v1 Мельникова"

_EPS = 1e-12
_MAX_IMPROVE_PASSES = 200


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


def _group_vector(members: list[dict]) -> dict[str, float]:
    covered: dict[str, float] = {}
    for member in members:
        for skill, value in member.items():
            if value > covered.get(skill, 0.0):
                covered[skill] = value
    return covered


def _error(target: dict[str, float], members: list[dict]) -> float:
    covered = _group_vector(members)
    return sum(
        max(0.0, value - covered.get(skill, 0.0)) for skill, value in target.items()
    )


def _errors(targets: list[dict], groups: list[list[dict]]) -> list[float]:
    return [
        _error(target, [member["vector"] for member in group])
        for target, group in zip(targets, groups)
    ]


def _greedy_group(
    target: dict[str, float],
    records: list[dict],
    group: list[dict],
    min_size: int = 0,
    max_size: int | None = None,
) -> tuple[list[dict], float]:
    group = list(group)
    limit = max_size if max_size is not None else 10**9
    pool = [
        record for record in records if record["id"] not in {m["id"] for m in group}
    ]
    current = _error(target, [member["vector"] for member in group])
    while pool and len(group) < limit:
        filling_min = len(group) < min_size
        best = None
        best_error = math.inf if filling_min else current
        for record in pool:
            error = _error(
                target, [member["vector"] for member in group] + [record["vector"]]
            )
            if error < best_error - _EPS:
                best, best_error = record, error
        if best is None:
            break
        group.append(best)
        pool.remove(best)
        current = best_error
    return group, current


def _resolve_conflicts(targets: list[dict], groups: list[list[dict]]) -> None:
    owners: dict[int, list[int]] = {}
    for project_index, group in enumerate(groups):
        for record in group:
            owners.setdefault(record["id"], []).append(project_index)

    for record_id, project_indexes in owners.items():
        if len(project_indexes) <= 1:
            continue
        best_index = None
        best_cost = -1.0
        for project_index in project_indexes:
            group = groups[project_index]
            without = [r for r in group if r["id"] != record_id]
            with_error = _error(targets[project_index], [r["vector"] for r in group])
            without_error = _error(
                targets[project_index], [r["vector"] for r in without]
            )
            cost = without_error - with_error
            if cost > best_cost:
                best_cost, best_index = cost, project_index
        for project_index in project_indexes:
            if project_index != best_index:
                groups[project_index] = [
                    r for r in groups[project_index] if r["id"] != record_id
                ]


def _max_excluding(errors: list[float], excluded: set[int]) -> float:
    rest = [error for i, error in enumerate(errors) if i not in excluded]
    return max(rest) if rest else 0.0


def _improve(
    targets: list[dict],
    groups: list[list[dict]],
    unassigned: list[dict],
    min_sizes: list[int],
    max_sizes: list[int | None],
) -> None:
    for _ in range(_MAX_IMPROVE_PASSES):
        errors = _errors(targets, groups)
        worst = max(errors) if errors else 0.0
        if worst <= _EPS:
            return
        critical = {i for i, error in enumerate(errors) if error >= worst - _EPS}

        best_move = None
        best_worst = worst
        for i in critical:
            others = _max_excluding(errors, {i})
            base_vectors = [m["vector"] for m in groups[i]]

            for record in unassigned:
                if max_sizes[i] is not None and len(groups[i]) >= max_sizes[i]:
                    continue
                new_error = _error(targets[i], base_vectors + [record["vector"]])
                candidate = max(others, new_error)
                if candidate < best_worst - _EPS:
                    best_worst = candidate
                    best_move = ("add", i, record, None)

                for member in groups[i]:
                    swapped = [m for m in groups[i] if m["id"] != member["id"]]
                    new_error = _error(
                        targets[i],
                        [m["vector"] for m in swapped] + [record["vector"]],
                    )
                    candidate = max(others, new_error)
                    if candidate < best_worst - _EPS:
                        best_worst = candidate
                        best_move = ("swap", i, record, member)

            for j in range(len(groups)):
                if j == i:
                    continue
                for member in groups[j]:
                    if max_sizes[i] is not None and len(groups[i]) >= max_sizes[i]:
                        break
                    if len(groups[j]) - 1 < min_sizes[j]:
                        continue
                    new_group_i = groups[i] + [member]
                    new_group_j = [m for m in groups[j] if m["id"] != member["id"]]
                    error_i = _error(targets[i], [m["vector"] for m in new_group_i])
                    error_j = _error(targets[j], [m["vector"] for m in new_group_j])
                    candidate = max(_max_excluding(errors, {i, j}), error_i, error_j)
                    if candidate < best_worst - _EPS:
                        best_worst = candidate
                        best_move = ("move", i, member, j)

        if best_move is None:
            return
        kind, i, record, other = best_move
        if kind == "add":
            groups[i].append(record)
            unassigned.remove(record)
        elif kind == "swap":
            groups[i] = [m for m in groups[i] if m["id"] != other["id"]]
            groups[i].append(record)
            unassigned.remove(record)
            unassigned.append(other)
        else:
            j = other
            groups[i].append(record)
            groups[j] = [m for m in groups[j] if m["id"] != record["id"]]


def _repair_min_sizes(
    targets: list[dict],
    groups: list[list[dict]],
    min_sizes: list[int],
    max_sizes: list[int | None],
) -> None:
    for i, group in enumerate(groups):
        while len(group) < min_sizes[i] and (
            max_sizes[i] is None or len(group) < max_sizes[i]
        ):
            best = None
            best_error = math.inf
            base_vectors = [m["vector"] for m in group]
            for j, donor in enumerate(groups):
                if j == i or len(donor) <= min_sizes[j]:
                    continue
                for member in donor:
                    error = _error(targets[i], base_vectors + [member["vector"]])
                    if error < best_error - _EPS:
                        best, best_error = (j, member), error
            if best is None:
                break
            j, member = best
            groups[j] = [m for m in groups[j] if m["id"] != member["id"]]
            group.append(member)


def _assign_teacher(target: dict, teachers: list[dict]) -> dict | None:
    best = None
    best_error = math.inf
    for teacher in teachers:
        error = _error(target, [teacher["vector"]])
        if error < best_error:
            best, best_error = teacher, error
    return best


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


def run_distribution(
    students: list[dict],
    teachers: list[dict],
    projects: list[dict],
) -> dict:
    """Распределяет студентов по проектам по модели из статьи.

    Каждый проект получает непересекающуюся группу студентов, вектор
    группы считается поэлементным максимумом навыков, ошибка проекта
    равна сумме непокрытых требований. Проектам назначаются преподаватели
    с минимальной ошибкой покрытия."""
    student_records = [_record(entity) for entity in students]
    teacher_records = [_record(entity) for entity in teachers]
    project_records = [_record(entity) for entity in projects]
    targets = [record["vector"] for record in project_records]
    min_sizes = []
    max_sizes = []
    for project in projects:
        min_size, max_size = _project_sizes(project)
        min_sizes.append(min_size)
        max_sizes.append(max_size)

    groups: list[list[dict]] = [
        _greedy_group(
            target,
            student_records,
            [],
            min_size=min_sizes[i],
            max_size=max_sizes[i],
        )[0]
        for i, target in enumerate(targets)
    ]
    _resolve_conflicts(targets, groups)

    assigned = {record["id"] for group in groups for record in group}
    unassigned = [r for r in student_records if r["id"] not in assigned]
    for i in sorted(range(len(targets)), key=lambda idx: -min_sizes[idx]):
        groups[i], _ = _greedy_group(
            targets[i],
            unassigned,
            groups[i],
            min_size=min_sizes[i],
            max_size=max_sizes[i],
        )
        assigned = {record["id"] for group in groups for record in group}
        unassigned = [r for r in student_records if r["id"] not in assigned]

    _repair_min_sizes(targets, groups, min_sizes, max_sizes)
    _improve(targets, groups, unassigned, min_sizes, max_sizes)

    errors = _errors(targets, groups)
    assigned = {record["id"] for group in groups for record in group}
    free_records = [r for r in student_records if r["id"] not in assigned]

    result_projects = []
    for i, project in enumerate(project_records):
        teacher = _assign_teacher(targets[i], teacher_records)
        members = groups[i]
        result_projects.append(
            {
                "project_id": project["id"],
                "name": project["name"],
                "teacher_id": teacher["id"] if teacher else None,
                "teacher_name": teacher["name"] if teacher else None,
                "students": [
                    {"student_id": member["id"], "name": member["name"]}
                    for member in members
                ],
                "coverage": {
                    skill: round(value, 3)
                    for skill, value in _group_vector(
                        [member["vector"] for member in members]
                    ).items()
                },
                "error": round(errors[i], 4),
            }
        )

    return {
        "projects": result_projects,
        "unassigned_students": [
            {"student_id": record["id"], "name": record["name"]}
            for record in free_records
        ],
        "students_total": len(student_records),
        "students_assigned": len(student_records) - len(free_records),
        "max_error": round(max(errors) if errors else 0.0, 4),
    }
