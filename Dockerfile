FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend .
RUN npm run build

FROM python:3.13-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=web /web/dist frontend/dist

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Hosts such as Render choose the port through PORT
CMD ["sh", "-c", "alembic upgrade head && python scripts/seed_db.py --if-empty && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
