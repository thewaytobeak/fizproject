/**
 * Exact user-facing Russian strings from the specification (ТЗ).
 * Mirrors backend/app/messages.py — single source of truth (see DECISIONS.md).
 */
export const MSG = {
  MEASUREMENTS_OK: "измерения успешно выполнены",
  MEASUREMENTS_FAIL: "проверьте правильность введенных данных",
  SUBMIT_CONFIRM: "Вы уверены что хотите отправить отчет преподавателю?",
  SUBMIT_SUCCESS: "Отчет успешно отправлен",
  REPORT_BUSY: "Отчет по данной лабораторной работе находится на проверке преподавателя",
  GRADE_LABEL: "оценка",
  RETURNED_LABEL: "возвращено на доработку",
  ON_CHECK_LABEL: "на проверке",
  CONCLUSION_MANUAL: "Проверьте текст выводов вручную!",
  GRAPHS_MANUAL: "Проверьте файлы графиков вручную!",
  LAB_IN_PROGRESS: "Работа в разработке",
  PENDING_MODERATION: "Учетная запись создана и ожидает подтверждения модератором",
  MARK_CORRECT: "отметить как верное",
  MARK_INCORRECT: "отметить как неверное",
  LEAVE_COMMENT: "оставить комментарий",
  SAVE: "Сохранить",
  GRADE_SET_LABEL: "выставить оценку:",
  SEND_TO_REVISION: "отправить на доработку",
  AUTO_SAVING: "Сохранение…",
  AUTO_SAVED: "Черновик сохранен",
} as const;
