# Портал проверки лабораторных работ по физике

MVP веб-портала кафедры физики УрФУ: студенты сдают онлайн-отчеты по лабораторным работам,
портал автоматически проверяет измерения, вычисления, графики и выводы, преподаватель
просматривает отчеты, выставляет оценки и возвращает работы на доработку.

- ТЗ / исходное задание: `prompt.md`
- Принятые решения и допущения: `DECISIONS.md`
- Статус по шагам: `PROGRESS.md`

## Возможности MVP

- **Студент**: список лабораторных работ (ЛР 1 и ЛР 8 активны, ЛР 2–7 — «Работа в разработке»),
  страница отчета 1:1 по бумажному шаблону, автосохранение («Сохранение…» / «Черновик сохранен»),
  автозаполнение параметров приборов из выбранного варианта, кнопка «проверить измерения»
  («измерения успешно выполнены» / «проверьте правильность введенных данных»), подтверждение
  «Вы уверены что хотите отправить отчет преподавателю?», статусы («на проверке», «возвращено
  на доработку» + дата/время, «оценка: X»), формулы через KaTeX.
  Отчет рендерится в виде «бумажного бланка» (таблица с рамками: приборы, ряды измерений,
  формулы рядом с полями), вход и регистрация — в виде карточки УрФУ.
- **Преподаватель**: кабинет с группировкой «Группа → Л/р → ФИО + дата/время», read-only просмотр,
  ПКМ по полю: «отметить как верное» / «отметить как неверное» / «оставить комментарий»
  (+ «Сохранить»), «выставить оценку:», «отправить на доработку».
- **Модератор**: подтверждение учетных записей студентов (pending → active).
- **Администратор**: создание преподавателей и учебных групп.
- **Автопроверка** (фон, не блокирует отправку отчета):
  приборы по вариантам → расчетные поля (безопасный AST-вычислитель, отклонение >5% — ошибка;
  погрешности округляются до первой значащей цифры) → LLM-чек-лист выводов
  (`conclusions_requirements.yaml`) + перекрестная схожесть выводов между студентами (≥80%) →
  ANN-проверка скриншотов графиков (OpenCV-заглушка MVP, подключаемая per-lab).
  При недоступности ML — graceful degradation: «Проверьте текст выводов вручную!» и
  «Проверьте файлы графиков вручную!», отчет остается отправленным.

## Стек

| Часть | Технологии | Порт |
|---|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, JWT (access+refresh) | 8000 |
| ML-сервис | FastAPI, rapidfuzz, numpy/pillow (OpenCV — optional: `[cv]`), LLM-провайдеры OpenAI/Local/Mock | 8001 |
| Frontend | React 18, TypeScript (strict), Vite, MUI, TanStack Query, react-router, KaTeX | 5173 (dev) / 3000 (compose) |
| БД | PostgreSQL 16 (compose), SQLite (локальный dev/тесты) | 5433**→**5432 (host→контейнер) |

## Структура репозитория

```
backend/            FastAPI-приложение
  app/api/          роуты: auth, users, labs, reports, grading, files, admin, audit
  app/services/     reports-пайплайн, formula_engine (безопасный AST), rounding_check,
                    orchestrator (devices → calc → LLM → ANN), lab_configs, storage
  app/services/checkers/  модульный чекер на каждую ЛР (lab1.py, lab8.py, lab9_stub.py, base.py)
  labs/             YAML-конфиги ЛР: lab_1.yaml … lab_9.yaml + lab_1_samples.yaml
  migrations/       Alembic
  tests/            pytest: unit + integration API
ml-service/          LLM + ANN сервис
  app/llm/          провайдеры (OpenAI / Local / Mock), чек-лист выводов, схожесть
  app/ann/          CV-проверка графиков (заглушка + пер-лаб веса)
frontend/           React SPA
  src/components/ReportForm.tsx   конфигурируемый рендер отчета (1:1 с YAML схемы)
  src/pages/                      student/teacher/moderator/admin страницы
  e2e/                            Playwright-спеки
docker-compose.yml  postgres + redis + backend + ml-service + frontend
```

## Запуск (полный гайд)

