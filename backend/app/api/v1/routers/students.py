from typing import Any

from app.core.database import get_db
from app.services.get_user import get_current_user, require_admin
from app.services.masking import (
    display_filename,
    display_person_name,
    display_person_names,
)
from app.services.student import (
    SortType,
    create_student_in_db,
    create_student_profiles_in_db,
    delete_student_by_id,
    fetch_all_students,
    fetch_student_db_by_id,
    update_student_by_id,
)
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy.orm import Session

router = APIRouter(prefix="/students", tags=["Students"])


class CreateStudentRequest(BaseModel):
    fullname: str

    @field_validator("fullname")
    def validate_fullname(cls, value):
        if len(value) > 255:
            raise HTTPException(
                status_code=400,
                detail="ФИО студента не должно превышать 255 символов",
            )
        return value


class CreateStudentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    fullname: str
    skills_set: dict[str, Any]
    model_version: str

    @field_validator("fullname")
    def mask_fullname(cls, value):
        return display_person_name(value)


@router.post(
    "/", response_model=CreateStudentResponse, dependencies=[Depends(require_admin)]
)
async def create_student(
    student: CreateStudentRequest,
    db: Session = Depends(get_db),
):
    student_db = create_student_in_db(db=db, fullname=student.fullname)
    return student_db


class GetListStudentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fullname: str
    has_empty_profile: bool = False

    @field_validator("fullname")
    def mask_fullname(cls, value):
        return display_person_name(value)


class GetListStudentsResponse(BaseModel):
    data: list[GetListStudentResponse]


def _list_student_response(student) -> GetListStudentResponse:
    return GetListStudentResponse(
        id=student.id,
        fullname=student.fullname,
        has_empty_profile=not student.skills_set,
    )


@router.get(
    "/",
    response_model=GetListStudentsResponse,
    dependencies=[Depends(get_current_user)],
)
async def get_all_students(
    sort: SortType | None = Query(
        None,
        description="Сортировка: fullname_asc, fullname_desc",
    ),
    search: str | None = Query(
        None,
        description="Поиск по ФИО студента",
    ),
    db: Session = Depends(get_db),
):
    students = fetch_all_students(db=db, sort=sort, search=search)
    return GetListStudentsResponse(
        data=[_list_student_response(student) for student in students]
    )


# Для каждого студента из его файлов строится цифровой профиль студента
@router.get(
    "/create-profiles",
    response_model=GetListStudentsResponse,
    dependencies=[Depends(require_admin)],
)
async def create_student_profiles(
    db: Session = Depends(get_db),
):
    create_student_profiles_in_db(db=db)
    students = fetch_all_students(db=db, sort=None, search=None)
    return GetListStudentsResponse(
        data=[_list_student_response(student) for student in students]
    )


class StudentFileResponse(BaseModel):
    id: int
    name: str
    size: int
    status: str
    zip_id: int
    other_student_fullnames: list[str] = []

    @field_validator("other_student_fullnames")
    def mask_other_fullnames(cls, value):
        return display_person_names(value)


class GetStudentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    fullname: str
    skills_set: dict[str, Any]
    model_version: str
    files: list[StudentFileResponse] = []

    @field_validator("fullname")
    def mask_fullname(cls, value):
        return display_person_name(value)


@router.get(
    "/{student_id}",
    response_model=GetStudentResponse,
    dependencies=[Depends(get_current_user)],
)
async def get_student(
    student_id: int,
    db: Session = Depends(get_db),
):
    student_db = fetch_student_db_by_id(db=db, student_id=student_id, with_files=True)
    if student_db is None:
        raise HTTPException(status_code=404, detail="студент не найден")
    files = [
        StudentFileResponse(
            id=file_db.id,
            name=display_filename(file_db.name),
            size=file_db.rustfs_object.size,
            status=file_db.rustfs_object.status.value,
            zip_id=file_db.zip_id,
            other_student_fullnames=file_db.other_student_fullnames,
        )
        for file_db in student_db.files
    ]
    return GetStudentResponse(
        id=student_db.id,
        fullname=student_db.fullname,
        skills_set=student_db.skills_set,
        model_version=student_db.model_version,
        files=files,
    )


class UpdateStudentRequest(CreateStudentRequest):
    model_config = ConfigDict(protected_namespaces=())

    skills_set: dict[str, Any] | None = None
    model_version: str | None = None


class UpdateStudentResponse(CreateStudentResponse):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    skills_set: dict[str, Any]
    model_version: str


@router.patch(
    "/{student_id}",
    response_model=UpdateStudentResponse,
    dependencies=[Depends(require_admin)],
)
async def update_student(
    student_id: int,
    student: UpdateStudentRequest,
    db: Session = Depends(get_db),
):
    student_db = update_student_by_id(
        student_id=student_id,
        db=db,
        new_fullname=student.fullname,
        new_skills_set=student.skills_set,
        new_model_version=student.model_version,
    )
    return UpdateStudentResponse.model_validate(student_db)


class GetEchoResponse(BaseModel):
    success: bool
    detail: str


@router.delete(
    "/{student_id}",
    response_model=GetEchoResponse,
    dependencies=[Depends(require_admin)],
)
async def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
):
    delete_student_by_id(db=db, student_id=student_id)
    return GetEchoResponse(detail="Студент успешно удален!", success=True)
