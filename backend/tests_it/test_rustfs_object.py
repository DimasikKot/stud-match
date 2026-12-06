import time
import uuid

import pytest
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.db import FileStatus, RustfsObjectDB, SkillDB
from app.services.rustfs_object import (
    _register_new_skills,
    fetch_rustfs_object_by_id,
    update_rustfs_object,
)
from fastapi import HTTPException

API = "/api/v1/rustfs-objects"


def _create_object(db, **overrides) -> RustfsObjectDB:
    defaults = {
        "object_key": f"pytest-{uuid.uuid4().hex}",
        "bucket": settings.RUSTFS_BUCKET,
        "extension": "txt",
        "size": 10,
        "status": FileStatus.NOT_EXTRACTED,
    }
    defaults.update(overrides)
    obj = RustfsObjectDB(**defaults)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@pytest.fixture()
def rustfs_object(db):
    obj = _create_object(db)
    obj_id = obj.id
    yield obj_id
    session = SessionLocal()
    try:
        row = session.get(RustfsObjectDB, obj_id)
        if row is not None:
            session.delete(row)
            session.commit()
    finally:
        session.close()


def test_fetch_rustfs_object_by_id_positive(db, rustfs_object):
    result = fetch_rustfs_object_by_id(db, rustfs_object)
    assert result.id == rustfs_object


def test_fetch_rustfs_object_by_id_not_found(db):
    with pytest.raises(HTTPException) as exc:
        fetch_rustfs_object_by_id(db, 999999999)
    assert exc.value.status_code == 404


def test_update_rustfs_object_sets_status(db, rustfs_object):
    # update_rustfs_object закрывает переданную сессию, поэтому даём отдельную
    session = SessionLocal()
    try:
        assert update_rustfs_object(rustfs_object, session, FileStatus.FAILED) is True
    finally:
        session.close()

    db.expire_all()
    obj = db.get(RustfsObjectDB, rustfs_object)
    assert obj.status == FileStatus.FAILED


def test_update_rustfs_object_missing_returns_true(db):
    session = SessionLocal()
    try:
        assert update_rustfs_object(999999999, session, FileStatus.FAILED) is True
    finally:
        session.close()


def test_register_new_skills_adds_only_new(db):
    unique_name = f"PytestSkill{uuid.uuid4().hex[:8]}"
    try:
        _register_new_skills(
            db,
            {"skills": {"Python": 1, unique_name: 1}},
        )
        names = {name for (name,) in db.query(SkillDB.name).all()}
        assert unique_name in names
    finally:
        db.query(SkillDB).filter(SkillDB.name == unique_name).delete()
        db.commit()


def test_register_new_skills_non_dict_skills_noop(db):
    _register_new_skills(db, {"skills": ["a"]})
    _register_new_skills(db, "not a dict")
    _register_new_skills(db, None)


def test_list_rustfs_objects_admin(admin_client, rustfs_object):
    response = admin_client.get(f"{API}/")
    assert response.status_code == 200, response.text
    ids = [item["id"] for item in response.json()["data"]]
    assert rustfs_object in ids


def test_list_rustfs_objects_forbidden_for_teacher(teacher):
    response = teacher["client"].get(f"{API}/")
    assert response.status_code == 403


def test_queue_not_extracted_objects_via_api(admin_client, db):
    obj = _create_object(db, status=FileStatus.NOT_EXTRACTED)
    try:
        response = admin_client.post(
            f"{API}/extract-features",
            params={"status": "not_extracted"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["success"] is True

        db.expire_all()
        db.refresh(obj)
        assert obj.status != FileStatus.NOT_EXTRACTED
    finally:
        db.delete(db.get(RustfsObjectDB, obj.id))
        db.commit()


def test_reset_features_via_api(admin_client, db):
    obj = _create_object(db, status=FileStatus.FAILED)
    try:
        response = admin_client.post(
            f"{API}/reset-features",
            params={"status": "failed"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["success"] is True

        deadline = time.time() + 15
        while time.time() < deadline:
            db.expire_all()
            db.refresh(obj)
            if obj.status == FileStatus.NOT_EXTRACTED:
                break
            time.sleep(0.5)
        assert obj.status == FileStatus.NOT_EXTRACTED
    finally:
        db.delete(db.get(RustfsObjectDB, obj.id))
        db.commit()
