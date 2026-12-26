"""Exact user-facing strings from the specification. Single source of truth.


UI messages are Russian precisely as in the ТЗ; code identifiers stay English.
"""

MEASUREMENTS_OK = "измерения успешно выполнены"
MEASUREMENTS_FAIL = "проверьте правильность введенных данных"
SUBMIT_CONFIRM = "Вы уверены что хотите отправить отчет преподавателю?"
SUBMIT_SUCCESS = "Отчет успешно отправлен"
REPORT_BUSY = "Отчет по данной лабораторной работе находится на проверке преподавателя"
GRADE_LABEL = "оценка"
RETURNED_LABEL = "возвращено на доработку"
ON_CHECK_LABEL = "на проверке"
CONCLUSION_MANUAL = "Проверьте текст выводов вручную!"
GRAPHS_MANUAL = "Проверьте файлы графиков вручную!"
PENDING_MODERATION = "Учетная запись создана и ожидает подтверждения модератором"
LOGIN_PENDING = "Учетная запись ожидает подтверждения модератором. Вход временно недоступен."
LOGIN_BLOCKED = "Учетная запись заблокирована"
GRADE_SET = "Оценка зафиксирована"
SENT_TO_REVISION = "Отчет отправлен на доработку"
CONSENT_REQUIRED = "Требуется согласие на обработку персональных данных"
LAB_IN_PROGRESS = "Работа в разработке"
LENGTH_NOT_FIRST_SIGNIFICANT = "Погрешность не округлена до первой значащей цифры"
MISSING_REQUIRED_FIELDS = "Заполните все обязательные поля отчета"
GRADE_EMPTY = "Укажите оценку"
NO_ACCESS = "Доступ запрещен"
NOT_FOUND = "Объект не найден"
FILL_ALL_BEFORE_SUBMIT = "Сначала заполните все поля отчета, затем отправляйте его на проверку"
MEASUREMENTS_NOT_PASSED = "Сначала выполните проверку измерений"

EXPECTED_VALUE_MARKER = "Ожидаемое значение:"


def for_student(message: str | None) -> str | None:
    """Скрывает от студента служебные пояснения, предназначенные преподавателю."""
    if message and EXPECTED_VALUE_MARKER in message:
        return message.split(EXPECTED_VALUE_MARKER, 1)[0].rstrip(" .") + "."
    return message
