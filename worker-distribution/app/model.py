"""Модель распределения исполнителей по проектам.

Реализация математической модели соответствия из статьи Мельниковой,
адаптированной под распределение студентов и преподавателей по проектам.

Сценарии:
1. Один проект. Группа максимизирует Sum, затем минимизирует взвешенную
   сумму, затем имеет минимальный размер.
2. Несколько проектов. Минимизируется максимальная ошибка H, где ошибка
   проекта есть среднеквадратичное отклонение группового вектора от целевого.
3. Обязательное покрытие ролей. Сначала решается сценарий 2, затем
   нераспределённые исполнители с зашумлёнными векторами распределяются
   по группам для минимизации зашумлённой ошибки H.

Отличия от статьи: значения навыков исполнителей могут быть нулевыми,
так как пространства навыков разрежены. Идентификаторы студентов и
преподавателей могут совпадать, поэтому внутри решателя используется
сквозной индекс записи в общем пуле.
"""

import math
import random
from itertools import combinations, product

MODEL_VERSION = "matching-v2 Мельникова"

_EPS = 1e-12
_MAX_PASSES = 200
_MAX_EVALS = 100_000
_EXACT_MAX_LEAVES = 250_000
_DEFAULT_MIN_TEACHERS = 1
_DEFAULT_MAX_TEACHERS = 1
_DEFAULT_MAX_PROJECTS_PER_TEACHER = 1
_DEFAULT_NOISE_SCALE = 0.1
_MAX_WARNINGS = 20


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


def _normalize_settings(settings) -> dict:
    raw = settings if isinstance(settings, dict) else {}

    noise = raw.get("noise_scale", _DEFAULT_NOISE_SCALE)
    try:
        noise_value = float(noise)
    except (TypeError, ValueError):
        noise_value = _DEFAULT_NOISE_SCALE
    if not math.isfinite(noise_value) or not 0.0 <= noise_value <= 1.0:
        noise_value = _DEFAULT_NOISE_SCALE

    seed = raw.get("seed")
    if isinstance(seed, bool):
        seed = None
    else:
        try:
            seed = int(seed)
        except (TypeError, ValueError):
            seed = None

    max_projects = raw.get(
        "max_projects_per_teacher", _DEFAULT_MAX_PROJECTS_PER_TEACHER
    )
    max_projects = _non_negative_int(max_projects)
    if max_projects is None or max_projects < 1:
        max_projects = _DEFAULT_MAX_PROJECTS_PER_TEACHER

    return {
        "cover_all_students": raw.get("cover_all_students") is True,
        "cover_all_teachers": raw.get("cover_all_teachers") is True,
        "noise_scale": noise_value,
        "seed": seed,
        "max_projects_per_teacher": max_projects,
    }


def _project_limits(project: dict) -> tuple[int, int | None, int, int]:
    constraints = project.get("constraints_set")
    if not isinstance(constraints, dict):
        constraints = {}
    min_students = _non_negative_int(constraints.get("min_students"))
    max_students = _non_negative_int(constraints.get("max_students"))
    min_teachers = _non_negative_int(constraints.get("min_teachers"))
    max_teachers = _non_negative_int(constraints.get("max_teachers"))
    return (
        min_students or 0,
        max_students,
        _DEFAULT_MIN_TEACHERS if min_teachers is None else min_teachers,
        _DEFAULT_MAX_TEACHERS if max_teachers is None else max_teachers,
    )


def _clamp_limit(limit) -> tuple[int, int | None, int, int]:
    min_s, max_s, min_t, max_t = limit
    if max_s is not None and max_s < min_s:
        max_s = min_s
    max_t = max(max_t, min_t)
    return min_s, max_s, min_t, max_t


def _covered(pool: list[dict], members, attrs: list[str]) -> dict[str, float]:
    covered = {key: 0.0 for key in attrs}
    for index in members:
        for key, value in pool[index]["pvec"].items():
            covered[key] = max(covered[key], value)
    return covered


