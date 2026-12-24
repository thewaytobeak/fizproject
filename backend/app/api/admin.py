"""Admin endpoints: teachers, groups, moderation, audit."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.db import get_db
from app.deps import RoleAdmin, RoleModerator
from app.messages import NOT_FOUND
from app.models import AuditLog, Group, User
from app.schemas import AuditOut, TeacherCreateIn
from app.security import hash_password

router = APIRouter()


@router.post("/teachers", status_code=201, dependencies=[RoleAdmin])
def create_teacher(payload: TeacherCreateIn, db=Depends(get_db)):
    """Список вариантов для регистрации задается администратором."""
    exists = db.scalar(select(User).where(User.login == payload.login))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Логин уже занят")
    user = User(
        role="teacher",
        login=payload.login,
        password_hash=hash_password(payload.password),
        last_name=payload.last_name,
        first_name=payload.first_name,
        middle_name=payload.middle_name,
        status="active",
        selectable_for_students=True,
    )
    db.add(user)
    db.commit()
    return {"id": user.id, "fio": user.fio}


@router.get("/teachers", dependencies=[RoleAdmin])
def list_teachers(db=Depends(get_db)):
    rows = db.scalars(select(User).where(User.role == "teacher")).all()
    return [{"id": t.id, "login": t.login, "fio": t.fio, "selectable": t.selectable_for_students, "status": t.status} for t in rows]


@router.get("/groups", dependencies=[RoleAdmin])
def list_groups(db=Depends(get_db)):
    rows = db.scalars(select(Group).order_by(Group.name)).all()
    return [{"id": g.id, "name": g.name} for g in rows]


@router.post("/groups", status_code=201, dependencies=[RoleAdmin])
def create_group(payload: dict, db=Depends(get_db)):
    name = str(payload.get("name", "")).strip()
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Укажите название группы")
    exists = db.scalar(select(Group).where(Group.name == name))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Группа уже существует")
    group = Group(name=name)
    db.add(group)
    db.commit()
    return {"id": group.id, "name": group.name}


@router.get("/users", dependencies=[RoleAdmin])
def list_users(db=Depends(get_db)):
    rows = db.scalars(select(User).order_by(User.role, User.last_name)).all()
    return [
        {
            "id": u.id,
            "role": u.role,
            "login": u.login,
            "fio": u.fio,
            "status": u.status,
            "group": u.group.name if u.group else None,
            "teacher_id": u.teacher_id,
        }
        for u in rows
    ]


@router.get("/pending", dependencies=[RoleModerator])
def pending_students(db=Depends(get_db)):
    rows = db.scalars(select(User).where(User.status == "pending", User.role == "student")).all()
    return [{"id": u.id, "fio": u.fio, "login": u.login, "group": u.group.name if u.group else None} for u in rows]


@router.post("/users/{user_id}/confirm", dependencies=[RoleModerator])
def confirm_student(user_id: int, db=Depends(get_db)):
    user = db.get(User, user_id)
    if user is None or user.role != "student":
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    user.status = "active"
    db.add(AuditLog(actor_id=None, action="confirm_user", entity="user", entity_id=user_id))
    db.commit()
    return {"id": user.id, "status": user.status}


@router.get("/audit", response_model=list[AuditOut], dependencies=[RoleAdmin])
def last_audit(limit: int = 100, db=Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500))).all()
    return [AuditOut.model_validate(r) for r in rows]
