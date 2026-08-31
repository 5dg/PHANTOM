FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PHANTOM_DATABASE_PATH=/app/data/phantom.sqlite3

WORKDIR /app

RUN addgroup --system phantom && adduser --system --ingroup phantom phantom

COPY pyproject.toml README.md ./
COPY phantom_api ./phantom_api
RUN pip install --no-cache-dir .

COPY frontend ./frontend
RUN mkdir -p /app/data && chown -R phantom:phantom /app

USER phantom
EXPOSE 8000

CMD ["uvicorn", "phantom_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