def _h_error(target: dict, covered: dict, attrs: list[str]) -> float:
    if not attrs:
        return 0.0
    total = sum((covered[key] - target[key]) ** 2 for key in attrs)
    return math.sqrt(total / len(attrs))


def _multi_key(errors: list[float]) -> tuple:
    if not errors:
        return (0.0, (), 0.0)
    return (
        max(errors),
        tuple(sorted(errors, reverse=True)),
        sum(errors),
    )


def _role_counts(pool: list[dict], members) -> tuple[int, int]:
    students = teachers = 0
    for index in members:
        if pool[index]["role"] == "student":
            students += 1
        else:
            teachers += 1
    return students, teachers


def _s1_stats(target, covered, attrs) -> tuple[float, float]:
    total = 0.0
    weighted = 0.0
    for key in attrs:
        diff = covered[key] - target[key]
        total += diff
        weighted += target[key] * diff
    return total, weighted


def _single_exact(
    pool: list[dict],
    student_idx: list[int],
    teacher_idx: list[int],
    target: dict,
    attrs: list[str],
    limit: tuple[int, int | None, int, int],
) -> list[int] | None:
    min_s, max_s, min_t, max_t = limit
    ns, nt = len(student_idx), len(teacher_idx)
    hi_s = ns if max_s is None else min(max_s, ns)
    hi_t = min(max_t, nt)
    if min_s > hi_s or min_t > hi_t:
        return None

    leaves = 0
    for a in range(min_s, hi_s + 1):
        for b in range(min_t, hi_t + 1):
            leaves += math.comb(ns, a) * math.comb(nt, b)
    if leaves > _EXACT_MAX_LEAVES:
        return None

    best_key = None
    best_members = None
    for a in range(min_s, hi_s + 1):
        for b in range(min_t, hi_t + 1):
            for sa in combinations(student_idx, a):
                for tb in combinations(teacher_idx, b):
                    members = list(sa) + list(tb)
                    covered = _covered(pool, members, attrs)
                    total, weighted = _s1_stats(target, covered, attrs)
                    key = (total, -weighted, -len(members))
                    if best_key is None or key > best_key:
                        best_key = key
                        best_members = members
    return best_members if best_members is not None else []


