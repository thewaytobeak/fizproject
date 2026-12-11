# DECISIONS.md

All assumptions are recorded here. Anything not fixed by the specification (ТЗ) was resolved
with a "reasonable assumption" as required by the prompt.

## Stack

| Area | Choice | Rationale |
|---|---|---|
| Backend | **Python 3.12+ / FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2** | Recommended variant in ТЗ; async REST + OpenAPI/Swagger out of the box |
| ML service | **FastAPI** (separate service, port 8001) | Required by ТЗ; providers isolated, graceful degradation |
| Frontend | **React 18 + TypeScript + Vite + MUI + TanStack Query** | Recommended in ТЗ; MUI gives accessible components / modals (no `alert`) |
| DB | **PostgreSQL 16** in docker-compose; **SQLite** allowed for local dev/tests via `DATABASE_URL` | ТЗ allows SQLite for dev |
| Auth | JWT (access + refresh), `Authorization: Bearer`; `AuthProvider` abstraction (`LocalAuthProvider` default, `UrfuAuthProvider` stub) | ТЗ 2.1 |
| File storage | Local disk under `backend/data/uploads` by default; MinIO in compose; **download only via authorized endpoint** `GET /files/attachments/{id}` | ТЗ 4.1 |
| Check execution | **FastAPI BackgroundTasks** (in-process, synchronous inside task with `try/except`) instead of Celery/Redis. Redis stays in compose (optional, for future queue) | ТЗ: "report must be sent even if check fails". Simpler MVP path explicitly allowed by ТЗ; graceful degradation covered by tests |
| Eval of formulas | Own **safe AST interpreter** (`formula_engine.py`), **no `eval`/`exec`** | ТЗ 4.3 |

## Message strings (verbatim from ТЗ)

_kept in `frontend/src/messages.ts` and `backend/app/messages.py` — single source of truth_:

- «измерения успешно выполнены»
- «проверьте правильность введенных данных»
- «Вы уверены что хотите отправить отчет преподавателю?»
- «Отчет успешно отправлен»
- «Отчет по данной лабораторной работе находится на проверке преподавателя»
- «оценка: X», «возвращено на доработку дата/время», «на проверке»
- «Проверьте текст выводов вручную!», «Проверьте файлы графиков вручную!»
- «Вывод аналогичен на …% отчету Фамилия И.О., группа XX-XXXXXX»
- «работа в разработке» (stub labs 2–7)

## Assumptions

1. **ЛР 1 `d_i − ⟨d⟩` limit**: config parameter `outlier_limit_percent: 0.05` (5 % of ⟨d⟩) in
   `backend/labs/lab_1.yaml`, per the newer xls version; older 0.01 hinted by ТЗ is kept as a
   comment.
2. **Sample table № 0…73** (приложение к ТЗ) was **not** available in the repo, so
   `backend/labs/lab_1_samples.yaml` contains a reconstructed but physically plausible table
   (height/diameter/mass/material consistent with real densities). Real table can be dropped in
   without touching the checker (same YAML keys).
3. **Teachers** live in `users` (`role='teacher'`, flag `selectable_for_students`) — variant
   permitted by ТЗ 4.1; no separate `teachers` table.
4. **Registration**: password is chosen by the student at registration; teacher list is public
   endpoint `GET /users/teachers`. PD-consent link points to `/consent.pdf` in the API docs page
   (stub file is served by the frontend).
5. **Units**: values and units are **separate fields** as required; unit fields accept e.g.
   «г», «мм», «г.» — comparisons normalize dots and whitespace («Наличие точки после единиц
   измерения необязательно; пробелы не учитывать»).
6. **Instrument check**: student fills one instrument row (name, range/limit, division,
   θ_осн) + optional units per column; the checker matches the row against **any** of the
   allowed variants and ignores row order.
7. **Background tasks** do not use Celery/RQ yet — `redis` service is provisioned in compose
   for a future RQ worker; switching requires changing one call in `app/services/orchestrator.py`.
8. **LLM default provider**: `mock` unless `LLM_PROVIDER=openai` and `OPENAI_API_KEY` set
   (`local` = Ollama). The prompt file lives at `ml-service/llm/prompts/conclusions_ru.md`
   (verbatim from ТЗ 3.1).
9. **Cross-student similarity** is computed in the ml-service (`rapidfuzz` normalization +
   TF-IDF-free char-ngram similarity; optional `sentence-transformers` when installed). The
   backend supplies other conclusions for the same lab + same teacher from submitted reports.
10. **ANN**: OpenCV-based heuristics (axis detection/grid scale) + optional ONNX weights at
    `ml-service/weights/lab_{n}.onnx`. If weights file is missing →
    `note: "ANN weights not found, manual check required"` and OCR values check only. OCR
    (`easyocr`) is optional and off by default (`ANN_ENABLE_OCR=false`) to keep the image small.
11. **`ml_part/`** (existing prior work) is kept as a reference prototype; its hybrid approach
    informed the ml-service design (checklists + LLM + deterministic prefilters). It is not part
    of the runtime.
12. **Ports**: backend 8000, ml-service 8001, frontend 5173 (dev) / 3000 (compose), postgres
    5432, minio 9000/9001, redis 6379.
13. **Grades**: an integer 1–5 (Russian practice; validated `0 < grade <= 5`), stored as
    string; text grades can be enabled later without schema changes.
14. **Time zone**: all timestamps stored in **UTC**, displayed in browser TZ by the frontend.
15. **Images**: only `image/{png,jpeg,webp}` ≤ 10 MB; stored via `POST /reports/{id}/attachments?field_key=...`.
16. **Frontend rendering**: report pages are fully config-driven — a single `ReportForm` renders
    the YAML schema (`fields`, instruments auto-fill, KaTeX `latex`, `derived_text`). Client
    recomputes `calc_fields` with the mirror of the backend's rounding (`round_to_first_significant`,
    half-up) so stored values pass the server-side 5% deviation check. Dev proxy `/api` → :8000
    strips the prefix; `VITE_API_BASE_URL` overrides for builds. Tokens live in
    localStorage `fizlab.tokens`; strict TSC (`noUnusedLocals/Parameters`).

## Adding a new lab (no core changes)

1. Append a block to `backend/labs/conclusions_requirements.yaml` (reference + checklist).
2. Create `backend/labs/lab_{n}.yaml` (fields, formulas, validators, instruments, sample-refs).
3. Create `backend/app/services/checkers/lab_{n}.py` registering via `@register_checker(lab_number=n)`
   (or reuse `ConfigDrivenChecker` which is fully driven by YAML).
4. Optional: `ml-service/weights/lab_{n}.onnx` for ANN.
