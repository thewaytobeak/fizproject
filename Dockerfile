# syntax=docker/dockerfile:1

FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Same-origin `/api` prefix; backend strips it in-process (no CORS/proxy needed)
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:///./data/app.db \
    LABS_DIR=./labs \
    UPLOAD_DIR=./data/uploads \
    ML_SERVICE_URL=http://127.0.0.1:8001 \
    STATIC_DIR=/app/static \
    LLM_PROVIDER=mock
WORKDIR /app

# backend and ml-service both use top-level package `app`, so keep separate venvs
COPY backend ./backend
COPY ml-service ./ml-service
RUN python -m venv /opt/backend-venv \
    && /opt/backend-venv/bin/pip install ./backend \
    && python -m venv /opt/ml-venv \
    && /opt/ml-venv/bin/pip install ./ml-service

COPY --from=frontend-build /frontend/dist ./static
COPY deploy/start.sh /usr/local/bin/start.sh
RUN chmod +x /usr/local/bin/start.sh

EXPOSE 8000
ENTRYPOINT ["sh", "/usr/local/bin/start.sh"]