def _single_heuristic(
    pool: list[dict],
    student_idx: list[int],
    teacher_idx: list[int],
    target: dict,
    attrs: list[str],
    limit: tuple[int, int | None, int, int],
) -> list[int]:
    min_s, max_s, min_t, max_t = limit
    candidates = student_idx + teacher_idx
    members: set[int] = set()
    covered = {key: 0.0 for key in attrs}

    def counts() -> tuple[int, int]:
        return _role_counts(pool, members)

    def sum_value() -> float:
        return sum(covered[key] - target[key] for key in attrs)

    def fits(index: int) -> bool:
        students, teachers = counts()
        if pool[index]["role"] == "student":
            students += 1
            if max_s is not None and students > max_s:
                return False
        else:
            teachers += 1
            if teachers > max_t:
                return False
        return True

    cur_sum = sum_value()
    while True:
        best = None
        best_sum = cur_sum
        for index in candidates:
            if index in members or not fits(index):
                continue
            gain = sum(
                max(0.0, pool[index]["pvec"].get(key, 0.0) - covered[key])
                for key in attrs
            )
            if cur_sum + gain > best_sum + _EPS:
                best, best_sum = index, cur_sum + gain
        if best is None:
            break
        members.add(best)
        for key, value in pool[best]["pvec"].items():
            covered[key] = max(covered[key], value)
        cur_sum = best_sum

    while True:
        students, teachers = counts()
        needed = []
        if students < min_s:
            needed.append("student")
        if teachers < min_t:
            needed.append("teacher")
        if not needed:
            break
        best = None
        best_sum = -math.inf
        for role in needed:
            for index in candidates:
                if index in members or pool[index]["role"] != role:
                    continue
                if not fits(index):
                    continue
                gain = sum(
                    max(0.0, pool[index]["pvec"].get(key, 0.0) - covered[key])
                    for key in attrs
                )
                if gain > best_sum:
                    best, best_sum = index, gain
        if best is None:
            break
        members.add(best)
        for key, value in pool[best]["pvec"].items():
            covered[key] = max(covered[key], value)

    def key_of(member_set) -> tuple:
        cov = _covered(pool, member_set, attrs)
        total, weighted = _s1_stats(target, cov, attrs)
        return (total, -weighted, -len(member_set))

    def counts_ok(member_set) -> bool:
        students, teachers = _role_counts(pool, member_set)
        if students < min_s or students > (max_s if max_s is not None else 10**9):
            return False
        return min_t <= teachers <= max_t

    evals = 0
    for _ in range(_MAX_PASSES):
        if evals > _MAX_EVALS:
            break
        current_key = key_of(members)
        best_move = None
        best_key = current_key
        for index in candidates:
            if index in members:
                trial = members - {index}
                if counts_ok(trial):
                    key = key_of(trial)
                    evals += 1
                    if key > best_key:
                        best_key, best_move = key, trial
                for other in candidates:
                    if other in members or other == index:
                        continue
                    trial = (members - {index}) | {other}
                    if counts_ok(trial):
                        key = key_of(trial)
                        evals += 1
                        if key > best_key:
                            best_key, best_move = key, trial
            elif fits(index):
                trial = members | {index}
                if counts_ok(trial):
                    key = key_of(trial)
                    evals += 1
                    if key > best_key:
                        best_key, best_move = key, trial
        if best_move is None:
            break
        members = set(best_move)
        covered = _covered(pool, members, attrs)
    return sorted(members)


def _single_solve(
    pool: list[dict],
    student_idx: list[int],
    teacher_idx: list[int],
    target: dict,
    attrs: list[str],
    limit: tuple[int, int | None, int, int],
) -> tuple[list[int], str]:
    exact = _single_exact(pool, student_idx, teacher_idx, target, attrs, limit)
    if exact is not None:
        return exact, "exact"
    return (
        _single_heuristic(pool, student_idx, teacher_idx, target, attrs, limit),
        "heuristic",
    )


def _multi_exact(
    pool: list[dict],
    K: int,
    attrs: list[str],
    targets: list[dict],
    pred_limits: list[tuple],
    enforce_mins: bool,
    max_projects: int,
) -> list[list[int]] | None:
    n = len(pool)
    choices = []
    for record in pool:
        if record["role"] == "student":
            options = [()] + [(p,) for p in range(K)]
        else:
            options = [()]
            for size in range(1, min(max_projects, K) + 1):
                for combo in combinations(range(K), size):
                    options.append(combo)
        choices.append(options)

    total = 1
    for options in choices:
        total *= len(options)
        if total > _EXACT_MAX_LEAVES:
            return None

    groups: list[list[int]] = [[] for _ in range(K)]
    student_counts = [0] * K
    teacher_counts = [0] * K
    best = None

    def bt(index: int) -> None:
        nonlocal best
        if index == n:
            if enforce_mins and any(
                student_counts[p] < pred_limits[p][0]
                or teacher_counts[p] < pred_limits[p][2]
                for p in range(K)
            ):
                return
            errors = [
                _h_error(targets[p], _covered(pool, groups[p], attrs), attrs)
                for p in range(K)
            ]
            key = _multi_key(errors)
            if best is None or key < best[0]:
                best = (key, [list(group) for group in groups])
            return

        record = pool[index]
        is_student = record["role"] == "student"
        for option in choices[index]:
            ok = True
            for p in option:
                limit = pred_limits[p]
                if is_student:
                    if limit[1] is not None and student_counts[p] + 1 > limit[1]:
                        ok = False
                        break
                elif teacher_counts[p] + 1 > limit[3]:
                    ok = False
                    break
            if not ok:
                continue
            for p in option:
                groups[p].append(index)
                if is_student:
                    student_counts[p] += 1
                else:
                    teacher_counts[p] += 1
            bt(index + 1)
            for p in option:
                groups[p].pop()
                if is_student:
                    student_counts[p] -= 1
                else:
                    teacher_counts[p] -= 1

    bt(0)
    return best[1] if best is not None else None


