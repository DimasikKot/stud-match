from typing import Any
from urllib.parse import quote

from app.core.database import SessionLocal
from app.core.db import FileDB, FileStatus, RustfsObjectDB, StudentDB
from app.services import kafka as kafka_service
from app.services.masking import display_filename
from fastapi import HTTPException
from sqlalchemy.orm import Session, defer, load_only, selectinload
from starlette.concurrency import run_in_threadpool
from starlette.responses import StreamingResponse


def _content_disposition(disposition: str, filename: str) -> str:
    """Content-Disposition с поддержкой не-ASCII имён (RFC 5987)."""
    filename = display_filename(filename)
    return f"{disposition}; filename*=UTF-8''{quote(filename)}"


async def stream_rustfs_object(
    rustfs_object: RustfsObjectDB,
    filename: str,
    disposition: str,
    media_type: str,
) -> StreamingResponse:
    """Отдаёт объект из RustFS/S3 потоком."""
    from app.services.file import get_rustfs_object_file

    s3_response = await run_in_threadpool(get_rustfs_object_file, rustfs_object)
    body = s3_response["Body"]

    def iterator():
        try:
            while chunk := body.read(64 * 1024):
                yield chunk
        finally:
            body.close()

    headers = {
        "Content-Disposition": _content_disposition(disposition, filename),
    }
    content_length = s3_response.get("ContentLength")
    if content_length is not None:
        headers["Content-Length"] = str(content_length)

    return StreamingResponse(
        iterator(),
        media_type=media_type,
        headers=headers,
    )


def fetch_rustfs_objects(
    status: FileStatus | None, db: Session = None
) -> list[RustfsObjectDB]:
    if db is None:
        db = SessionLocal()
    query = (
        db.query(RustfsObjectDB)
        .order_by(RustfsObjectDB.model_version.desc())
        .options(
            defer(RustfsObjectDB.feature_set),
            selectinload(RustfsObjectDB.files)
            .selectinload(FileDB.students)
            .load_only(StudentDB.fullname),
        )
    )

    if status is not None:
        query = query.filter(RustfsObjectDB.status == status)
    return query.all()


def count_rustfs_objects(status: FileStatus | None, db: Session = None) -> int:
    if db is None:
        db = SessionLocal()
    query = db.query(RustfsObjectDB)
    if status is not None:
        query = query.filter(RustfsObjectDB.status == status)
    return query.count()


def fetch_rustfs_object_by_id(db: Session, rustfs_object_id: int) -> RustfsObjectDB:
    rustfs_object = db.get(RustfsObjectDB, rustfs_object_id)
    if rustfs_object is None:
        raise HTTPException(
            status_code=404, detail=f"Объект {rustfs_object_id} не найден"
        )
    return rustfs_object


def delete_rustfs_object(db: Session, rustfs_object_id: int) -> None:
    """Удаляет запись rustfs_objects вместе со связанными файлами
    и сам объект из S3."""
    from app.services.file import _delete_s3_object

    rustfs_object = fetch_rustfs_object_by_id(db, rustfs_object_id)
    object_key = rustfs_object.object_key
    bucket = rustfs_object.bucket

    db.delete(rustfs_object)
    db.commit()

    _delete_s3_object(object_key, bucket)


def delete_missing_objects(db: Session) -> int:
    """Удаляет записи rustfs_objects, для которых объекта нет в RustFS.

    Связанные записи files удаляются каскадом. Возвращает количество
    удалённых записей."""
    from app.services.file import s3_object_exists

    objects = (
        db.query(RustfsObjectDB)
        .options(
            load_only(
                RustfsObjectDB.id, RustfsObjectDB.object_key, RustfsObjectDB.bucket
            )
        )
        .all()
    )
    deleted = 0
    for rustfs_object in objects:
        if s3_object_exists(rustfs_object.object_key, rustfs_object.bucket):
            continue
        db.delete(rustfs_object)
        deleted += 1
    db.commit()
    return deleted


def queue_not_extracted_objects(
    db: Session, status: FileStatus = FileStatus.NOT_EXTRACTED
) -> int:
    """Отправляет все rustfs_objects со статусом NOT_EXTRACTED
    в топик features.tasks и переводит их в QUEUED."""
    objects = (
        db.query(RustfsObjectDB)
        .filter(RustfsObjectDB.status == status)
        .options(
            load_only(
                RustfsObjectDB.id,
                RustfsObjectDB.extension,
                RustfsObjectDB.status,
            )
        )
        .order_by(RustfsObjectDB.extension)
        .all()
    )
    queued = 0
    for rustfs_object in objects:
        try:
            kafka_service.produce(
                kafka_service.settings.KAFKA_FTRS_TASKS_TOPIC,
                {
                    "rustfs_object_id": rustfs_object.id,
                    "extension": rustfs_object.extension,
                },
            )
        except Exception as exc:
            print(
                f"[kafka] features tasks: не удалось отправить объект "
                f"{rustfs_object.id}: {exc}",
                flush=True,
            )
            continue
        rustfs_object.status = FileStatus.QUEUED
        queued += 1
    db.commit()
    return queued


def reset_features(db: Session, status: FileStatus = FileStatus.EXTRACTED) -> int:
    """Сбрасывает статус всех rustfs_objects на NOT_EXTRACTED."""
    objects = (
        db.query(RustfsObjectDB)
        .filter(RustfsObjectDB.status == status)
        .options(load_only(RustfsObjectDB.id, RustfsObjectDB.status))
        .all()
    )
    for rustfs_object in objects:
        rustfs_object.status = FileStatus.NOT_EXTRACTED
    db.commit()
    return len(objects)


def _sanitize_json_value(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, list):
        return [_sanitize_json_value(item) for item in value]
    if isinstance(value, dict):
        return {
            _sanitize_json_value(key): _sanitize_json_value(item)
            for key, item in value.items()
        }
    return value


def apply_feature_result(payload: dict) -> bool:
    """Применяет результат от воркера features к rustfs_objects."""
    db = SessionLocal()
    try:
        rustfs_object = db.get(RustfsObjectDB, payload["rustfs_object_id"])
        if rustfs_object is None:
            print(
                f"[kafka] features result: объект {payload['rustfs_object_id']} не найден",
                flush=True,
            )
            return True
        if payload.get("feature_set") is not None:
            rustfs_object.feature_set = _sanitize_json_value(payload["feature_set"])
        if payload.get("status"):
            rustfs_object.status = FileStatus(payload["status"])
        if payload.get("model_version"):
            rustfs_object.model_version = payload["model_version"]
        db.commit()
        return True
    except Exception as e:
        print(
            f"[kafka] features result: ошибка при применении результата: {e}",
            flush=True,
        )
        return False
    finally:
        db.close()


def update_rustfs_object(
    rustfs_object_id: int, db: Session, status: FileStatus | None = None
) -> bool:
    """Устанавливает статус для rustfs_object."""
    try:
        rustfs_object = db.get(RustfsObjectDB, rustfs_object_id)
        if rustfs_object is None:
            print(
                f"[kafka] features result: объект {rustfs_object_id} не найден",
                flush=True,
            )
            return True
        if status is not None:
            rustfs_object.status = status
        db.commit()
        return True
    except Exception as e:
        print(
            f"[kafka] features result: ошибка при обновлении статуса: {e}", flush=True
        )
        return False
    finally:
        db.close()
