import math
from typing import Any

from app.core.database import SessionLocal
from app.core.db import (
    DistributionDB,
    DistributionStatus,
    ProjectDB,
    StudentDB,
    UserDB,
)
from app.services import kafka
from fastapi import HTTPException
from fastapi import status as http_status
from sqlalchemy.orm import Session, load_only


def _unique_ids(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def normalize_distribution_settings(raw: Any) -> dict[str, Any]:
    """Приводит настройки распределения к валидному виду.

    Невалидные значения заменяются значениями по умолчанию, совпадающими
    с поведением модели в воркере."""
    raw = raw if isinstance(raw, dict) else {}

    noise_scale = raw.get("noise_scale", 0.1)
    try:
        noise_scale = float(noise_scale)
    except (TypeError, ValueError):
        noise_scale = 0.1
    if not math.isfinite(noise_scale) or not 0.0 <= noise_scale <= 1.0:
        noise_scale = 0.1

    seed = raw.get("seed")
    if isinstance(seed, bool):
        seed = None
    else:
        try:
            seed = int(seed)
        except (TypeError, ValueError):
            seed = None

    max_projects = raw.get("max_projects_per_teacher", 1)
    if isinstance(max_projects, bool):
        max_projects = 1
    else:
        try:
            max_projects = int(max_projects)
        except (TypeError, ValueError):
            max_projects = 1
    max_projects = max(max_projects, 1)

    algorithm = raw.get("algorithm", "matching-v6")
    if algorithm not in {"matching-v4", "matching-v5", "matching-v6"}:
        algorithm = "matching-v6"

    unbound_project_ids: list[int] = []
    raw_unbound = raw.get("unbound_project_ids")
    if isinstance(raw_unbound, list):
        for value in raw_unbound:
            parsed = _non_negative_int(value)
            if parsed is not None and parsed not in unbound_project_ids:
                unbound_project_ids.append(parsed)

    bound_project_teacher_ids: dict[int, int] = {}
    raw_bound = raw.get("bound_project_teacher_ids")
    if isinstance(raw_bound, dict):
        for raw_project_id, raw_teacher_id in raw_bound.items():
            project_id = _non_negative_int(raw_project_id)
            teacher_id = _non_negative_int(raw_teacher_id)
            if project_id is not None and teacher_id is not None:
                bound_project_teacher_ids[project_id] = teacher_id

    return {
        "cover_all_students": raw.get("cover_all_students") is True,
        "cover_all_teachers": raw.get("cover_all_teachers") is True,
        "noise_scale": noise_scale,
        "seed": seed,
        "max_projects_per_teacher": max_projects,
        "algorithm": algorithm,
        "unbound_project_ids": unbound_project_ids,
        "bound_project_teacher_ids": bound_project_teacher_ids,
    }


def _filter_bound_project_teachers(
    settings: dict[str, Any],
    project_ids: list[int],
    teacher_ids: list[int],
) -> dict[str, Any]:
    """Оставляет в настройках только привязки к выбранным проектам
    и преподавателям."""
    bindings = settings.get("bound_project_teacher_ids")
    if not bindings:
        return settings
    allowed_projects = set(project_ids)
    allowed_teachers = set(teacher_ids)
    settings["bound_project_teacher_ids"] = {
        project_id: teacher_id
        for project_id, teacher_id in bindings.items()
        if project_id in allowed_projects and teacher_id in allowed_teachers
    }
    return settings


def _validate_student_ids(db: Session, student_ids: list[int]) -> None:
    if not student_ids:
        return

    existing_ids = {
        row[0]
        for row in db.query(StudentDB.id).filter(StudentDB.id.in_(student_ids)).all()
    }
    missing_ids = [
        student_id for student_id in student_ids if student_id not in existing_ids
    ]
    if missing_ids:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=f"Студенты не найдены: {', '.join(map(str, missing_ids))}",
        )


def _validate_teacher_ids(db: Session, teacher_ids: list[int]) -> None:
    if not teacher_ids:
        return

    existing_ids = {
        row[0] for row in db.query(UserDB.id).filter(UserDB.id.in_(teacher_ids)).all()
    }
    missing_ids = [
        teacher_id for teacher_id in teacher_ids if teacher_id not in existing_ids
    ]
    if missing_ids:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=f"Преподаватели не найдены: {', '.join(map(str, missing_ids))}",
        )


def _validate_project_ids(
    db: Session,
    project_ids: list[int],
    user_id: int,
    teacher_ids: list[int],
) -> None:
    if not project_ids:
        return

    projects = (
        db.query(ProjectDB)
        .filter(ProjectDB.id.in_(project_ids))
        .options(load_only(ProjectDB.id, ProjectDB.user_id))
        .all()
    )
    projects_by_id = {project.id: project for project in projects}
    missing_ids = [
        project_id for project_id in project_ids if project_id not in projects_by_id
    ]
    if missing_ids:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=f"Проекты не найдены: {', '.join(map(str, missing_ids))}",
        )

    allowed_owner_ids = {user_id, *teacher_ids}
    forbidden_ids = [
        project_id
        for project_id in project_ids
        if projects_by_id[project_id].user_id not in allowed_owner_ids
    ]
    if forbidden_ids:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=f"Нет доступа к проектам: {', '.join(map(str, forbidden_ids))}",
        )


