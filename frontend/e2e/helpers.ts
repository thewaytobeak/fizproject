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

/** Заполняет отчет ЛР-1 (образец №27, 3 прибора) вручную, включая все расчётные поля,
 * и отправляет отчет. */
export async function fillAndSubmitReport(page: Page, conclusion = SAMPLE_CONCLUSION): Promise<void> {
  await page.getByText(/Лабораторная работа №1/).click();
  await expect(page.getByText("2. Средства измерений и их характеристики")).toBeVisible();
  const fill = (label: string, value: string) => page.getByLabel(label, { exact: true }).fill(value);
  const fillKey = (key: string, value: string) => page.locator(`[data-field-key="${key}"] input`).fill(value);

  // 3 прибора: весы ВК-300, микрометр, штангенциркуль (параметры автозаполняются)
  await page.getByLabel("Прибор", { exact: true }).first().selectOption({ index: 1 });
  await page.getByLabel("Прибор", { exact: true }).nth(1).selectOption({ index: 1 });
  await page.getByLabel("Прибор", { exact: true }).nth(2).selectOption({ index: 1 });
  await fill("Образец №", "27");
  await fill("m, г", "47.27");

  const dValues = ["15.94", "15.93", "15.92", "15.93", "15.91"];
  const hValues = ["30.0", "30.05", "30.1", "30.1", "30.05"];
  for (let index = 0; index < 5; index += 1) {
    await fill(`d${"₁₂₃₄₅"[index]}, мм`, dValues[index]);
  }
  for (let index = 0; index < 5; index += 1) {
    await fill(`h${"₁₂₃₄₅"[index]}, мм`, hValues[index]);
  }
  // Все расчёты студент вводит сам (авторасчётов на форме нет)
  await fillKey("delta_m", "0.00778");
  await fillKey("d_mean", "15.926");
  await fillKey("dia_sum", "0.00052");
  await fillKey("s_d", "0.0051");
  await fillKey("eps_d", "0.01412");
  await fillKey("delta_d", "0.01468");
  await fillKey("result_d", "15.926 ± 0.01468");
  await fillKey("h_mean", "30.06");
  await fillKey("height_sum", "0.007");
  await fillKey("s_h", "0.01871");
  await fillKey("eps_h", "0.05182");
  await fillKey("delta_h", "0.0720");
  await fillKey("result_h", "30.06 ± 0.0720");
  await fillKey("density", "7889.0");
  await fillKey("gamma", "0.00315");
  await fillKey("delta_rho", "20");
  await fillKey("rho_result", "7889 ± 20 кг/м³");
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
