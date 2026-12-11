"""API routers aggregation."""
from fastapi import APIRouter

from app.api import admin, audit, auth, files, grading, labs_q, reports, users

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(labs_q.router, prefix="/labs", tags=["labs"])
api_router.include_router(reports.router, tags=["reports"])
api_router.include_router(grading.router, tags=["grading"])
api_router.include_router(files.router, prefix="/files", tags=["files"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])

__all__ = ["api_router"]
