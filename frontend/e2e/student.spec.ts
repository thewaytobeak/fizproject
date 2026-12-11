/**
 * E2E: student happy path (ТЗ 2.3–2.5)
 * register → moderator confirm → login → fill ЛР-1 → «проверить измерения» →
 * submit → «Отчет успешно отправлен» → read-only «на проверке».
 */
import { expect, test } from "@playwright/test";

import { confirmStudent, fillAndSubmitReport, loginAs, registerStudent } from "./helpers";

const UNIQUE_LOGIN = `stud_${Date.now()}`;

test(" student: register → moderator → fill lab 1 → check → submit → read-only", async ({ page }) => {
  await registerStudent(page, UNIQUE_LOGIN, 0);
  await confirmStudent(page, UNIQUE_LOGIN);

  // вход студента
  await loginAs(page, UNIQUE_LOGIN);
  await expect(page.getByText(/Лабораторная работа №1/)).toBeVisible();
  // ЛР 2–7 — заглушки «Работа в разработке»
  await expect(page.getByText("Работа в разработке")).toHaveCount(6);

  await fillAndSubmitReport(page);

  // после отправки форма read-only
  await expect(page.getByLabel("Образец №")).toBeDisabled();
});
