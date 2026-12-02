from app.api.v1.routers import (
    distributions,
    files,
    healths,
    projects,
    rustfs_objects,
    skills,
    students,
    users,
    zips,
)
from fastapi import APIRouter

api_router: APIRouter = APIRouter()


# В пути лучше всегда делать множественное число, тк так легче писать фронтэнд
api_router.include_router(users.router)
api_router.include_router(skills.router)
api_router.include_router(students.router)
api_router.include_router(projects.router)
api_router.include_router(distributions.router)
api_router.include_router(distributions.internal_router)
api_router.include_router(rustfs_objects.router)
api_router.include_router(rustfs_objects.internal_router)
api_router.include_router(zips.router)
api_router.include_router(files.router)
api_router.include_router(healths.router)
