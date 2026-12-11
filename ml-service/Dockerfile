FROM python:3.12-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1
# OpenCV/EasyOCR optional extra (better ANN accuracy): .[dev,cv] installs them;
# without them the ANN checker degrades gracefully (ok + note), OCR disabled.
# sources first: editable install needs the package dirs
COPY pyproject.toml ./
COPY app ./app
COPY llm ./llm
COPY tests ./tests
COPY weights ./weights
RUN pip install -e ".[dev]"
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
