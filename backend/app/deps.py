"""FastAPI dependencies: current user, role guards."""
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.messages import LOGIN_PENDING, NO_ACCESS, NOT_FOUND
from app.models import Lab, LabReport, User
from app.security import decode_token


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Требуется авторизация")
    token = authorization.removeprefix("Bearer ").strip()
    payload = decode_token(token, "access")
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Сессия недействительна, войдите заново")
    user = db.scalar(select(User).options(joinedload(User.group)).where(User.id == int(payload["sub"])))
    if user is None or user.status != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, LOGIN_PENDING)
    return user


CurrentUser = Depends(get_current_user)


def require_roles(*roles: str):
    def guard(user: User = CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
        return user

    return Depends(guard)


RoleAdmin = require_roles("admin")
RoleModerator = require_roles("moderator", "admin")
RoleTeacher = require_roles("teacher", "admin")
RoleStudent = require_roles("student")
RoleStaff = require_roles("teacher", "admin", "moderator")


def get_report_or_403(report_id: int, user: User, db: Session) -> LabReport:
    """Load a report enforcing: student → own, teacher → own students, admin/moderator → any."""
    report = db.get(LabReport, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if user.role == "student" and report.student_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    if user.role == "teacher" and report.teacher_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    return report


def get_lab_by_id(db: Session, lab_id: int) -> Lab:
    lab = db.get(Lab, lab_id)
    if lab is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return lab
