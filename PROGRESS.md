# PROGRESS.md — tracked build progress

| # | Step (ТЗ §7) | Status | Notes |
|---|---|---|---|
| 1 | Repo structure + DECISIONS.md + docker-compose + .env.example | ✅ done | stack & assumptions fixed in DECISIONS.md |
| 2 | DB schema + Alembic migrations + seeds | ✅ done | 13 tables + indexes; `make seed`; demo reports for ЛР 1/8 (ЛР-8 сид приведен к гПа-шкале) |
| 3 | Auth + RBAC + registration/moderation | ✅ done | JWT access+refresh, AuthProvider (Local/Urfu stub), pending→active |
| 4 | Lab configs (lab_1.yaml, lab_8.yaml, lab_9 stub, lab_2..7 stubs) + conclusions_requirements.yaml | ✅ done | lab_1 sample table generated (DECISIONS #2) |
| 5 | Config-driven report pages ЛР 1/8 + autosave | ✅ done | ReportForm из YAML-схемы: KaTeX, автозаполнение приборов, red/yellow/orange, autosave 1.2с+60с |
| 6 | Report state machine + submit + graceful degradation | ✅ done | idempotent submit → 409 с точной фразой ТЗ; проверка не блокирует отправку |
| 7 | Teacher cabinet (grouped list, view-only, ПКМ, comments, grade/return) | ✅ done | CABINET + REPORT страницы готовы, Е2Е покрывает |
| 8 | Checkers: devices → calc(+rounding) → LLM → ANN | ✅ done | граф зависимостей; ml Mock/OpenAI/Local; OpenCV ANN-заглушка |
| 9 | ЛР 9 stub; ЛР 2–7 «Работа в разработке» | ✅ done | |
| 10 | Frontend (React 18 + TS strict + MUI + TanStack Query) | ✅ done | `npm run build` (tsc+vite) проходит |
| 11 | E2E Playwright + CI (GitHub Actions) | ✅ done | 3 спека **passed**; `.github/workflows/ci.yml` |
| 12 | README + финальная сборка | ✅ done | README.md: стек, схема БД, как добавить ЛР, прогон тестов |

## Self-check log

- backend `pytest tests/ -q`: **34 passed** (SQLite + TestClient; graceful degradation покрыт).
- ml-service `pytest tests/test_ml.py -q`: **15 passed**.
- `ruff check app tests`: чисто в backend и ml-service (B008 — FastAPI-идиома; BLE001/S110/S112 — намеренные broad-except ТЗ 4.3).
- frontend `npm run build`: tsc strict + vite — OK.
- e2e `npx playwright test`: **3 passed** —
  1) студент: регистрация → модератор → вход → заполнение ЛР-1 (образец №27) → «проверить измерения» → «Отчет успешно отправлен» → read-only;
  2) преподаватель: сгруппированный кабинет → ПКМ «отметить как верное» + комментарий → «выставить оценку: 5»;
  3) преподаватель 2: «отправить на доработку» → «Отчет отправлен на доработку».
- Миграция + сиды на SQLite: users 7 / labs 9 / reports 2; `/health` 200 у backend (:8000) и ml (:8001).
- Полный стек поднят через docker compose (Postgres 16): `up -d --build` → все 6 сервисов healthy.
  Добавлены `frontend/Dockerfile` (nginx + SPA), `weights/`-заглушка, `.dockerignore` ×3;
  Dockerfile'ы backend/ml-service переставлены (COPY до `pip install -e`, иначе editable-сборка
  не видит каталог пакета). ml-service в контейнере ставится без `[cv]` extra — ANN дегrada-
  ция работает по дизайну.
- Сквозная API-последовательность на compose-стеке проверена: register→confirm→labs→open→
  autosave→check-measurements («измерения успешно выполнены»)→submit→повторный submit 409
  (точная фраза ТЗ)→фоновый пайплайн в ml_runs: devices/llm/ann — ok; LLM сходство 86% поймано.
- Docker в окружении появился 21.10 — compose проверен и на сборке, и на данных (Postgres).
  Локальный запуск без docker (`make dev`, SQLite) остаётся рабочим вариантом.

## Fixed while testing (found via E2E)

- AuthContext: токены хранились только в memo → `login()` не обновлял состояние; переведен на useState.
- StudentReportPage: форма рендерилась до загрузки черновика → начальные значения затирали ввод; добавлен gate.
- `evaluateExpr`: любое пустое поле (даже не входящее в выражение) обнуляло все calc-поля; теперь берутся только идентификаторы из выражения + прогрессивная подстановка по цепочке формул.
- `rounding_fields` приходят объектами (не строками) → клиентское округление Δρ до 1-й значащей цифры заработало.
- `Set.includes` → `.has` (падение рендера).
- Teacher page: гвард на `lab.data.schema` (краш при первом рендере).

## Восстановление (11.12)

- Часть исходников (`frontend/src/`, `frontend/e2e/`, `index.html`, `package-lock.json`,
  `frontend/Dockerfile`, почти весь `ml-service/`) была случайно удалена; ML-сервис вернул
  пользователь, фронтенд восстановлен из истории вызовов write/edit в базе сессии OpenCode
  (`~/.local/share/opencode/opencode.db`), затем применены финальные патчи (native select
  преподавателя, e2e-хелперы), мусорные debug-спеки удалены.
- Права на файлы: снят bit executable со всех `.py/.ts/.tsx/.md/...` (ruff EXE002).
- frontend: `npm install --offline` + `npm install` (katex сеть), `npm run build` ✅;
  Playwright **3 passed** — ввод данных в поля ЛР-1 работает (основная жалоба).
- backend: 34 passed, ruff чист; ml-service: venv пересоздан, 15 passed, ruff чист.
- Данные SQLite целы: users 27 / labs 9 / reports 23 / report_fields 963.
- Docker-демон на момент проверки выключен (`systemctl is-active docker` → inactive);
  для compose-стека нужно `sudo systemctl start docker` (у агента нет sudo). Локальный стек
  backend :8000 + ml-service :8001 работает без docker.