### Требования

- Python 3.12+ (проверено на 3.14), pip, venv
- Node.js 22+ (для frontend и Playwright)
- Опционально: Docker + compose — для полного стека из одного файла
- PostgreSQL 16 **не обязателен** — локальный запуск работает на SQLite (`backend/data/app.db`)

### Вариант A — docker compose (весь стек одной командой)

```bash
sudo systemctl start docker
cp .env.example .env          # поправьте JWT_SECRET_KEY и другие секреты
docker compose up -d --build
docker compose logs -f backend ml-service   # дождитесь «Application startup complete» дважды
```

Поднимутся 5 сервисов:

| Сервис | Порт | Живость |
|---|---|---|
| frontend (nginx) | http://localhost:3000 | открой в браузере |
| backend (FastAPI) | http://localhost:8000 | `curl :8000/health` |
| ml-service | http://localhost:8001 | `curl :8001/health` |
| postgres 16 | 5433 на хосте (внутри compose — 5432; порт меняется переменной `POSTGRES_HOST_PORT`) | healthcheck `pg_isready` |
| redis 7 / minio | 6379 / 9000, 9001 | готовы под будущий рост |

Миграции и сиды выполняются автоматически (команда бэкенда: `alembic upgrade head && python -m app.seed`).
Полный сброс данных: `docker compose down -v`.

### Вариант B — ручной запуск всех частей без Docker

Порядок важен: **БД → backend → ml-service → frontend**.

#### 1. Backend (:8000)

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"          # FastAPI, SQLAlchemy, alembic и пр.
mkdir -p data
DATABASE_URL="sqlite:///./data/app.db" .venv/bin/alembic upgrade head
DATABASE_URL="sqlite:///./data/app.db" .venv/bin/python -m app.seed
DATABASE_URL="sqlite:///./data/app.db" .venv/bin/python -m uvicorn app.main:app --port 8000 --reload
```

С PostgreSQL вместо SQLite — строка вида
`postgresql+psycopg://fiz:fiz@localhost:5432/fizlab` в `DATABASE_URL` (миграции те же).

#### 2. ML-сервис (:8001)

```bash
cd ml-service
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"          # rapidfuzz, numpy, pillow
# опционально CV/OCR-зависимости: .venv/bin/pip install -e ".[dev,cv]"
.venv/bin/python -m uvicorn app.main:app --port 8001 --reload
```

LLM-провайдер по умолчанию — `mock` (детерминированный, для разработки). Переключается
переменной `LLM_PROVIDER`:

- `LLM_PROVIDER=mock` — правила-заглушки (по умолчанию, для dev/тестов);
- `LLM_PROVIDER=openai` + `OPENAI_API_KEY=sk-...` (+ при желании `OPENAI_BASE_URL`/`OPENAI_MODEL`);
- `LLM_PROVIDER=local` — Ollama (`OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=qwen2.5:7b`).

#### 3. Frontend (:5173)

```bash
cd frontend
npm install
npm run dev
```

Открыть http://localhost:5173. Dev-сервер проксирует `/api` на backend (:8000) с
вырезанием префикса. Для прод-сборки: `npm run build` → `dist/`
(адрес API задается `VITE_API_BASE_URL`).

#### 4. Быстрый ход — все одной строкой

```bash
make dev                              # venv+миграции+сид, backend :8000, ml :8001
cd frontend && npm install && npm run dev && cd ..
```

### Демо-учетки после `seed` (роль / логин / пароль)

| Роль | Логин | Пароль |
|---|---|---|
| admin | `admin` | `admin123` |
| moderator | `moderator` | `moderator123` |
| teacher | `ivan.petrov` | `teacher1` |
| teacher | `olga.sitelova` | `teacher2` |
| student | `student1` / `student2` / `student3` | `student123` |

Сиды создают 9 лабораторных, демо-отчеты ЛР 1 и ЛР 8 «на проверке». Повторный `seed` — идемпотентен.

### Проверка, что все части подняты