def _multi_heuristic(
    pool: list[dict],
    K: int,
    attrs: list[str],
    targets: list[dict],
    pred_limits: list[tuple],
    enforce_mins: bool,
    max_projects: int,
) -> list[list[int]]:
    n = len(pool)
    roles = [record["role"] for record in pool]
    groups: list[set[int]] = [set() for _ in range(K)]
    memberships: list[set[int]] = [set() for _ in range(n)]
    capacities = [1 if roles[i] == "student" else max_projects for i in range(n)]
    evals = 0

    def h_of(p: int, members) -> float:
        return _h_error(targets[p], _covered(pool, members, attrs), attrs)

    errors = [h_of(p, groups[p]) for p in range(K)]

    def project_viol(p: int, members) -> int:
        if not enforce_mins:
            return 0
        students, teachers = _role_counts(pool, members)
        limit = pred_limits[p]
        return max(0, limit[0] - students) + max(0, limit[2] - teachers)

    viols = [project_viol(p, groups[p]) for p in range(K)]
    viol_total = sum(viols)

    def key_of(errs, viol) -> tuple:
        return (viol,) + _multi_key(errs)

    current_key = key_of(errors, viol_total)

    for _ in range(_MAX_PASSES):
        if evals > _MAX_EVALS:
            break
        best_move = None
        best_key = current_key
        best_data = None

        def consider(
            changes: dict[int, frozenset],
            errors=errors,
            viols=viols,
            viol_total=viol_total,
        ) -> None:
            nonlocal best_move, best_key, best_data, evals
            evals += 1
            affected = set()
            for i, new_set in changes.items():
                affected |= memberships[i]
                affected |= set(new_set)
            new_members = {}
            for p in affected:
                members = set(groups[p])
                for i, new_set in changes.items():
                    if p in memberships[i] and p not in new_set:
                        members.discard(i)
                    if p in new_set and p not in memberships[i]:
                        members.add(i)
                new_members[p] = members
            new_errors = list(errors)
            new_viols = list(viols)
            new_viol_total = viol_total
            for i, new_set in changes.items():
                if len(new_set) > capacities[i]:
                    return
            for p, members in new_members.items():
                students, teachers = _role_counts(pool, members)
                limit = pred_limits[p]
                if limit[1] is not None and students > limit[1]:
                    return
                if teachers > limit[3]:
                    return
                new_errors[p] = h_of(p, members)
                new_viols[p] = project_viol(p, members)
                new_viol_total += new_viols[p] - viols[p]
            key = key_of(new_errors, new_viol_total)
            if key < best_key:
                best_key = key
                best_move = changes
                best_data = (new_members, new_errors, new_viols, new_viol_total)

        for i in range(n):
            current = memberships[i]
            if len(current) < capacities[i]:
                for p in range(K):
                    if p not in current:
                        consider({i: frozenset(current | {p})})
            for p in list(current):
                reduced = current - {p}
                consider({i: frozenset(reduced)})
                if len(current) <= capacities[i]:
                    for q in range(K):
                        if q != p and q not in current:
                            consider({i: frozenset((current - {p}) | {q})})

        reserve = [i for i in range(n) if not memberships[i]]
        for p in range(K):
            for member in list(groups[p]):
                for i in reserve:
                    consider(
                        {
                            member: frozenset(memberships[member] - {p}),
                            i: frozenset({p}),
                        }
                    )

        for p in range(K):
            for q in range(p + 1, K):
                for a in groups[p]:
                    if memberships[a] != {p}:
                        continue
                    for b in groups[q]:
                        if memberships[b] != {q}:
                            continue
                        consider({a: frozenset({q}), b: frozenset({p})})

        if best_move is None:
            break
        new_members, errors, viols, viol_total = best_data
        for p, members in new_members.items():
            groups[p] = set(members)
        for i, new_set in best_move.items():
            memberships[i] = set(new_set)
        current_key = best_key

    return [sorted(group) for group in groups]


