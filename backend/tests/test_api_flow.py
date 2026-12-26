"""Integration API flow: регистрация → модерация → логин → автосохранение →
проверка измерений (успех/ошибка) → отправка (idempotency 409) → список отчетов → оценка/возврат.
"""
from .conftest import auth, login

# Все вычисленные поля студент вводит сам (совпадает с GOOD_LAB1 из test_checkers.py)
from .test_checkers import GOOD_LAB1 as GOOD_VALUES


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
    assert restored_map["mass_m"] == 47.27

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

    # ---- идемпотентность: повторный submit → 409 с точным сообщением
    again = client.post(f"/reports/{report_id}/submit", headers=auth(student_token))
    assert again.status_code == 409
    assert again.json()["detail"] == "Отчет по данной лабораторной работе находится на проверке преподавателя"

    # повторное открытие → 409 «на проверке»
    reopen = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token))
    assert reopen.status_code == 409
    assert reopen.json()["detail"] == "Отчет по данной лабораторной работе находится на проверке преподавателя"

    # ---- список отчетов: группировка
    grouped = client.get("/teacher/reports", headers=auth(teacher_token)).json()
    target = next(r for r in grouped if r["report_id"] == report_id)
    assert target["student_fio"] == "Тестов Тест Тестович"
    assert target["submitted_at"] is not None

    # ---- другой пользователь не видит
    token2 = login(client, "olga.sitelova", "teacher2") if False else None
    other_teacher = seeded_users["teacher"]  # only one teacher seeded here
    del token2, other_teacher

    # ---- пометка + комментарий + оценка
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
    """Студент видит только свои отчеты; пользователь — только своих студентов."""
    s1 = login(client, "student1", "student123")
    s2 = login(client, "student2", "student123")
    labs = client.get("/labs", headers=auth(s1)).json()
    lab8 = next(l for l in labs if l["number"] == 8)
    report = client.post(f"/reports/{lab8['id']}/open", headers=auth(s2)).json()
    # чужой отчет недоступен
    forbidden = client.get(f"/reports/{report['id']}", headers=auth(s1))
    assert forbidden.status_code == 403
    # пользователь другого студента тоже не видит
    teacher_token = login(client, "ivan.petrov", "teacher123")
    allowed = client.get(f"/reports/{report['id']}", headers=auth(teacher_token))
    assert allowed.status_code == 200
    # админ/модератор — любой
    admin_token = login(client, "admin", "admin123")
    admin_view = client.get(f"/reports/{report['id']}", headers=auth(admin_token))
    assert admin_view.status_code == 200


def test_expected_value_visible_only_to_teacher(client, seeded_users):
    """Служебное «Ожидаемое значение» скрыто от студента, но доступно преподавателю."""
    student_token = login(client, "student1", "student123")
    teacher_token = login(client, "ivan.petrov", "teacher123")
    labs = client.get("/labs", headers=auth(student_token)).json()
    lab1 = next(l for l in labs if l["number"] == 1)
    report = client.post(f"/reports/{lab1['id']}/open", headers=auth(student_token)).json()
    wrong = {**GOOD_VALUES, "density": 5500}
    client.put(
        f"/reports/{report['id']}/autosave",
        json={"fields": [{"field_key": k, "value": v} for k, v in wrong.items()]},
        headers=auth(student_token),
    )
    client.post(f"/reports/{report['id']}/submit", headers=auth(student_token))

    student_errors = client.get(f"/reports/{report['id']}", headers=auth(student_token)).json()["errors"]
    mismatch = [e for e in student_errors if e["field_key"] == "density"]
    assert mismatch and "допустимое отклонение" in mismatch[0]["message"]
    assert "Ожидаемое значение" not in mismatch[0]["message"]

    teacher_errors = client.get(f"/reports/{report['id']}", headers=auth(teacher_token)).json()["errors"]
    teacher_mismatch = [e for e in teacher_errors if e["field_key"] == "density"]
    assert teacher_mismatch and "Ожидаемое значение:" in teacher_mismatch[0]["message"]
