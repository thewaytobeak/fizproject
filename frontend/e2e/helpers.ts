/** Shared E2E helpers: full student path used by both suites. */
import { expect, type Page } from "@playwright/test";

export const SAMPLE_CONCLUSION =
  "В работе измерены масса, диаметр и высота образца. Плотность, определенная по результатам измерений, соответствует стали. Главный вклад в общую погрешность дает измерение высоты.";

export async function registerStudent(page: Page, login: string, teacherIndex: number): Promise<void> {
  await page.goto("/register");
  await page.getByLabel("Фамилия").fill("Смирнов");
  await page.getByLabel("Имя").fill("Олег");
  await page.getByLabel("Логин").fill(login);
  await page.getByLabel("Пароль").fill("student123");
  await page.getByLabel("Учебная группа").fill("С-800");
  // selectOption сам дождется появления опции (native select)
  await page.getByLabel("Преподаватель").selectOption({
    label: teacherIndex === 0 ? "Петров Иван Сергеевич" : "Сителова Ольга Николаевна",
  });
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.getByText("Учетная запись создана и ожидает подтверждения модератором")).toBeVisible();
}

export async function confirmStudent(page: Page, login: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Логин").fill("moderator");
  await page.getByLabel("Пароль").fill("moderator123");
  await page.getByRole("button", { name: "Войти" }).click();
  await page.waitForURL("**/moderator");
  await page.getByTestId(`confirm-${login}`).click();
  await page.getByRole("button", { name: "Выйти" }).click();
}

export async function loginAs(page: Page, login: string, password = "student123"): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Логин").fill(login);
  await page.getByLabel("Пароль").fill(password);
  await page.getByRole("button", { name: "Войти" }).click();
  // роль определяет целевую страницу (см. LoginPage)
  if (login === "moderator") await page.waitForURL("**/moderator");
  else if (login.includes("teacher") || login.includes(".sitelova") || login.includes(".petrov")) {
    await page.waitForURL("**/teacher");
  } else {
    await page.waitForURL("**/");
  }
}

/** Заполняет отчет ЛР-1 (образец №27) и отправляет преподавателю. */
export async function fillAndSubmitReport(page: Page, conclusion = SAMPLE_CONCLUSION): Promise<void> {
  await page.getByText(/Лабораторная работа №1/).click();
  await expect(page.getByText("Образец и приборы")).toBeVisible();
  const fill = (label: string, value: string) => page.getByLabel(label, { exact: true }).fill(value);

  await fill("Образец №", "27");
  await page.getByLabel("Прибор", { exact: true }).first().selectOption({ index: 1 });
  await page.getByLabel("Прибор", { exact: true }).nth(1).selectOption({ index: 1 });
  await fill("m, г", "47.3");
  await fill("θ отс, г", "0.01");
  const dValues = ["15.90", "15.95", "16.00", "15.92", "15.98"];
  const hValues = ["30.0", "30.2", "30.4", "30.1", "30.3"];
  for (let index = 0; index < 5; index += 1) {
    await fill(`d${"₁₂₃₄₅"[index]}, мм`, dValues[index]);
  }
  await page.getByLabel("θ отс, мм").first().fill("0.004");
  for (let index = 0; index < 5; index += 1) {
    await fill(`h${"₁₂₃₄₅"[index]}, мм`, hValues[index]);
  }
  await page.getByLabel("θ отс, мм").nth(1).fill("0.02");
  await fill("Выводы", conclusion);
  await expect(page.getByText("Черновик сохранен")).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "проверить измерения" }).click();
  await expect(page.getByText("измерения успешно выполнены")).toBeVisible({ timeout: 20_000 });

  await page.getByRole("button", { name: "отправить отчет преподавателю" }).click();
  await expect(page.getByText("Вы уверены что хотите отправить отчет преподавателю?")).toBeVisible();
  await page.getByTestId("submit-yes").click();
  await expect(page.getByText("Отчет успешно отправлен")).toBeVisible();
  await expect(page.getByText("на проверке").first()).toBeVisible();
}