def _multi_solve(
    pool: list[dict],
    K: int,
    attrs: list[str],
    targets: list[dict],
    pred_limits: list[tuple],
    enforce_mins: bool,
    max_projects: int,
) -> tuple[list[list[int]], str]:
    exact = _multi_exact(
        pool, K, attrs, targets, pred_limits, enforce_mins, max_projects
    )
    if exact is not None:
        return exact, "exact"
    return (
        _multi_heuristic(
            pool, K, attrs, targets, pred_limits, enforce_mins, max_projects
        ),
        "heuristic",
    )


def _cover_eval(
    choice: tuple,
    required: list[int],
    base_cov: list[dict],
    base_students: list[int],
    base_teachers: list[int],
    noisy: dict[int, dict],
    pool: list[dict],
    targets: list[dict],
    pred_limits: list[tuple],
    attrs: list[str],
) -> tuple | None:
    K = len(base_cov)
    unplaced = 0
    added_students = [0] * K
    added_teachers = [0] * K
    covs = [dict(cov) for cov in base_cov]
    for pos, p in enumerate(choice):
        if p >= K:
            unplaced += 1
            continue
        index = required[pos]
        limit = pred_limits[p]
        if pool[index]["role"] == "student":
            if (
                limit[1] is not None
                and base_students[p] + added_students[p] + 1 > limit[1]
            ):
                return None
            added_students[p] += 1
        else:
            if base_teachers[p] + added_teachers[p] + 1 > limit[3]:
                return None
            added_teachers[p] += 1
        for key, value in noisy[index].items():
            covs[p][key] = max(covs[p][key], value)
    errors = [_h_error(targets[p], covs[p], attrs) for p in range(K)]
    return (unplaced,) + _multi_key(errors)


