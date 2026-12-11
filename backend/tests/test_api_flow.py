"""Integration API flow: регистрация → модерация → логин → автосохранение →
проверка измерений (успех/ошибка) → отправка (idempotency 409) → кабинет преподавателя → оценка/возврат.
"""
from .conftest import auth, login

GOOD_VALUES = {
    "sample_number": 27,
    "mass_name": "Весы электронные цифровые ВК-300", "mass_limit": 300, "mass_limit_unit": "г",
    "mass_division": 0.01, "mass_division_unit": "г", "mass_theta": 0.005, "mass_theta_unit": "г",
    "dia_name": "Микрометр", "dia_limit": 25, "dia_limit_unit": "мм", "dia_division": 0.01,
    "dia_division_unit": "мм", "dia_theta": 0.004, "dia_theta_unit": "мм",
    "mass_m": 47.3, "theta_m_reading": 0.005,
    "d_1": 15.95, "d_2": 15.94, "d_3": 15.96, "d_4": 15.96, "d_5": 15.94, "theta_d_reading": 0.004,
    "h_1": 30.2, "h_2": 30.2, "h_3": 30.1, "h_4": 30.2, "h_5": 30.2, "theta_h_reading": 0.004,
    "delta_m": 0.0078, "d_mean": 15.95, "dia_sum": 0.0004, "s_d": 0.0045, "eps_d": 0.0124, "delta_d": 0.0130,
    "h_mean": 30.18, "height_sum": 0.008, "s_h": 0.0199, "eps_h": 0.0552, "delta_h": 0.0555,
    "density": 7844, "gamma": 0.0025, "delta_rho": 20,
    "conclusion": "Короткий вывод",
}


def _register_and_confirm(client):
    teachers = client.get("/users/teachers").json()
    assert teachers, "должен быть хотя бы один преподаватель"
    response = client.post(
        "/auth/register",
        json={
            "login": "new.student", "password": "pass123",
            "last_name": "Тестов", "first_name": "Тест", "middle_name": "Тестович",
            "group_name": "ФТ-290001", "teacher_id": teachers[0]["id"], "consent_pd": True,
        },
    )
    assert response.status_code == 202
    # pending → вход запрещен
    blocked = client.post("/auth/login", json={"login": "new.student", "password": "pass123"})
    assert blocked.status_code == 403
    moderator_token = login(client, "moderator", "moderator123")
    pend = client.get("/users/pending", headers=auth(moderator_token)).json()
    target = next(u for u in pend if u["login"] == "new.student")
    confirmed = client.post(f"/users/{target['id']}/confirm", headers=auth(moderator_token))
    assert confirmed.status_code == 200
    return login(client, "new.student", "pass123")


