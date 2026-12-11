"""Users endpoints: teachers list (public), moderator confirmation, admin CRUD-lite."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import RoleAdmin, RoleModerator
from app.messages import NOT_FOUND
from app.models import User
from app.schemas import TeacherOut, UserOut

router = APIRouter()


@router.get("/teachers", response_model=list[TeacherOut])
def list_teachers(db: Session = Depends(get_db)):
    """Public list of teachers selectable in student registration (list is maintained by admin)."""
    rows = db.scalars(
        select(User).where(User.role == "teacher", User.selectable_for_students.is_(True)).order_by(User.last_name)
    )
    return [TeacherOut(id=t.id, fio=t.fio) for t in rows]


@router.get("/pending", response_model=list[UserOut], dependencies=[RoleModerator])
def pending_students(db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.status == "pending", User.role == "student").order_by(User.created_at))
    return [UserOut.model_validate(u).model_copy(update={"group_name": u.group.name if u.group else None}) for u in rows]


@router.post("/{user_id}/confirm", response_model=UserOut, dependencies=[RoleModerator])
def confirm_student(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None or user.role != "student":
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    user.status = "active"
    db.commit()
    return UserOut.model_validate(user)


@router.post("/{user_id}/status", response_model=UserOut, dependencies=[RoleAdmin])
def set_status(user_id: int, payload: dict, db: Session = Depends(get_db)):
    """Admin may activate/block any account; status in {pending, active, blocked}."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    new_status = payload.get("status", "")
    if new_status not in {"pending", "active", "blocked"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Недопустимый статус")
    user.status = new_status
    db.commit()
    return UserOut.model_validate(user)