```bash
curl -s localhost:8000/health     # {"status":"ok","service":"backend"}
curl -s localhost:8001/health     # {"status":"ok","service":"ml-service",...}
curl -s -o /dev/null -w "%{http_code}" localhost:5173   # 200
curl -s -X POST localhost:8000/auth/login -H "Content-Type: application/json" \
     -d '{"login":"student1","password":"student123"}' | head -c 100   # {"access_token":"..."}
```

`Swagger` бэкенда: http://localhost:8000/docs; ml-сервиса: http://localhost:8001/docs.

### Переменные окружения (`.env`, см. .env.example)

| Переменная | Зачем | По умолчанию |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy-строка подключения (sqlite/postgres) | compose: postgres |
| `POSTGRES_HOST_PORT` | порт postgres на хосте (если :5432 занят другой БД) | 5433 |
| `JWT_SECRET_KEY` | подпись JWT (используйте ≥32 случайных байт) | change-me… |
| `ML_SERVICE_URL` | адрес ml-сервиса для backend | `http://ml-service:8001` |
| `LLM_PROVIDER` | `mock` / `openai` / `local` | `mock` |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | OpenAI-провайдер | — |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Local (Ollama) | `:11434`, `qwen2.5:7b` |
| `AUTOSAVE_INTERVAL_SECONDS` | период фонового автосейва | 60 |
| `CONCLUSION_SIMILARITY_THRESHOLD_PERCENT` | порог схожести выводов | 80 |
| `UPLOAD_DIR` | каталог скриншотов графиков | `./data/uploads` |
| `VITE_API_BASE_URL` | базовый адрес API для прод-сборки фронта | `/api` |

### Типичные ошибки при запуске

- **401 на каждый запрос** — токены истекли: фронт сам обновит через refresh; если и это падает, перелогиньтесь.
- **ml недоступен** — не блокирует сдачу: в отчете появятся «Проверьте текст выводов/файлов графиков вручную!».
- **`alembic` не находит миграции** — запускать из каталога `backend/` (или задать `DATABASE_URL`).
- **Порт занят** — повторный uvicorn: `lsof -i :8000` → `kill <pid>`.

## API (основные)

```
POST /auth/register            202, учетная запись → pending (moderation)
POST /auth/login | /auth/refresh
GET  /labs | /labs/{id}        список + yaml-схема формы
POST /reports/{lab_id}/open    открыть/создать черновик (409 если «на проверке»)
PUT  /reports/{id}/autosave    автосохранение
POST /reports/{id}/check-measurements   синхронная проверка измерений
POST /reports/{id}/submit      фон: полный пайплайн проверки
GET  /teacher/reports          «Группа → Л/р → ФИО»
POST /reports/{id}/grade | /return | /overrides | /comments
POST /files/reports/{id}/attachments    загрузка скриншотов графиков
GET  /files/attachments/{id}            только авторизованный доступ
```

## Схема БД (13 таблиц)

`users` (роли student/teacher/admin/moderator, pending→active), `groups`, `labs`,
`lab_reports` (статусы draft → submitted → graded | returned → …, оценка, даты),
`report_fields` (JSON-значения), `report_field_errors` (severity red/yellow/orange,
source auto/teacher), `teacher_overrides` (ПКМ-пометки), `teacher_comments`,
`report_attachments`, `autosave_snapshots`, `ml_runs` (журнал проверок), `audit_log`,
`refresh_tokens`.

## Автопроверка (сводка)

Все расчётные значения (средние `⟨d⟩`, `⟨h⟩`, СКО `S`, `ε`, `Δ`, плотность `ρ`,
молярная масса `M`, `γ`, `ΔM`, `Δρ`, итоговые строки) **вводит студент сам** — форма
не вычисляет и не подставляет ответы. Сервер сверяет введённые значения с формулами
по введённым измерениям (допуск 5%) и проверяет округление погрешностей до первой значащей цифры.
В формулах KaTeX не приводятся пересчётные множители (`10⁶`, `10⁻³`, `×100`) — перевод в СИ
студент выполняет самостоятельно. Для полей с кнопками-стрелками шаг равен цене деления
прибора (`step` в YAML).

