from typing import Any, Literal

from app.core.db import ProjectDB, UserDB
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, load_only


def is_owner_of_project(project_id: int, user_id: int, db: Session) -> None:
    """Проверяет, является ли пользователь владельцем проекта"""

    project_db = (
        db.query(ProjectDB)
        .filter(ProjectDB.id == project_id)
        .options(load_only(ProjectDB.user_id))
        .first()
    )

    if project_db is None:
        raise HTTPException(status_code=404, detail=f"Проект {project_id} не найден")

    if project_db.user_id != user_id:
        raise HTTPException(
            status_code=403, detail=f"Нет доступа к проекту {project_id}"
        )


SortType = Literal[
    "name_asc",
    "name_desc",
    "updated_at_asc",
    "updated_at_desc",
]

_CONSTRAINTS_FORBIDDEN_KEYS = {"min_teachers", "max_teachers"}


def normalize_constraints_set(
    constraints_set: dict[str, Any] | None,
) -> dict[str, Any]:
    """Оставляет в ограничениях только валидные значения.

    Преподаватели не ограничиваются, поэтому ключи min_teachers и
    max_teachers удаляются. Пустые значения не сохраняются."""
    if not isinstance(constraints_set, dict):
        return {}
    return {
        key: value
        for key, value in constraints_set.items()
        if key not in _CONSTRAINTS_FORBIDDEN_KEYS and value is not None
    }


def create_project(
    user_id: int,
    db: Session,
    name: str,
    description: str,
    constraints_set: dict[str, Any] | None = None,
    skills_set: dict[str, Any] | None = None,
) -> ProjectDB:
    project_db: ProjectDB = ProjectDB(
        name=name,
        user_id=user_id,
        description=description,
        constraints_set=normalize_constraints_set(constraints_set),
        skills_set=skills_set if skills_set is not None else {},
    )

    user_exists = db.query(UserDB.id).filter(UserDB.id == user_id).first() is not None
    if not user_exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    db.add(project_db)
    db.commit()
    db.refresh(project_db)

    return project_db


def fetch_projects_by_user_id(
    user_id: int,
    db: Session,
    sort: SortType | None,
    search: str | None,
) -> list[ProjectDB]:
    """Получение списка проектов пользователя по его id"""

    projects_db = (
        db.query(ProjectDB)
        .filter(ProjectDB.user_id == user_id)
        .options(
            load_only(
                ProjectDB.id,
                ProjectDB.name,
                ProjectDB.description,
                ProjectDB.skills_set,
                ProjectDB.updated_at,
            )
        )
    )

    if search is not None:
        projects_db = projects_db.filter(ProjectDB.name.ilike(f"%{search}%"))

    if sort == "name_asc":
        projects_db = projects_db.order_by(ProjectDB.name.asc())
    elif sort == "name_desc":
        projects_db = projects_db.order_by(ProjectDB.name.desc())
    elif sort == "updated_at_asc":
        projects_db = projects_db.order_by(ProjectDB.updated_at.asc())
    elif sort == "updated_at_desc":
        projects_db = projects_db.order_by(ProjectDB.updated_at.desc())
    else:
        projects_db = projects_db.order_by(ProjectDB.id.desc())

    return projects_db.all()


def fetch_project_db_by_id(project_id: int, user_id: int, db: Session) -> ProjectDB:
    """Получение проекта по его id"""
    is_owner_of_project(project_id, user_id, db)
    project_db = db.query(ProjectDB).filter(ProjectDB.id == project_id).first()

    if not project_db:
        raise HTTPException(status_code=404, detail="Проект не найден")

    return project_db


def update_project_by_id(
    project_id: int,
    user_id: int,
    db: Session,
    new_name: str | None,
    new_description: str | None,
    new_constraints_set: dict[str, Any] | None = None,
    new_skills_set: dict[str, Any] | None = None,
    new_model_version: str | None = None,
) -> ProjectDB:
    project_db = fetch_project_db_by_id(project_id=project_id, user_id=user_id, db=db)

    if new_name is not None:
        project_db.name = new_name

    if new_description is not None:
        project_db.description = new_description

    if new_constraints_set is not None:
        project_db.constraints_set = normalize_constraints_set(new_constraints_set)

    if new_skills_set is not None:
        project_db.skills_set = new_skills_set

    if new_model_version is not None:
        project_db.model_version = new_model_version

    db.commit()
    db.refresh(project_db)

    return project_db


def delete_project_by_id(project_id: int, user_id: int, db: Session) -> None:
    project_db = fetch_project_db_by_id(project_id=project_id, user_id=user_id, db=db)
    db.delete(project_db)
    db.commit()