def _solve_cover(
    pool: list[dict],
    groups: list[list[int]],
    attrs: list[str],
    targets: list[dict],
    pred_limits: list[tuple],
    cfg: dict,
) -> tuple[list[list[int]], float | None, list[int]]:
    K = len(groups)
    assigned = {index for group in groups for index in group}
    required = [
        i
        for i, record in enumerate(pool)
        if i not in assigned
        and (
            (record["role"] == "student" and cfg["cover_all_students"])
            or (record["role"] == "teacher" and cfg["cover_all_teachers"])
        )
    ]

    base_cov = [_covered(pool, group, attrs) for group in groups]
    base_errors = [_h_error(targets[p], base_cov[p], attrs) for p in range(K)]
    base_h = max(base_errors) if base_errors else 0.0
    if not required:
        return groups, base_h, []

    rng = random.Random(cfg["seed"] if cfg["seed"] is not None else 0)
    noise = cfg["noise_scale"]
    noisy = {}
    for index in required:
        source = pool[index]["pvec"]
        noisy[index] = {
            key: min(1.0, max(0.0, source.get(key, 0.0) + noise * rng.gauss(0.0, 1.0)))
            for key in attrs
        }

    base_students = [
        sum(1 for i in group if pool[i]["role"] == "student") for group in groups
    ]
    base_teachers = [
        sum(1 for i in group if pool[i]["role"] == "teacher") for group in groups
    ]

    R = len(required)
    options = K + 1
    best_choice = None
    best_key = None
    if options**R <= _EXACT_MAX_LEAVES:
        for choice in product(range(options), repeat=R):
            key = _cover_eval(
                choice,
                required,
                base_cov,
                base_students,
                base_teachers,
                noisy,
                pool,
                targets,
                pred_limits,
                attrs,
            )
            if key is None:
                continue
            if best_key is None or key < best_key:
                best_key = key
                best_choice = choice
    else:
        choice = [K] * R
        cur_cov = [dict(cov) for cov in base_cov]
        cur_errors = list(base_errors)
        cur_students = list(base_students)
        cur_teachers = list(base_teachers)
        evals = 0
        for pos, index in enumerate(required):
            best_p = K
            best_local = None
            for p in range(K):
                limit = pred_limits[p]
                if pool[index]["role"] == "student":
                    if limit[1] is not None and cur_students[p] + 1 > limit[1]:
                        continue
                elif cur_teachers[p] + 1 > limit[3]:
                    continue
                merged = dict(cur_cov[p])
                for key, value in noisy[index].items():
                    merged[key] = max(merged[key], value)
                new_error = _h_error(targets[p], merged, attrs)
                candidate_errors = list(cur_errors)
                candidate_errors[p] = new_error
                local_key = _multi_key(candidate_errors)
                if best_local is None or local_key < best_local:
                    best_local = local_key
                    best_p = p
            if best_p < K:
                choice[pos] = best_p
                p = best_p
                for key, value in noisy[index].items():
                    cur_cov[p][key] = max(cur_cov[p][key], value)
                cur_errors[p] = _h_error(targets[p], cur_cov[p], attrs)
                if pool[index]["role"] == "student":
                    cur_students[p] += 1
                else:
                    cur_teachers[p] += 1

        def full_key(ch):
            return _cover_eval(
                tuple(ch),
                required,
                base_cov,
                base_students,
                base_teachers,
                noisy,
                pool,
                targets,
                pred_limits,
                attrs,
            )

        current = tuple(choice)
        best_key = full_key(current)
        for _ in range(_MAX_PASSES):
            if evals > _MAX_EVALS:
                break
            improved = False
            for pos in range(R):
                for p in range(options):
                    if p == current[pos]:
                        continue
                    trial = list(current)
                    trial[pos] = p
                    key = full_key(tuple(trial))
                    evals += 1
                    if key is not None and (best_key is None or key < best_key):
                        best_key = key
                        current = tuple(trial)
                        improved = True
            if not improved:
                break
        best_choice = current

    if best_choice is None:
        best_choice = tuple([K] * R)
        best_key = _cover_eval(
            best_choice,
            required,
            base_cov,
            base_students,
            base_teachers,
            noisy,
            pool,
            targets,
            pred_limits,
            attrs,
        )

    new_groups = [list(group) for group in groups]
    unplaced = []
    for pos, p in enumerate(best_choice):
        index = required[pos]
        if p >= K:
            unplaced.append(index)
            continue
        new_groups[p].append(index)

    noisy_h = best_key[1] if best_key is not None else base_h
    return new_groups, noisy_h, unplaced


def _limit_warnings(
    project_records: list[dict],
    groups: list[list[int]],
    pool: list[dict],
    raw_limits: list[tuple],
) -> list[str]:
    warnings = []
    teacher_deficit = []
    student_deficit = []
    for i, project in enumerate(project_records):
        members = groups[i]
        students, teachers = _role_counts(pool, members)
        min_s, _, min_t, _ = raw_limits[i]
        if students < min_s:
            student_deficit.append(project["name"] or f"#{project['id']}")
        if teachers < min_t:
            teacher_deficit.append(project["name"] or f"#{project['id']}")
    if student_deficit:
        names = ", ".join(student_deficit[:5])
        if len(student_deficit) > 5:
            names += f" и ещё {len(student_deficit) - 5}"
        warnings.append(f"Не хватает студентов для минимума в проектах: {names}")
    if teacher_deficit:
        names = ", ".join(teacher_deficit[:5])
        if len(teacher_deficit) > 5:
            names += f" и ещё {len(teacher_deficit) - 5}"
        warnings.append(f"Не хватает преподавателей для минимума в проектах: {names}")
    return warnings[:_MAX_WARNINGS]


