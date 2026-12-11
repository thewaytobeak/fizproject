"""Pytest fixtures: isolated SQLite database per test session + direct seed helpers."""
import os
from pathlib import Path

import pytest

os.environ["DATABASE_URL"] = "sqlite:///./data/test_app.db"

import app.db as appdb
from app.db import Base
from app.security import hash_password

TEST_DB = Path("./data/test_app.db")


@pytest.fixture(scope="session", autouse=True)
def test_engine():
    engine = appdb.engine
    import app.models  # noqa: F401

    Base.metadata.create_all(engine)
    appdb.SessionLocal.configure(bind=engine, expire_on_commit=False)
    yield engine
    engine.dispose()
    TEST_DB.unlink(missing_ok=True)


@pytest.fixture()
def client(test_engine):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as http:
        yield http
    from app.db import SessionLocal

    with SessionLocal() as session:
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()


@pytest.fixture()
def direct_db(test_engine):
    from app.db import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        with SessionLocal() as cleanup:
            for table in reversed(Base.metadata.sorted_tables):
                cleanup.execute(table.delete())
            cleanup.commit()


@pytest.fixture()
def seeded_users(direct_db):
    """admin / moderator / teacher / two active students / one pending."""
    from app.models import Group, Lab, User

    def make_user(**kwargs):
        user = User(**kwargs)
        direct_db.add(user)
        direct_db.flush()
        return user

    from app.services.lab_configs import lab_meta_for_db

    admin = make_user(
        role="admin", login="admin", password_hash=hash_password("admin123"),
        last_name="Иванов", first_name="Админ", status="active",
    )
    moderator = make_user(
        role="moderator", login="moderator", password_hash=hash_password("moderator123"),
        last_name="Смирнов", first_name="Модератор", status="active",
    )
    teacher = make_user(
        role="teacher", login="ivan.petrov", password_hash=hash_password("teacher123"),
        last_name="Петров", first_name="Иван", middle_name="Сергеевич",
        status="active", selectable_for_students=True,
    )
    group = Group(name="ФТ-210051")
    direct_db.add(group)
    direct_db.flush()
    student = make_user(
        role="student", login="student1", password_hash=hash_password("student123"),
        last_name="Кузнецов", first_name="Алексей", group_id=group.id,
        teacher_id=teacher.id, status="active", consent_pd=True,
    )
    student2 = make_user(
        role="student", login="student2", password_hash=hash_password("student123"),
        last_name="Михеев", first_name="Борис", group_id=group.id,
        teacher_id=teacher.id, status="active", consent_pd=True,
    )
    make_user(
        role="student", login="student3", password_hash=hash_password("student123"),
        last_name="Орлова", first_name="Вера", group_id=group.id,
        teacher_id=teacher.id, status="pending", consent_pd=True,
    )
    for meta in lab_meta_for_db():
        lab = Lab(**meta)
        direct_db.add(lab)
    direct_db.commit()
    direct_db.refresh(student)
    direct_db.refresh(teacher)
    direct_db.refresh(moderator)
    direct_db.refresh(admin)
    direct_db.refresh(student2)
    return {"admin": admin, "moderator": moderator, "teacher": teacher, "student": student, "student2": student2}


def login(client, login_name: str, password: str) -> str:
    response = client.post("/auth/login", json={"login": login_name, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
