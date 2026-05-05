FROM node:24-bookworm-slim AS frontend-build

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

COPY backend/pyproject.toml backend/pyproject.toml
WORKDIR /app/backend
RUN uv sync --no-dev

WORKDIR /app
COPY backend /app/backend
COPY --from=frontend-build /app/frontend/out /app/backend/app/static/frontend

EXPOSE 8000

WORKDIR /app/backend
CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
