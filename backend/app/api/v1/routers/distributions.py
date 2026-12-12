from datetime import datetime
from typing import Any

from app.core.config import settings
from app.core.database import get_db
from app.core.db import DistributionStatus, UserDB
from app.services import distribution as distribution_service
from app.services.get_user import get_current_user
from app.services.masking import mask_person_names
from app.services.worker_auth import require_worker_token
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/distributions",
    tags=["Distributions"],
    dependencies=[Depends(get_current_user)],
)


class DistributionRequest(BaseModel):
    name: str
    selected_project_ids: list[int] = Field(default_factory=list)
    selected_student_ids: list[int] = Field(default_factory=list)
    selected_teacher_ids: list[int] = Field(default_factory=list)
    settings_set: dict[str, Any] | None = None

    @field_validator("name")
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise HTTPException(
                status_code=400, detail="Название не должно быть пустым"
            )
        if len(value) > 255:
            raise HTTPException(
                status_code=400,
                detail="Название не должно превышать 255 символов",
            )
        return value


class UpdateDistributionRequest(BaseModel):
    name: str | None = None
    selected_project_ids: list[int] | None = None
    selected_student_ids: list[int] | None = None
    selected_teacher_ids: list[int] | None = None
    settings_set: dict[str, Any] | None = None

    @field_validator("name")
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise HTTPException(
                status_code=400, detail="Название не должно быть пустым"
            )
        if len(value) > 255:
            raise HTTPException(
                status_code=400,
                detail="Название не должно превышать 255 символов",
            )
        return value


class DistributionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    name: str
    status: DistributionStatus
    selected_project_ids: list[int]
    selected_student_ids: list[int]
    selected_teacher_ids: list[int]
    settings_set: dict[str, Any]
    result_set: dict[str, Any] | list[Any]
    model_version: str
    updated_at: datetime

    @field_validator("result_set")
    def mask_result_names(cls, value):
        return mask_person_names(value)


class DistributionListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: DistributionStatus
    student_count: int = Field(validation_alias="selected_student_ids")
    project_count: int = Field(validation_alias="selected_project_ids")
    teacher_count: int = Field(validation_alias="selected_teacher_ids")
    updated_at: datetime

    @field_validator("student_count", "project_count", "teacher_count", mode="before")
    @classmethod
    def count_ids(cls, value: list[int] | None) -> int:
        return len(value or [])


class DistributionListResponse(BaseModel):
    data: list[DistributionListItemResponse]


class MessageResponse(BaseModel):
    success: bool
    detail: str


@router.post("/", response_model=DistributionResponse)
async def create_distribution(
    request: DistributionRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distribution_db = distribution_service.create_distribution(
        db=db,
        user_id=user.id,
        name=request.name,
        project_ids=request.selected_project_ids,
        student_ids=request.selected_student_ids,
        teacher_ids=request.selected_teacher_ids,
        settings=request.settings_set,
    )
    return DistributionResponse.model_validate(distribution_db)


@router.get("/", response_model=DistributionListResponse)
async def get_distributions(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distributions = distribution_service.fetch_distributions_by_user_id(
        db=db,
        user_id=user.id,
    )
    return DistributionListResponse(
        data=[
            DistributionListItemResponse.model_validate(distribution)
            for distribution in distributions
        ]
    )


@router.get("/{distribution_id}", response_model=DistributionResponse)
async def get_distribution(
    distribution_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distribution_db = distribution_service.fetch_distribution_by_id(
        db=db,
        distribution_id=distribution_id,
        user_id=user.id,
    )
    return DistributionResponse.model_validate(distribution_db)


@router.patch("/{distribution_id}", response_model=DistributionResponse)
async def update_distribution(
    distribution_id: int,
    request: UpdateDistributionRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distribution_db = distribution_service.update_distribution_by_id(
        db=db,
        distribution_id=distribution_id,
        user_id=user.id,
        name=request.name,
        project_ids=request.selected_project_ids,
        student_ids=request.selected_student_ids,
        teacher_ids=request.selected_teacher_ids,
        settings=request.settings_set,
    )
    return DistributionResponse.model_validate(distribution_db)


@router.delete("/{distribution_id}", response_model=MessageResponse)
async def delete_distribution(
    distribution_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distribution_service.delete_distribution_by_id(
        db=db,
        distribution_id=distribution_id,
        user_id=user.id,
    )
    return MessageResponse(detail="Распределение успешно удалено!", success=True)


worker_router: APIRouter = APIRouter(
    prefix="/internal/distributions",
    tags=["Workers"],
    dependencies=[Depends(require_worker_token(settings.KAFKA_DIST_ACCESS_TOKEN))],
)


class DistributionEntityResponse(BaseModel):
    id: int
    name: str
    skills_set: dict[str, Any]
    constraints_set: dict[str, Any] | None = None
    user_id: int | None = None
    owner_name: str | None = None


class DistributionEntitiesResponse(BaseModel):
    students: list[DistributionEntityResponse]
    teachers: list[DistributionEntityResponse]
    projects: list[DistributionEntityResponse]
    settings: dict[str, Any] = Field(default_factory=dict)


@worker_router.get(
    "/{distribution_id}/entities",
    response_model=DistributionEntitiesResponse,
)
async def get_distribution_entities(
    distribution_id: int,
    db: Session = Depends(get_db),
):
    """Отдаёт сущности распределения с их skills_set.

    Используется воркером distribution для расчёта,
    без cookie-авторизации."""
    entities = distribution_service.fetch_distribution_entities(
        db=db, distribution_id=distribution_id
    )
    return DistributionEntitiesResponse(**entities)


@worker_router.post(
    "/{distribution_id}/result",
    response_model=MessageResponse,
)
async def apply_distribution_result_endpoint(
    distribution_id: int,
    payload: dict[str, Any],
):
    """Принимает результат расчёта от воркера distribution
    и записывает его в базу данных."""
    payload["distribution_id"] = distribution_id
    success = distribution_service.apply_distribution_result(payload)
    return MessageResponse(detail="Результат принят", success=success)


@router.post("/{distribution_id}/run", response_model=DistributionResponse)
async def run_distribution(
    distribution_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    distribution_db = distribution_service.run_distribution(
        db=db,
        distribution_id=distribution_id,
        user_id=user.id,
    )
    return DistributionResponse.model_validate(distribution_db)
