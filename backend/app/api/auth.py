"""Auth endpoints: register, login (with pending/blocked handling), refresh.


AuthProvider abstraction (LocalAuthProvider default, UrfuAuthProvider stub) per ТЗ 2.1.
"""
import datetime as dt
from typing import Protocol

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.messages import (
    CONSENT_REQUIRED,
    LOGIN_BLOCKED,
    LOGIN_PENDING,
    NO_ACCESS,
    PENDING_MODERATION,
)
from app.models import AuditLog, Group, User
from app.schemas import LoginIn, RefreshIn, RegisterIn, TokenPair, UserOut
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter()


class AuthProvider(Protocol):
    """Authentication provider seam (Local default / URFU stub)."""

    def authenticate(self, db: Session, login: str, password: str) -> User | None: ...


class LocalAuthProvider:
    """Login against local `users` table."""

    def authenticate(self, db: Session, login: str, password: str) -> User | None:
        user = db.scalar(select(User).where(User.login == login))
        if user is None or not verify_password(password, user.password_hash):
            return None
        return user


class UrfuAuthProvider(LocalAuthProvider):
    """URFU personal cabinet stub. Real LDAP/OAuth integration is out of MVP scope;


    falls back to the local provider so the interface stays exercisable.
    """

    def authenticate(self, db: Session, login: str, password: str) -> User | None:
        return super().authenticate(db, login, password)


def _provider() -> AuthProvider:
    return UrfuAuthProvider()


def _pair(user: User) -> TokenPair:
    access = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id, user.role)
    return TokenPair(access_token=access, refresh_token=refresh, role=user.role, user_id=user.id)


@router.post("/register", response_model=None, status_code=202)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    """Student self-registration; account remains pending until moderator approval."""
    exists = db.scalar(select(User).where(User.login == payload.login))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Логин уже занят")
    if not payload.consent_pd:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, CONSENT_REQUIRED)
    group = db.scalar(select(Group).where(Group.name == payload.group_name))
    if group is None:
        group = Group(name=payload.group_name)
        db.add(group)
        db.flush()
    teacher = db.get(User, payload.teacher_id)
    if teacher is None or teacher.role != "teacher" or not teacher.selectable_for_students:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Выберите преподавателя из списка")
    user = User(
        role="student",
        login=payload.login,
        password_hash=hash_password(payload.password),
        last_name=payload.last_name,
        first_name=payload.first_name,
        middle_name=payload.middle_name,
        group_id=group.id,
        teacher_id=teacher.id,
        status="pending",
        consent_pd=True,
        consent_at=dt.datetime.now(dt.UTC),
    )
    db.add(user)
    db.add(
        AuditLog(
            action="register",
            entity="user",
            payload_json={"login": payload.login, "group": payload.group_name},
        )
    )
    db.commit()
    out = UserOut.model_validate(user).model_dump()
    out["message"] = PENDING_MODERATION
    return out


@router.post("/login", response_model=TokenPair)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = _provider().authenticate(db, payload.login, payload.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль")
    if user.status == "pending":
        raise HTTPException(status.HTTP_403_FORBIDDEN, LOGIN_PENDING)
    if user.status == "blocked":
        raise HTTPException(status.HTTP_403_FORBIDDEN, LOGIN_BLOCKED)
    db.add(AuditLog(actor_id=user.id, action="login", entity="user", entity_id=user.id))
    db.commit()
    return _pair(user)


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshIn, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token, "refresh")
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Сессия недействительна, войдите заново")
    user = db.get(User, int(data["sub"]))
    if user is None or user.status != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    return _pair(user)