def _validate_distribution_selection(
    db: Session,
    user_id: int,
    project_ids: list[int],
    student_ids: list[int],
    teacher_ids: list[int],
) -> tuple[list[int], list[int], list[int]]:
    project_ids = _unique_ids(project_ids)
    student_ids = _unique_ids(student_ids)
    teacher_ids = _unique_ids(teacher_ids)

    _validate_student_ids(db, student_ids)
    _validate_teacher_ids(db, teacher_ids)
    _validate_project_ids(db, project_ids, user_id, teacher_ids)

    return project_ids, student_ids, teacher_ids


def fetch_distributions_by_user_id(
    db: Session,
    user_id: int,
) -> list[DistributionDB]:
    return (
        db.query(DistributionDB)
        .filter(DistributionDB.user_id == user_id)
        .options(
            load_only(
                DistributionDB.id,
                DistributionDB.name,
                DistributionDB.status,
                DistributionDB.selected_project_ids,
                DistributionDB.selected_student_ids,
                DistributionDB.selected_teacher_ids,
                DistributionDB.updated_at,
            )
        )
        .order_by(DistributionDB.updated_at.desc(), DistributionDB.id.desc())
        .all()
    )


def fetch_distribution_by_id(
    db: Session,
    distribution_id: int,
    user_id: int,
) -> DistributionDB:
    distribution = (
        db.query(DistributionDB)
        .filter(
            DistributionDB.id == distribution_id,
            DistributionDB.user_id == user_id,
        )
        .first()
    )
    if distribution is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Распределение не найдено",
        )
    return distribution


def create_distribution(
    db: Session,
    user_id: int,
    name: str,
    project_ids: list[int],
    student_ids: list[int],
    teacher_ids: list[int],
    settings: dict[str, Any] | None = None,
) -> DistributionDB:
    project_ids, student_ids, teacher_ids = _validate_distribution_selection(
        db=db,
        user_id=user_id,
        project_ids=project_ids,
        student_ids=student_ids,
        teacher_ids=teacher_ids,
    )

    distribution = DistributionDB(
        user_id=user_id,
        name=name,
        selected_project_ids=project_ids,
        selected_student_ids=student_ids,
        selected_teacher_ids=teacher_ids,
        settings_set=_filter_bound_project_teachers(
            normalize_distribution_settings(settings),
            project_ids,
            teacher_ids,
        ),
    )
    db.add(distribution)
    db.commit()
    db.refresh(distribution)
    return distribution


def update_distribution_by_id(
    db: Session,
    distribution_id: int,
    user_id: int,
    name: str | None = None,
    project_ids: list[int] | None = None,
    student_ids: list[int] | None = None,
    teacher_ids: list[int] | None = None,
    settings: dict[str, Any] | None = None,
) -> DistributionDB:
    distribution = fetch_distribution_by_id(db, distribution_id, user_id)

    if distribution.status != DistributionStatus.NOT_STARTED:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Редактировать можно только не начатое распределение",
        )

    new_project_ids = (
        project_ids
        if project_ids is not None
        else distribution.selected_project_ids or []
    )
    new_student_ids = (
        student_ids
        if student_ids is not None
        else distribution.selected_student_ids or []
    )
    new_teacher_ids = (
        teacher_ids
        if teacher_ids is not None
        else distribution.selected_teacher_ids or []
    )

    new_project_ids, new_student_ids, new_teacher_ids = (
        _validate_distribution_selection(
            db=db,
            user_id=user_id,
            project_ids=new_project_ids,
            student_ids=new_student_ids,
            teacher_ids=new_teacher_ids,
        )
    )

    if name is not None:
        distribution.name = name
    distribution.selected_project_ids = new_project_ids
    distribution.selected_student_ids = new_student_ids
    distribution.selected_teacher_ids = new_teacher_ids
    if settings is not None:
        distribution.settings_set = _filter_bound_project_teachers(
            normalize_distribution_settings(settings),
            new_project_ids,
            new_teacher_ids,
        )
    elif distribution.settings_set:
        distribution.settings_set = _filter_bound_project_teachers(
            normalize_distribution_settings(distribution.settings_set),
            new_project_ids,
            new_teacher_ids,
        )

    db.commit()
    db.refresh(distribution)
    return distribution


def delete_distribution_by_id(
    db: Session,
    distribution_id: int,
    user_id: int,
) -> None:
    distribution = fetch_distribution_by_id(db, distribution_id, user_id)
    db.delete(distribution)
    db.commit()


def _distribution_task_payload(distribution: DistributionDB) -> dict[str, Any]:
    return {
        "distribution_id": distribution.id,
        "selected_student_ids": distribution.selected_student_ids,
        "selected_teacher_ids": distribution.selected_teacher_ids,
        "selected_project_ids": distribution.selected_project_ids,
    }


