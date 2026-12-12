import mimetypes
from datetime import timedelta
from typing import Any

from app.core.config import settings
from app.core.database import get_db
from app.core.db import FileStatus, RustfsObjectDB
from app.services import rustfs_object
from app.services.get_user import require_admin
from app.services.masking import display_filename, display_person_names
from app.services.worker_auth import require_worker_token
from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator
from pydantic.config import ConfigDict
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/rustfs-objects",
    tags=["Rustfs Objects"],
    dependencies=[Depends(require_admin)],
)


class RustfsObjectListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    size: int
    filename: str
    status: FileStatus
    model_version: str
    updated_at: str
    student_fullnames: list[str] = []

    @field_validator("student_fullnames")
    def mask_student_fullnames(cls, value):
        return display_person_names(value)


class RustfsObjectListResponseData(BaseModel):
    count: int
    data: list[RustfsObjectListResponse]


@router.get("/")
async def get_rustfs_objects(
    status: FileStatus | None = None,
    details: bool = False,
    db: Session = Depends(get_db),
):
    """Отдаёт количество rustfs_objects по статусу.

    С details=true отдаёт и сами объекты для админского интерфейса."""
    if not details:
        return RustfsObjectListResponseData(
            count=rustfs_object.count_rustfs_objects(status, db),
            data=[],
        )
    rustfs_objects_list = rustfs_object.fetch_rustfs_objects(status, db)
    return RustfsObjectListResponseData(
        count=len(rustfs_objects_list),
        data=[
            RustfsObjectListResponse(
                id=rustfs_object.id,
                size=rustfs_object.size,
                filename=display_filename(rustfs_object.filename),
                status=rustfs_object.status,
                model_version=rustfs_object.model_version,
                updated_at=(rustfs_object.updated_at + timedelta(hours=5)).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                student_fullnames=rustfs_object.student_fullnames,
            )
            for rustfs_object in rustfs_objects_list
        ],
    )


def _object_filename(rustfs_object_db: RustfsObjectDB) -> str:
    return rustfs_object_db.filename


class RustfsObjectFeaturesResponse(BaseModel):
    feature_set: dict[str, Any] | None = None
    model_version: str | None = None


@router.get(
    "/{rustfs_object_id}/features",
    response_model=RustfsObjectFeaturesResponse,
)
async def get_rustfs_object_features(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    """Отдаёт признаки объекта, запрашиваются лениво при наведении на tooltip."""
    rustfs_object_db = rustfs_object.fetch_rustfs_object_by_id(db, rustfs_object_id)
    return RustfsObjectFeaturesResponse(
        feature_set=rustfs_object_db.feature_set,
        model_version=rustfs_object_db.model_version,
    )


@router.get("/{rustfs_object_id}/view")
async def view_rustfs_object(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    """Просмотр объекта inline (браузер откроет его, не скачивая)."""
    rustfs_object_db = rustfs_object.fetch_rustfs_object_by_id(db, rustfs_object_id)
    filename = _object_filename(rustfs_object_db)
    content_type, _ = mimetypes.guess_type(filename)
    return await rustfs_object.stream_rustfs_object(
        rustfs_object_db,
        filename,
        "inline",
        content_type or "application/octet-stream",
    )


@router.get("/{rustfs_object_id}/download")
async def download_rustfs_object(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    """Скачивание объекта как вложения (attachment)."""
    rustfs_object_db = rustfs_object.fetch_rustfs_object_by_id(db, rustfs_object_id)
    filename = _object_filename(rustfs_object_db)
    content_type, _ = mimetypes.guess_type(filename)
    return await rustfs_object.stream_rustfs_object(
        rustfs_object_db,
        filename,
        "attachment",
        content_type or "application/octet-stream",
    )


class MessageResponse(BaseModel):
    detail: str
    success: bool


@router.delete(
    "/{rustfs_object_id}",
    response_model=MessageResponse,
    dependencies=[Depends(require_admin)],
)
def delete_rustfs_object(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    """Удаляет объект из RustFS вместе со всеми связанными файлами."""
    rustfs_object.delete_rustfs_object(db, rustfs_object_id)
    return MessageResponse(detail="Объект успешно удалён", success=True)


@router.post(
    "/delete-missing",
    response_model=MessageResponse,
    dependencies=[Depends(require_admin)],
)
def delete_missing_rustfs_objects(db: Session = Depends(get_db)):
    """Удаляет записи rustfs_objects, для которых объекта нет в RustFS."""
    count = rustfs_object.delete_missing_objects(db)
    detail = f"Удалено несуществующих объектов: {count}" if count else "Ошибок нет"
    return MessageResponse(detail=detail, success=True)


@router.post(
    "/extract-features",
    response_model=MessageResponse,
    dependencies=[Depends(require_admin)],
)
def queue_feature_extraction(
    status: FileStatus = FileStatus.NOT_EXTRACTED,
    db: Session = Depends(get_db),
):
    """Ставит все rustfs_objects со статусом not_extracted
    в очередь features.tasks для воркера features."""
    count = rustfs_object.queue_not_extracted_objects(db, status)
    return MessageResponse(
        detail=f"В очередь отправлено объектов: {count}", success=True
    )


@router.post(
    "/reset-features",
    response_model=MessageResponse,
    dependencies=[Depends(require_admin)],
)
async def reset_features(
    status: FileStatus = FileStatus.EXTRACTED,
    db: Session = Depends(get_db),
):
    """Сбрасывает статус всех rustfs_objects на указанный."""
    count = rustfs_object.reset_features(db, status)
    return MessageResponse(detail=f"Сброшено статусов: {count}", success=True)


worker_router: APIRouter = APIRouter(
    prefix="/internal",
    tags=["Workers"],
    dependencies=[Depends(require_worker_token(settings.KAFKA_FTRS_ACCESS_TOKEN))],
)


@worker_router.get("/rustfs-objects/{rustfs_object_id}/content")
async def get_rustfs_object_content(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    """Отдаёт содержимое rustfs_objects по id.

    Используется воркером features для скачивания файла на обработку,
    без cookie-авторизации."""
    rustfs_object_db = rustfs_object.fetch_rustfs_object_by_id(db, rustfs_object_id)
    filename = _object_filename(rustfs_object_db)
    content_type, _ = mimetypes.guess_type(filename)
    return await rustfs_object.stream_rustfs_object(
        rustfs_object_db,
        filename,
        "attachment",
        content_type or "application/octet-stream",
    )


@worker_router.get("/rustfs-objects/{rustfs_object_id}")
async def update_rustfs_object_status(
    rustfs_object_id: int,
    db: Session = Depends(get_db),
):
    rustfs_object_db = rustfs_object.fetch_rustfs_object_by_id(db, rustfs_object_id)
    previous_status = rustfs_object_db.status.value if rustfs_object_db.status else None
    model_version = rustfs_object_db.model_version
    success = rustfs_object.update_rustfs_object(
        rustfs_object_id, db, FileStatus.EXTRACTING
    )
    return {
        "detail": "Статус обновлен",
        "success": success,
        "status": previous_status,
        "model_version": model_version,
    }


@worker_router.post(
    "/rustfs-objects/{rustfs_object_id}/result",
    response_model=MessageResponse,
)
async def apply_feature_result_endpoint(
    rustfs_object_id: int,
    payload: dict[str, Any],
):
    """Принимает результат извлечения признаков от воркера features
    и записывает его в rustfs_objects."""
    payload["rustfs_object_id"] = rustfs_object_id
    success = rustfs_object.apply_feature_result(payload)
    return MessageResponse(detail="Результат принят", success=success)
