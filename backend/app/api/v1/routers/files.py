from app.core.database import get_db
from app.core.db import FileDB
from app.services import file
from app.services.get_user import require_admin
from app.services.masking import (
    display_filename,
    display_person_name,
    display_person_names,
)
from fastapi import (
    APIRouter,
    Depends,
)
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy.orm import Session

router: APIRouter = APIRouter(
    prefix="/files", tags=["Files"], dependencies=[Depends(require_admin)]
)


class FileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    name: str
    size: int
    status: str
    zip_id: int
    student_fullname: str | None = None
    other_student_fullnames: list[str] = []

    @field_validator("student_fullname")
    def mask_student_fullname(cls, value):
        return display_person_name(value)

    @field_validator("other_student_fullnames")
    def mask_other_fullnames(cls, value):
        return display_person_names(value)


class FileListResponse(BaseModel):
    data: list[FileResponse]


class MessageResponse(BaseModel):
    success: bool
    detail: str


def _file_response(file_db: FileDB) -> FileResponse:
    rustfs_object = file_db.rustfs_object
    return FileResponse(
        id=file_db.id,
        name=display_filename(file_db.name),
        size=rustfs_object.size,
        status=rustfs_object.status.value,
        zip_id=file_db.zip_id,
        student_fullname=file_db.student_fullname,
        other_student_fullnames=file_db.other_student_fullnames,
    )


@router.get("/", response_model=FileListResponse, dependencies=[Depends(require_admin)])
def list_files(db: Session = Depends(get_db)):
    files = file.fetch_files(db)
    return FileListResponse(data=[_file_response(file) for file in files])


@router.get(
    "/duplicate-hash-different-extensions",
    response_model=FileListResponse,
    dependencies=[Depends(require_admin)],
)
def list_files_by_hash(db: Session = Depends(get_db)):
    files = file.fetch_files_duplicate_hash_and_different_extensions(db)
    return FileListResponse(data=[_file_response(file) for file in files])


class FileFeaturesResponse(BaseModel):
    feature_set: dict | None = None
    model_version: str | None = None


@router.get(
    "/{file_id}/features",
    response_model=FileFeaturesResponse,
    dependencies=[Depends(require_admin)],
)
def get_file_features(
    file_id: int,
    db: Session = Depends(get_db),
):
    """Отдаёт признаки файла, запрашиваются лениво при наведении на tooltip."""
    file_db = file.fetch_file_by_id(db, file_id)
    rustfs_object = file_db.rustfs_object
    return FileFeaturesResponse(
        feature_set=rustfs_object.feature_set,
        model_version=rustfs_object.model_version,
    )


@router.get("/{file_id}/view")
async def view_file(
    file_id: int,
    db: Session = Depends(get_db),
):
    """Просмотр файла inline (браузер откроет его, не скачивая)."""
    file_db = file.fetch_file_by_id(db, file_id)
    return await file.stream_file(file_db, "inline")


@router.get("/{file_id}/download")
async def download_file(
    file_id: int,
    db: Session = Depends(get_db),
):
    """Скачивание файла как вложения (attachment)."""
    file_db = file.fetch_file_by_id(db, file_id)
    return await file.stream_file(file_db, "attachment")


@router.delete(
    "/{file_id}", response_model=MessageResponse, dependencies=[Depends(require_admin)]
)
def delete_file(
    file_id: int,
    db: Session = Depends(get_db),
):
    file.delete_file_by_id(db, file_id)
    return MessageResponse(detail="Файл успешно удален из RustFS!", success=True)