1. **Приборы** — выбранный вариант должен существовать в `instruments` YAML (неважен порядок выбора).
2. **Расчеты** — `calc_fields.expr` из YAML (безопасный AST, без `eval`), отклонение студенческого
   значения >5% → красное/желтое поле; погрешности округляются до первой значащей цифры.
   Таблица контрольных данных ЛР 1 — реальная из `1_application.xlsx` (39 номеров),
   сообщение о расхождении не показывает ожидаемое значение; приборы ЛР 1 — три из
   `1_with_data.xlsx` (весы ВК-300, микрометр, штангенциркуль); для ЛР 8 формулы
   `Δm`, `Δ(P₁−P₂)`, `ΔT`, `ΔP₁` и `M`, `ρ` сверены с `8_with_data.xlsx`.
3. **Выводы (LLM)** — чек-лист `conclusions_requirements.yaml` (для ЛР 8 — условные пункты:
   «расхождение с 29 г/моль >10% требует объяснения» настраиваются через `conditional`) +
   сходство выводов между студентами ≥ `CONCLUSION_SIMILARITY_THRESHOLD_PERCENT` (80%).
4. **Графики (ANN)** — проверка подписей осей/шкалы (`expected_axis`), при недоступности weights —
   `ok` + «note», при сбое — «Проверьте файлы графиков вручную!».

## Как добавить новую лабораторную (без правок ядра)

1. За основу возьмите любой stub `backend/labs/lab_2.yaml` (или другой номер) и опишите:

   - `lab:` (`number`, `title`, `conclusion_field_key`, `calc_deviation_threshold_percent`);
   - `instruments:` группы приборов с вариантами (поддерживается `theta: "=division"`);
   - `fields:` секции/поля (`type: number|text|select|unit|calc|derived_text|section|notice`,
     `measurement`, `required`, `table_group`, `options: "instrument.<role>"`, `auto_from`,
     `latex`, `readonly_expr`);
   - `calc_fields:` формулы (`expr` + `deps`) в порядке зависимостей;
   - `validators:` элементы вида `range`, `pair_diff` (m₁−m₂), `deviation_from_mean`,
     `sample_match`, `unit_range`, `sum_not_zero`, `regex_match`;
   - `rounding_fields:` что округлять до первой значащей цифры; `graphs:` + `expected_axis`;
   - чек-лист выводов — `conclusions_requirements.yaml` (labs.lab_N.checklist).

2. Для особой логики — один скрипт `backend/app/services/checkers/lab_4.py` с
   `@register_checker(4)`, наследующий `BaseChecker` (extra_checks).
3. Включите работу в базе: `labs.enabled = true` (seed или админ-миграция);
   `lab.enabled = true`. Страница отчета, автосохранение, проверка измерений и отправка
   появятся автоматически — фронтенд рендерит форму из YAML-схемы, сервер читает тот же YAML.

## Тесты

```bash
cd backend && .venv/bin/pytest tests/ -q              # 34 passed (integration + graceful degradation)
cd ml-service && .venv/bin/pytest tests/test_ml.py -q # 15 passed
cd frontend && npm run build                          # strict tsc + vite
cd frontend && npm run e2e                            # Playwright (нужен поднятый backend :8000 + ml :8001)
ruff check app tests   # в backend/ и ml-service/
```

E2E (последний прог run: **3 passed**): регистрация студента → подтверждение модератором →
заполнение ЛР-1 → «проверить измерения» → отправка → «Отчет успешно отправлен»; кабинет
преподавателя → ПКМ-пометки и комментарий → «выставить оценку: 5» → «отправить на доработку».
Для локального E2E: backend на :8000 (SQLite+seed), ml-service на :8001, `npm run dev` —
`playwright.config.ts` поднимает vite сам при `npm run e2e`.

## Ограничения MVP

- Проверка графиков — заглушка: OCR/ML-модель подключаются позже per-lab (ONNX-веса).
- Файлы хранятся на диске `backend/data/uploads` (MinIO в compose-профиле).
- LLM — OpenAI-совместимый провайдер с env-ключом; `MockProvider` используется в тестах.
- Аутентификация через провайдер (`AuthProvider`) — Local; Urfu SSO — заглушка интерфейсов.
