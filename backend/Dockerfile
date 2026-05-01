# Stage 1: Install dependencies
FROM python:3.12-slim AS builder

WORKDIR /build

COPY requirements.txt .

RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application code
COPY app/ ./app/
COPY migrations/ ./migrations/
COPY alembic.ini .

EXPOSE 8000

CMD ["sh", "-c", "echo 'Running migrations...' && alembic upgrade head 2>&1 && echo 'Migrations complete.' && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