def _send_distribution_task(distribution: DistributionDB) -> None:
    kafka.produce(
        kafka.settings.KAFKA_DIST_TASKS_TOPIC,
        _distribution_task_payload(distribution),
    )


def queue_not_started_distributions(db: Session) -> int:
    distributions = (
        db.query(DistributionDB)
        .filter(DistributionDB.status == DistributionStatus.NOT_STARTED)
        .options(
            load_only(
                DistributionDB.id,
                DistributionDB.status,
                DistributionDB.selected_project_ids,
                DistributionDB.selected_student_ids,
                DistributionDB.selected_teacher_ids,
            )
        )
        .all()
    )
    queued = 0
    for distribution in distributions:
        try:
            _send_distribution_task(distribution)
        except Exception as exc:
            print(
                f"[kafka] distribution tasks: не удалось отправить "
                f"{distribution.id}: {exc}",
                flush=True,
            )
            continue
        distribution.status = DistributionStatus.QUEUED
        queued += 1
    db.commit()
    return queued


def run_distribution(
    db: Session,
    distribution_id: int,
    user_id: int,
) -> DistributionDB:
    distribution = fetch_distribution_by_id(db, distribution_id, user_id)

    if distribution.status != DistributionStatus.NOT_STARTED:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Запустить можно только не начатое распределение",
        )

    try:
        _send_distribution_task(distribution)
    except Exception as exc:
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail=f"Не удалось отправить распределение в Kafka: {exc}",
        ) from exc

    distribution.status = DistributionStatus.QUEUED
    db.commit()
    db.refresh(distribution)
    return distribution


def fetch_distribution_entities(
    db: Session,
    distribution_id: int,
) -> dict[str, list[dict[str, Any]]]:
    """Отдаёт сущности распределения с их skills_set для воркера."""
    distribution = (
        db.query(DistributionDB)
        .filter(DistributionDB.id == distribution_id)
        .options(
            load_only(
                DistributionDB.id,
                DistributionDB.selected_project_ids,
                DistributionDB.selected_student_ids,
                DistributionDB.selected_teacher_ids,
                DistributionDB.settings_set,
            )
        )
        .first()
    )
    if distribution is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Распределение не найдено",
        )

    def by_selected_ids(
        model,
        ids: list[int],
        name_attr: str,
        columns: tuple,
        extra_fields: tuple[str, ...] = (),
    ):
        order = {entity_id: pos for pos, entity_id in enumerate(ids or [])}
        if not order:
            return []
        rows = (
            db.query(model)
            .filter(model.id.in_(list(order)))
            .options(load_only(*columns))
            .all()
        )
        rows.sort(key=lambda row: order[row.id])
        return [
            {
                "id": row.id,
                "name": getattr(row, name_attr),
                "skills_set": row.skills_set or {},
                **{field: getattr(row, field, None) for field in extra_fields},
            }
            for row in rows
        ]

    entities = {
        "students": by_selected_ids(
            StudentDB,
            distribution.selected_student_ids,
            "fullname",
            (StudentDB.id, StudentDB.fullname, StudentDB.skills_set),
        ),
        "teachers": by_selected_ids(
            UserDB,
            distribution.selected_teacher_ids,
            "fullname",
            (UserDB.id, UserDB.fullname, UserDB.skills_set),
        ),
        "projects": by_selected_ids(
            ProjectDB,
            distribution.selected_project_ids,
            "name",
            (
                ProjectDB.id,
                ProjectDB.name,
                ProjectDB.skills_set,
                ProjectDB.constraints_set,
                ProjectDB.user_id,
            ),
            ("constraints_set", "user_id"),
        ),
        "settings": distribution.settings_set or {},
    }

    projects = entities["projects"]
    owner_ids = {
        project["user_id"] for project in projects if project.get("user_id") is not None
    }
    owner_names = (
        {
            row.id: row.fullname
            for row in db.query(UserDB)
            .filter(UserDB.id.in_(owner_ids))
            .options(load_only(UserDB.id, UserDB.fullname))
            .all()
        }
        if owner_ids
        else {}
    )
    for project in projects:
        project["owner_name"] = owner_names.get(project.get("user_id"))

    return entities


def apply_distribution_result(payload: dict) -> bool:
    """Применяет результат от воркера distribution к базе данных."""
    db = SessionLocal()
    try:
        distribution_db = db.get(DistributionDB, payload["distribution_id"])
        if distribution_db is None:
            print(
                "[kafka] distribution result: distribution_result не найден",
                flush=True,
            )
            return True
        if payload.get("result_set") is not None:
            distribution_db.result_set = payload["result_set"]
        if payload.get("status"):
            distribution_db.status = DistributionStatus(payload["status"])
        if payload.get("model_version"):
            distribution_db.model_version = payload["model_version"]
        db.commit()
        return True
    except Exception as exc:
        print(
            f"[kafka] distribution result: ошибка при применении: {exc}",
            flush=True,
        )
        return False
    finally:
        db.close()
