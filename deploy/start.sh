#!/bin/sh
set -e

cd /app/backend
mkdir -p data data/uploads

/opt/backend-venv/bin/alembic upgrade head
/opt/backend-venv/bin/python -m app.seed

(
  cd /app/ml-service
  exec /opt/ml-venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
) &

exec /opt/backend-venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