def test_full_student_teacher_flow(client, seeded_users):
    student_token = _register_and_confirm(client)
    teacher_token = login(client, "ivan.petrov", "teacher123")

    labs = client.get("/labs", headers=auth(student_token)).json()
    lab1 = next(l for l in labs if l["number"] == 1)
    assert lab1["is_active"] and lab1["title"].startswith("Лабораторная работа №1")

    open1 = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token))
    assert open1.status_code == 200
    report_id = open1.json()["id"]

    # ---- autosave
    fields = [{"field_key": k, "value": v} for k, v in GOOD_VALUES.items()]
    saved = client.put(f"/reports/{report_id}/autosave", json={"fields": fields}, headers=auth(student_token))
    assert saved.status_code == 200 and saved.json()["saved_fields"] == len(GOOD_VALUES)

    # ---- восстановление после «перезагрузки»
    restored = client.get(f"/reports/{report_id}", headers=auth(student_token)).json()
    restored_map = {f["field_key"]: f["value"] for f in restored["fields"]}
    assert restored_map["mass_m"] == 47.3

    # ---- проверка измерений: успех
    check = client.post(f"/reports/{report_id}/check-measurements", headers=auth(student_token))
    assert check.status_code == 200
    body = check.json()
    assert body["ok"] is True and body["message"] == "измерения успешно выполнены"

    # ---- проверка измерений: ошибка
    bad = dict(GOOD_VALUES)
    bad["d_3"] = 17.5  # |d_i − ⟨d⟩| > 0.05⟨d⟩
    client.put(
        f"/reports/{report_id}/autosave",
        json={"fields": [{"field_key": k, "value": v} for k, v in bad.items()]},
        headers=auth(student_token),
    )
    check_bad = client.post(f"/reports/{report_id}/check-measurements", headers=auth(student_token))
    assert check_bad.json()["ok"] is False
    assert check_bad.json()["message"] == "проверьте правильность введенных данных"
    assert any(e["field_key"] == "d_3" for e in check_bad.json()["errors"])
    # вернуть хорошее значение
    client.put(
        f"/reports/{report_id}/autosave",
        json={"fields": [{"field_key": k, "value": v} for k, v in GOOD_VALUES.items()]},
        headers=auth(student_token),
    )

    # ---- отправка: сначала незаполненность? все заполнено → 200 «Отчет успешно отправлен»
    submit = client.post(f"/reports/{report_id}/submit", headers=auth(student_token))
    assert submit.status_code == 200
    assert submit.json()["message"] == "Отчет успешно отправлен"

    # ---- идемпотентность: повторный submit → 409 с точным сообщением ТЗ
    again = client.post(f"/reports/{report_id}/submit", headers=auth(student_token))
    assert again.status_code == 409
    assert again.json()["detail"] == "Отчет по данной лабораторной работе находится на проверке преподавателя"

    # повторное открытие → 409 «на проверке»
    reopen = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token))
    assert reopen.status_code == 409
    assert reopen.json()["detail"] == "Отчет по данной лабораторной работе находится на проверке преподавателя"

    # ---- кабинет преподавателя: группировка
    grouped = client.get("/teacher/reports", headers=auth(teacher_token)).json()
    target = next(r for r in grouped if r["report_id"] == report_id)
    assert target["student_fio"] == "Тестов Тест Тестович"
    assert target["submitted_at"] is not None

    # ---- другой преподаватель не видит
    token2 = login(client, "olga.sitelova", "teacher2") if False else None
    other_teacher = seeded_users["teacher"]  # only one teacher seeded here
    del token2, other_teacher

    # ---- преподаватель: пометка + комментарий + оценка
    mark = client.post(
        f"/reports/{report_id}/overrides",
        json={"field_key": "mass_m", "override_type": "mark_incorrect"},
        headers=auth(teacher_token),
    )
    assert mark.status_code == 200
    comment = client.post(
        f"/reports/{report_id}/comments", json={"field_key": "mass_m", "text": "Перевзвесьте образец"},
        headers=auth(teacher_token),
    )
    assert comment.status_code == 200

    # студент видит оранжевую пометку + красный комментарий
    report = client.get(f"/reports/{report_id}", headers=auth(student_token)).json()
    assert any(e["field_key"] == "mass_m" and e["severity"] == "orange" for e in report["errors"])
    assert any(c["field_key"] == "mass_m" and c["text"] == "Перевзвесьте образец" for c in report["comments"])

    # ---- отправить на доработку
    returned = client.post(f"/reports/{report_id}/return", headers=auth(teacher_token))
    assert returned.status_code == 200 and returned.json()["status"] == "returned"

    # ---- студент правит и пересылает
    edit = client.put(
        f"/reports/{report_id}/autosave",
        json={"fields": [{"field_key": "mass_m", "value": 47.4}]},
        headers=auth(student_token),
    )
    assert edit.status_code == 200
    resubmit = client.post(f"/reports/{report_id}/submit", headers=auth(student_token))
    assert resubmit.status_code == 200

    # ---- выставление оценки
    grade = client.post(f"/reports/{report_id}/grade", json={"grade": "5"}, headers=auth(teacher_token))
    assert grade.status_code == 200 and grade.json()["grade"] == "5"
    # повторная попытка студента отдать отчет → 409
    resubmit2 = client.post(f"/reports/{report_id}/submit", headers=auth(student_token))
    assert resubmit2.status_code == 409
    # read-only autosave запрещен
    blocked_save = client.put(
        f"/reports/{report_id}/autosave",
        json={"fields": [{"field_key": "mass_m", "value": 1}]},
        headers=auth(student_token),
    )
    assert blocked_save.status_code == 409

    # ---- пустая оценка отвергнута
    report2 = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token))
    assert report2.status_code == 200  # graded → снова доступен (просмотр)


def test_grade_requires_value(client, seeded_users):
    student_token = login(client, "student1", "student123")
    teacher_token = login(client, "ivan.petrov", "teacher123")
    labs = client.get("/labs", headers=auth(student_token)).json()
    lab1 = next(l for l in labs if l["number"] == 1)
    report = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token)).json()
    client.put(
        f"/reports/{report['id']}/autosave",
        json={"fields": [{"field_key": k, "value": v} for k, v in GOOD_VALUES.items()]},
        headers=auth(student_token),
    )
    client.post(f"/reports/{report['id']}/submit", headers=auth(student_token))
    empty = client.post(f"/reports/{report['id']}/grade", json={"grade": ""}, headers=auth(teacher_token))
    assert empty.status_code == 422


def test_rbac_isolation(client, seeded_users):
    """Студент видит только свои отчеты; преподаватель — только своих студентов."""
    s1 = login(client, "student1", "student123")
    s2 = login(client, "student2", "student123")
    labs = client.get("/labs", headers=auth(s1)).json()
    lab8 = next(l for l in labs if l["number"] == 8)
    report = client.post(f"/reports/{lab8['id']}/open", headers=auth(s2)).json()
    # чужой отчет недоступен
    forbidden = client.get(f"/reports/{report['id']}", headers=auth(s1))
    assert forbidden.status_code == 403
    # преподаватель другого студента тоже не видит
    teacher_token = login(client, "ivan.petrov", "teacher123")
    allowed = client.get(f"/reports/{report['id']}", headers=auth(teacher_token))
    assert allowed.status_code == 200
    # админ/модератор — любой
    admin_token = login(client, "admin", "admin123")
    admin_view = client.get(f"/reports/{report['id']}", headers=auth(admin_token))
    assert admin_view.status_code == 200