def _build_result(
    project_records: list[dict],
    projects: list[dict],
    groups: list[list[int]],
    pool: list[dict],
    attrs: list[str],
    targets: list[dict],
    case: int,
    solver: str,
    cfg: dict,
    warnings: list[str],
    s1_stats: dict[int, tuple[float, float]] | None,
    noisy_h: float | None,
) -> dict:
    assigned = {index for group in groups for index in group}
    result_projects = []
    errors = []
    for i, project in enumerate(project_records):
        members = groups[i]
        students = sorted(
            (pool[j] for j in members if pool[j]["role"] == "student"),
            key=lambda r: r["id"],
        )
        teachers = sorted(
            (pool[j] for j in members if pool[j]["role"] == "teacher"),
            key=lambda r: r["id"],
        )
        coverage = _group_vector([pool[j]["vector"] for j in members])
        error = _h_error(targets[i], _covered(pool, members, attrs), attrs)
        errors.append(error)
        sum_d = weighted = None
        if s1_stats is not None and i in s1_stats:
            sum_d, weighted = s1_stats[i]
        first_teacher = teachers[0] if teachers else None
        result_projects.append(
            {
                "project_id": project["id"],
                "name": project["name"],
                "teacher_id": first_teacher["id"] if first_teacher else None,
                "teacher_name": first_teacher["name"] if first_teacher else None,
                "teachers": [
                    {"teacher_id": t["id"], "name": t["name"]} for t in teachers
                ],
                "students": [
                    {"student_id": s["id"], "name": s["name"]} for s in students
                ],
                "coverage": {
                    skill: round(value, 3) for skill, value in coverage.items()
                },
                "error": round(error, 4),
                "sum_d": round(sum_d, 4) if sum_d is not None else None,
                "weighted_sum": (round(weighted, 4) if weighted is not None else None),
            }
        )

    unassigned_students = [
        {"student_id": r["id"], "name": r["name"]}
        for j, r in enumerate(pool)
        if j not in assigned and r["role"] == "student"
    ]
    unassigned_teachers = [
        {"teacher_id": r["id"], "name": r["name"]}
        for j, r in enumerate(pool)
        if j not in assigned and r["role"] == "teacher"
    ]
    students_total = sum(1 for r in pool if r["role"] == "student")
    teachers_total = sum(1 for r in pool if r["role"] == "teacher")
    students_assigned = sum(1 for j in assigned if pool[j]["role"] == "student")
    teachers_assigned = sum(1 for j in assigned if pool[j]["role"] == "teacher")

    return {
        "case": case,
        "solver": solver,
        "seed": cfg["seed"],
        "noise_scale": cfg["noise_scale"],
        "attributes": attrs,
        "projects": result_projects,
        "unassigned_students": unassigned_students,
        "unassigned_teachers": unassigned_teachers,
        "students_total": students_total,
        "students_assigned": students_assigned,
        "teachers_total": teachers_total,
        "teachers_assigned": teachers_assigned,
        "max_error": round(max(errors) if errors else 0.0, 4),
        "max_error_noisy": (round(noisy_h, 4) if noisy_h is not None else None),
        "warnings": warnings,
    }


def _empty_result(cfg: dict) -> dict:
    return {
        "case": None,
        "solver": "exact",
        "seed": cfg["seed"],
        "noise_scale": cfg["noise_scale"],
        "attributes": [],
        "projects": [],
        "unassigned_students": [],
        "unassigned_teachers": [],
        "students_total": 0,
        "students_assigned": 0,
        "teachers_total": 0,
        "teachers_assigned": 0,
        "max_error": 0.0,
        "max_error_noisy": None,
        "warnings": [],
    }


