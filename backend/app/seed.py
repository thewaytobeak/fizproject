"""Seed script: admin, moderator, teachers, groups, students, labs, demo reports (ТЗ 4.1).

Run as `python -m app.seed` (idempotent).
"""
import datetime as dt

from sqlalchemy import func, select

from app.db import Base, SessionLocal, engine
from app.models import (
    AuditLog,
    AutosaveSnapshot,
    Group,
    Lab,
    LabReport,
    MLRun,
    ReportField,
    ReportFieldError,
    User,
)
from app.security import hash_password
from app.services.lab_configs import lab_meta_for_db


def _get_or_create_user(db, **kwargs) -> User:
    user = db.scalar(select(User).where(User.login == kwargs["login"]))
    if user is None:
        user = User(**kwargs)
        db.add(user)
        db.flush()
    return user


def _get_or_create_group(db, name: str) -> Group:
    group = db.scalar(select(Group).where(Group.name == name))
    if group is None:
        group = Group(name=name)
        db.add(group)
        db.flush()
    return group


def _seed_labs(db) -> None:
    for meta in lab_meta_for_db():
        lab = db.scalar(select(Lab).where(Lab.number == meta["number"]))
        if lab is None:
            db.add(Lab(**meta))
        else:
            lab.title = meta["title"]
            lab.is_active = meta["is_active"]
            lab.config_path = meta["config_path"]
            lab.description = meta.get("description")


class SeedContext:
    def __init__(self) -> None:
        self.db = SessionLocal()


