FROM python:3.12-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1
# sources first: editable install needs the package dir
COPY pyproject.toml ./
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY labs ./labs
RUN pip install -e ".[dev]"
EXPOSE 8000
RUN mkdir -p /data/uploads
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