def run_distribution(
    students: list[dict],
    teachers: list[dict],
    projects: list[dict],
    settings: dict | None = None,
) -> dict:
    """Распределяет студентов и преподавателей по проектам.

    Выбирает сценарий автоматически: один проект без флагов покрытия
    даёт сценарий 1, несколько проектов без флагов сценарий 2, любой
    флаг покрытия сценарий 3. Невалидные настройки заменяются
    значениями по умолчанию."""
    cfg = _normalize_settings(settings)
    project_records = [_record(entity) for entity in projects]
    if not project_records:
        return _empty_result(cfg)

    attrs = sorted({key for record in project_records for key in record["vector"]})
    targets = [
        {key: record["vector"].get(key, 0.0) for key in attrs}
        for record in project_records
    ]

    pool = []
    for entity in students:
        pool.append({**_record(entity), "role": "student"})
    for entity in teachers:
        pool.append({**_record(entity), "role": "teacher"})
    for index, record in enumerate(pool):
        record["_i"] = index
        record["pvec"] = {
            key: record["vector"][key]
            for key in attrs
            if record["vector"].get(key, 0.0) > 0
        }

    K = len(project_records)
    n_students = sum(1 for r in pool if r["role"] == "student")
    n_teachers = sum(1 for r in pool if r["role"] == "teacher")
    raw_limits = [_clamp_limit(_project_limits(p)) for p in projects]
    max_projects = cfg["max_projects_per_teacher"]

    student_demand = sum(limit[0] for limit in raw_limits)
    teacher_demand = sum(limit[2] for limit in raw_limits)
    student_capacity = min(
        n_students,
        sum(limit[1] if limit[1] is not None else n_students for limit in raw_limits),
    )
    teacher_capacity = min(
        n_teachers * max_projects,
        sum(limit[3] for limit in raw_limits),
    )
    feasible = student_demand <= student_capacity and teacher_demand <= teacher_capacity
    if feasible:
        pred_limits = raw_limits
        enforce_mins = True
    else:
        pred_limits = [(0, limit[1], 0, limit[3]) for limit in raw_limits]
        enforce_mins = False

    has_cover = cfg["cover_all_students"] or cfg["cover_all_teachers"]
    warnings: list[str] = []
    s1_stats = None
    noisy_h = None
    solver = "exact"

    if K == 1 and not has_cover:
        case = 1
        limit = list(raw_limits[0])
        limit[0] = min(limit[0], n_students)
        limit[2] = min(limit[2], n_teachers, limit[3])
        student_idx = [i for i, r in enumerate(pool) if r["role"] == "student"]
        teacher_idx = [i for i, r in enumerate(pool) if r["role"] == "teacher"]
        members, solver = _single_solve(
            pool, student_idx, teacher_idx, targets[0], attrs, tuple(limit)
        )
        groups = [members]
        covered = _covered(pool, members, attrs)
        total, weighted = _s1_stats(targets[0], covered, attrs)
        s1_stats = {0: (total, weighted)}
    else:
        case = 3 if has_cover else 2
        groups, solver = _multi_solve(
            pool,
            K,
            attrs,
            targets,
            pred_limits,
            enforce_mins,
            max_projects,
        )
        if case == 3:
            groups, noisy_h, unplaced = _solve_cover(
                pool, groups, attrs, targets, pred_limits, cfg
            )
            if unplaced:
                warnings.append(
                    "Не удалось разместить исполнителей из-за "
                    f"ограничений размера: {len(unplaced)}"
                )

    warnings.extend(_limit_warnings(project_records, groups, pool, raw_limits))

    return _build_result(
        project_records,
        projects,
        groups,
        pool,
        attrs,
        targets,
        case,
        solver,
        cfg,
        warnings,
        s1_stats,
        noisy_h,
    )