def seed_demo_reports(db, teacher: User, lab_by_number: dict, students: list[User]) -> None:
    """Демо-отчеты ЛР 1 и ЛР 8: пусть студент 1 — корректный, студент 2 — с ошибками."""
    if not students or not teacher:
        return

    def report_for(student: User, lab: Lab) -> LabReport:
        report = db.scalar(
            select(LabReport).where(LabReport.student_id == student.id, LabReport.lab_id == lab.id)
        )
        if report is None:
            report = LabReport(student_id=student.id, lab_id=lab.id, status="draft", teacher_id=teacher.id)
            db.add(report)
            db.flush()
        return report

    def set_fields(report: LabReport, values: dict[str, object], measurement: set[str]) -> None:
        for key, value in values.items():
            existing = db.scalar(
                select(ReportField).where(ReportField.report_id == report.id, ReportField.field_key == key)
            )
            if existing is None:
                db.add(
                    ReportField(
                        report_id=report.id,
                        field_key=key,
                        field_type="text",
                        value_json={"value": value},
                        is_measurement=key in measurement,
                    )
                )
            else:
                existing.value_json = {"value": value}

    submitted_at = dt.datetime.now(dt.UTC) - dt.timedelta(hours=3)

    # ------- demo lab 1 report (student 1, consistent with sample data)
    s1, s2 = students[0], students[len(students) > 1 and 1 or 0]
    lab1 = lab_by_number.get(1)
    if lab1 is not None:
        report1 = report_for(s1, lab1)
        values1 = {
            "sample_number": 27,
            "mass_name": "Весы электронные цифровые ВК-300",
            "mass_limit": 300, "mass_limit_unit": "г", "mass_division": 0.01, "mass_division_unit": "г", "mass_theta": 0.005, "mass_theta_unit": "г",
            "dia_name": "Микрометр",
            "dia_limit": 25, "dia_limit_unit": "мм", "dia_division": 0.01, "dia_division_unit": "мм", "dia_theta": 0.004, "dia_theta_unit": "мм",
            "mass_m": 47.3, "theta_m_reading": 0.005,
            "d_1": 15.95, "d_2": 15.94, "d_3": 15.96, "d_4": 15.95, "d_5": 15.95,
            "theta_d_reading": 0.004,
            "h_1": 30.2, "h_2": 30.2, "h_3": 30.1, "h_4": 30.2, "h_5": 30.2,
            "theta_h_reading": 0.004,
            "delta_m": 0.0084, "d_mean": 15.95, "dia_sum": 0.0004, "s_d": 0.0044, "eps_d": 0.0123, "delta_d": 0.0129,
            "h_mean": 30.18, "height_sum": 0.008, "s_h": 0.0199, "eps_h": 0.0552, "delta_h": 0.0553,
            "density": 7831.5, "gamma": 0.0041, "delta_rho": 32.4,
            "conclusion": (
                "В работе измерены масса, диаметр и высота стального образца. На основе измерений "
                "определена плотность ρ = (7831 ± 32) кг/м³. Полученное значение соответствует стали "
                "(7500–7900 кг/м³). Главный вклад в общую погрешность дает погрешность измерения высоты."
            ),
        }
        measurement1 = {"sample_number", "mass_m", "theta_m_reading", "d_1", "d_2", "d_3", "d_4", "d_5",
                        "theta_d_reading", "h_1", "h_2", "h_3", "h_4", "h_5", "theta_h_reading"}
        set_fields(report1, values1, measurement1)
        report1.status = "submitted"
        report1.submitted_at = submitted_at
        db.add(ReportFieldError(report_id=report1.id, field_key="dia_sum", severity="yellow", source="auto", message="Сумма квадратов отклонений мала"))
        db.add(AutosaveSnapshot(report_id=report1.id, payload_json={"fields": values1}))
        db.add(MLRun(report_id=report1.id, kind="llm_conclusions", status="ok", payload_json={"demo": True}))
        db.add(MLRun(report_id=report1.id, kind="devices", status="ok", payload_json={"demo": True}))
        db.add(MLRun(report_id=report1.id, kind="calc", status="ok", payload_json={"demo": True}))
        db.add(MLRun(report_id=report1.id, kind="ann_graph", status="ok", payload_json={"demo": True, "skipped": True}))
        db.add(
            AuditLog(
                actor_id=s1.id, action="demo_seed", entity="lab_report", entity_id=report1.id, payload_json={"lab": 1}
            )
        )

    # ------- demo lab 8 report (student 2, «на проверке»)
    lab8 = lab_by_number.get(8)
    if lab8 is not None and len(students) > 1:
        report8 = report_for(s2, lab8)
        values8 = {
            "scale_name": "Весы электронные цифровые ВЭУ-200", "scale_limit": 200, "scale_limit_unit": "г",
            "scale_division": 0.002, "scale_division_unit": "г", "scale_theta": 0.005, "scale_theta_unit": "г",
            "vacuum_name": "Вакуумметр образцовый", "vacuum_limit": 102, "vacuum_limit_unit": "усл. ед.",
            "vacuum_division": 0.2, "vacuum_division_unit": "усл. ед.", "vacuum_theta": 0.4, "vacuum_theta_unit": "усл. ед.",
            "barometer_name": "Барометр ртутный чашечный", "barometer_limit": 1000, "barometer_limit_unit": "гПа",
            "barometer_division": 0.1, "barometer_division_unit": "гПа", "barometer_theta": 0.05, "barometer_theta_unit": "гПа",
            "thermometer_name": "Термометр ртутный", "thermometer_limit": 50, "thermometer_limit_unit": "°C",
            "thermometer_division": 0.2, "thermometer_division_unit": "°C", "thermometer_theta": 0.2, "thermometer_theta_unit": "°C",
            "flask_name": "Стеклянная колба", "flask_limit": 300, "flask_limit_unit": "см³",
            "flask_theta": 3, "flask_theta_unit": "см³",
            "label_c": "C", "label_k": "K", "label_a": "A", "label_b": "B",
            "mass_1": 112.35, "mass_2": 112.05, "theta_m_reading": 0.003,
            "pressure_1": 1005.0, "pressure_1_unit": "гПа", "pressure_diff": 92.0, "theta_p_reading": 0.2,
            "temperature": 296.0, "theta_t_reading": 0.2, "theta_p1_reading": 0.05,
            "pressure_1_factor": 981.5,
            "delta_mass": 0.0037, "delta_pressure_diff": 0.3, "delta_temperature": 0.3, "delta_pressure_1": 0.1,
            "molar_mass": 30.2, "density": 1.23, "gamma_m": 0.031, "delta_molar_mass": 0.9, "gamma_rho": 0.036, "delta_rho": 0.04,
            "conclusion": (
                "В работе определены молярная масса воздуха M = (30.2 ± 0.9) кг/моль и плотность "
                "ρ = (1.23 ± 0.04) кг/м³. Полученное значение сравнено с табличным 29 г/моль: "
                "расхождение 4% потому в пределах погрешности."
            ),
        }
        measurement8 = {
            "label_c", "label_k", "label_a", "label_b", "mass_1", "mass_2", "theta_m_reading",
            "pressure_1", "pressure_diff", "theta_p_reading", "temperature", "theta_t_reading", "theta_p1_reading",
        }
        set_fields(report8, values8, measurement8)
        report8.status = "submitted"
        report8.submitted_at = submitted_at
        db.add(AutosaveSnapshot(report_id=report8.id, payload_json={"fields": values8}))
    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)  # convenience for local dev; Alembic remains canonical
    db = SessionLocal()
    try:
        # ---- admins / moderator
        _get_or_create_user(
            db,
            role="admin",
            login="admin",
            password_hash=hash_password("admin123"),
            last_name="Иванов",
            first_name="Администратор",
            middle_name="Администраторович",
            status="active",
        )
        _get_or_create_user(
            db,
            role="moderator",
            login="moderator",
            password_hash=hash_password("moderator123"),
            last_name="Смирнов",
            first_name="Модератор",
            middle_name="Модератович",
            status="active",
        )

        # ---- teachers (ТЗ: список и пароли задает администратор)
        teacher1 = _get_or_create_user(
            db,
            role="teacher",
            login="ivan.petrov",
            password_hash=hash_password("teacher1"),
            last_name="Петров",
            first_name="Иван",
            middle_name="Сергеевич",
            status="active",
            selectable_for_students=True,
        )
        _get_or_create_user(
            db,
            role="teacher",
            login="olga.sitelova",
            password_hash=hash_password("teacher2"),
            last_name="Сителова",
            first_name="Ольга",
            middle_name="Николаевна",
            status="active",
            selectable_for_students=True,
        )

        # ---- groups
        group_a = _get_or_create_group(db, "ФТ-210051")
        group_b = _get_or_create_group(db, "Х-120001")

        # ---- labs (1 & 8 active; 2–7 stubs; 9 config stub)
        _seed_labs(db)
        db.flush()
        lab_by_number = {lab.number: lab for lab in db.scalars(select(Lab)).all()}

        # ---- students (student2 активен, student3 — pending для модерации)
        student1 = _get_or_create_user(
            db,
            role="student",
            login="student1",
            password_hash=hash_password("student123"),
            last_name="Кузнецов",
            first_name="Алексей",
            middle_name="Романович",
            group_id=group_a.id,
            teacher_id=teacher1.id,
            status="active",
            consent_pd=True,
            consent_at=dt.datetime.now(dt.UTC),
        )
        student2 = _get_or_create_user(
            db,
            role="student",
            login="student2",
            password_hash=hash_password("student123"),
            last_name="Михеев",
            first_name="Борис",
            middle_name="Андреевич",
            group_id=group_a.id,
            teacher_id=teacher1.id,
            status="active",
            consent_pd=True,
            consent_at=dt.datetime.now(dt.UTC),
        )
        _get_or_create_user(
            db,
            role="student",
            login="student3",
            password_hash=hash_password("student123"),
            last_name="Орлова",
            first_name="Вера",
            middle_name="Даниловна",
            group_id=group_b.id,
            teacher_id=teacher1.id,
            status="pending",
            consent_pd=True,
        )

        db.commit()

        seed_demo_reports(db, teacher1, lab_by_number, [student1, student2])

        counts = {
            "users": db.scalar(select(func.count(User.id))),
            "labs": db.scalar(select(func.count(Lab.id))),
            "reports": db.scalar(select(func.count(LabReport.id))),
        }
        print("Seed complete:", counts)
    finally:
        db.close()


if __name__ == "__main__":
    main()
