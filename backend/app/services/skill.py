from typing import Any

from app.core.db import FileStatus, RustfsObjectDB, SkillDB
from fastapi import HTTPException, status
from sqlalchemy.orm import Session


def fetch_skills(db: Session) -> list[SkillDB]:
    return db.query(SkillDB).order_by(SkillDB.name).all()


def create_skill(db: Session, name: str) -> SkillDB:
    name = name.strip()
    existing = db.query(SkillDB).filter(SkillDB.name.ilike(name)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Навык с таким названием уже существует",
        )

    skill_db = SkillDB(name=name)
    db.add(skill_db)
    db.commit()
    db.refresh(skill_db)
    return skill_db


def delete_skill(db: Session, skill_id: int) -> None:
    skill_db = db.query(SkillDB).filter(SkillDB.id == skill_id).first()
    if skill_db is None:
        raise HTTPException(status_code=404, detail="Навык не найден")
    db.delete(skill_db)
    db.commit()


def _normalized_skill_name(raw_name: Any) -> str | None:
    if not isinstance(raw_name, str):
        return None
    name = " ".join(raw_name.split())[:64]
    return name or None


def _extracted_skill_names(db: Session) -> tuple[int, set[str]]:
    objects = (
        db.query(RustfsObjectDB)
        .filter(RustfsObjectDB.status == FileStatus.EXTRACTED)
        .all()
    )
    names: set[str] = set()

    for rustfs_object in objects:
        feature_set = rustfs_object.feature_set
        skills = feature_set.get("skills") if isinstance(feature_set, dict) else None
        if not isinstance(skills, dict):
            continue
        for raw_name in skills:
            name = _normalized_skill_name(raw_name)
            if name is not None:
                names.add(name.lower())

    return len(objects), names


def sync_skills_with_extracted_objects(db: Session) -> dict[str, Any]:
    objects_count, actual_names = _extracted_skill_names(db)
    deleted_names: list[str] = []

    for skill in db.query(SkillDB).all():
        name = _normalized_skill_name(skill.name)
        if name is None or name.lower() not in actual_names:
            deleted_names.append(skill.name)
            db.delete(skill)

    db.commit()
    return {
        "objects_count": objects_count,
        "skills_count": len(actual_names),
        "deleted_count": len(deleted_names),
        "deleted_skills": sorted(deleted_names),
    }
