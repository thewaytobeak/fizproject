/**
 * E2E: teacher pipeline (ТЗ 2.6)
 * grouped list → open report → ПКМ «отметить как верное» / «оставить комментарий»
 * → «выставить оценку:» → «оценка: 5»; second suite: «отправить на доработку».
 */
import { expect, test } from "@playwright/test";

import {
  confirmStudent,
  fillAndSubmitReport,
  loginAs,
  registerStudent,
} from "./helpers";

test("teacher: grouped list → override → comment → grade", async ({ page }) => {
  // мост: создадим и отправим свежий отчет за студентом (идемпотентность спеков)
  const studentLogin = `stud_${Date.now()}_t1`;
  await registerStudent(page, studentLogin, 0); // преподаватель-1 (ivan.petrov)
  await confirmStudent(page, studentLogin);
  await loginAs(page, studentLogin);
  await fillAndSubmitReport(page);
  await page.getByRole("button", { name: "Выйти" }).click();

  await loginAs(page, "ivan.petrov", "teacher1");
  await page.waitForURL("**/teacher");
  await expect(page.getByText(/Группа /).first()).toBeVisible();

  await page.getByRole("button", { name: /Лабораторная работа №/ }).first().click();
  await expect(page.getByText("выставить оценку:")).toBeVisible();

  // ПКМ на поле «Образец №»
  const sampleField = page.locator('[data-field-key="sample_number"]').first();
  await sampleField.click({ button: "right" });
  await page.getByRole("menuitem", { name: "отметить как верное" }).click();
  await sampleField.click({ button: "right" });
  await page.getByRole("menuitem", { name: "оставить комментарий" }).click();
  await page.getByTestId("comment-input").fill(`Комментарий проверил ${Date.now()}`);
  await page.getByTestId("comment-save").click();
  await expect(page.getByText(/Преподаватель: Петров Иван/).first()).toBeVisible();

  // выставление оценки «5»
  await page.getByTestId("grade-input").fill("5");
  await page.getByTestId("set-grade").click();
  await expect(page.getByText("Оценка зафиксирована")).toBeVisible();
  await expect(page.getByText(/оценка: 5/).first()).toBeVisible();
});

test("teacher: send to revision («отправить на доработку»)", async ({ page }) => {
  const studentLogin = `stud_${Date.now()}_t2`;
  await registerStudent(page, studentLogin, 1); // преподаватель-2 (olga.sitelova)
  await confirmStudent(page, studentLogin);
  await loginAs(page, studentLogin);
  await fillAndSubmitReport(page);
  await page.getByRole("button", { name: "Выйти" }).click();

  await loginAs(page, "olga.sitelova", "teacher2");
  await page.waitForURL("**/teacher");
  await page.getByRole("button", { name: /Лабораторная работа №/ }).first().click();
  await expect(page.getByTestId("return-report")).toBeEnabled();
  await page.getByTestId("return-report").click();
  await expect(page.getByText("Отчет отправлен на доработку")).toBeVisible();
});
