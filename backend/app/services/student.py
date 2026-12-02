import math
from typing import Any, Literal

from app.core.db import FileDB, FileStatus, StudentDB
from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload


def fetch_student_db_by_id(db: Session, student_id: int):
    return db.query(StudentDB).filter(StudentDB.id == student_id).first()


def create_student_in_db(
    db: Session,
    fullname: str,
) -> StudentDB:
    student_db: StudentDB = StudentDB(fullname=fullname)

    db.add(student_db)
    db.commit()
    db.refresh(student_db)

    return student_db


def update_student_by_id(
    student_id: int,
    db: Session,
    new_fullname: str | None,
    new_skills_set: dict[str, Any] | None,
    new_model_version: str | None = None,
) -> StudentDB:
    student_db = fetch_student_db_by_id(db=db, student_id=student_id)

    if student_db is None:
        raise HTTPException(status_code=404, detail="студент не найден")

    if new_fullname is not None:
        student_db.fullname = new_fullname

    if new_skills_set is not None:
        student_db.skills_set = new_skills_set

    if new_model_version is not None:
        student_db.model_version = new_model_version

    db.commit()
    db.refresh(student_db)

    return student_db


_PROFILE_FILE_STATUSES = {
    FileStatus.EXTRACTED,
    FileStatus.APPLIED,
    FileStatus.DELETED_FROM_RUSTFS,
}


def _bounded_float(raw_value: Any) -> float | None:
    if isinstance(raw_value, bool):
        return None
    if isinstance(raw_value, str):
        try:
            raw_value = float(raw_value)
        except ValueError:
            return None
    if not isinstance(raw_value, (int, float)):
        return None

    value = float(raw_value)
    if not math.isfinite(value):
        return None
    return min(1.0, max(0.0, value))


def _skill_value(raw_value: Any) -> float | None:
    confidence = 1.0
    if isinstance(raw_value, dict):
        confidence_value = _bounded_float(raw_value.get("confidence", 1.0))
        raw_value = raw_value.get("value")
        if confidence_value is None:
            return None
        confidence = confidence_value

    value = _bounded_float(raw_value)
    if value is None:
        return None
    return round(value * (confidence**2), 2)


def _student_skills(student_db: StudentDB) -> dict[str, float]:
    skills: dict[str, float] = {}

    for file_db in student_db.files:
        rustfs_object = file_db.rustfs_object
        if rustfs_object.status not in _PROFILE_FILE_STATUSES:
            print(
                f"rustfs_object: {rustfs_object.id} status: {rustfs_object.status} skipped"
            )
            continue

        feature_set = rustfs_object.feature_set
        file_skills = (
            feature_set.get("skills") if isinstance(feature_set, dict) else None
        )
        if isinstance(file_skills, dict):
            skill_items = [file_skills]
        elif isinstance(file_skills, list):
            skill_items = [item for item in file_skills if isinstance(item, dict)]
        else:
            skill_items = []

        if not skill_items:
            print(f"rustfs_object: {rustfs_object.feature_set} skills has no dicts")
            continue

        for file_skills_dict in skill_items:
            for raw_name, raw_skill in file_skills_dict.items():
                if not isinstance(raw_name, str):
                    print(
                        f"rustfs_object: {rustfs_object.feature_set} skill name is not str"
                    )
                    continue
                name = " ".join(raw_name.split())[:64]
                value = _skill_value(raw_skill)
                if not name or value is None:
                    print(
                        f"rustfs_object: {rustfs_object.feature_set} skill value is None"
                    )
                    continue
                if value > skills.get(name, -1.0):
                    skills[name] = value

    return dict(sorted(skills.items()))


def create_student_profiles_in_db(db: Session) -> None:
    students = (
        db.query(StudentDB)
        .options(selectinload(StudentDB.files).selectinload(FileDB.rustfs_object))
        .all()
    )

    for student_db in students:
        student_db.skills_set = _student_skills(student_db)

    db.commit()


SortType = Literal[
    "fullname_asc",
    "fullname_desc",
]


def fetch_all_students(
    db: Session,
    sort: SortType | None = None,
    search: str | None = None,
) -> list[StudentDB]:
    """Получение списка студентов"""

    student_db = db.query(StudentDB)

    if search is not None:
        student_db = student_db.filter(StudentDB.fullname.ilike(f"%{search}%"))

    if sort == "fullname_asc":
        student_db = student_db.order_by(StudentDB.fullname.asc())
    elif sort == "fullname_desc":
        student_db = student_db.order_by(StudentDB.fullname.desc())

    return list(reversed(student_db.all()))


def delete_student_by_id(db: Session, student_id: int) -> None:
    student_db = fetch_student_db_by_id(db=db, student_id=student_id)
    if student_db is None:
        raise HTTPException(status_code=404, detail="студент не найден")
    db.delete(student_db)
    db.commit()
