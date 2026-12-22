FROM node:24-bookworm-slim AS frontend-build

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

ENV VITE_API_BASE_URL=/api
ENV VITE_MAP_STYLE_URL=https://tiles.openfreemap.org/styles/liberty

RUN npm run build


FROM python:3.13-slim AS production

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=config.production
ENV PORT=8000

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt

RUN pip install --no-cache-dir \
    -r /app/backend/requirements.txt

COPY backend/ /app/backend/

COPY --from=frontend-build \
    /app/frontend/dist \
    /app/frontend/dist

RUN mkdir -p /app/backend/staticfiles \
    && useradd --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

WORKDIR /app/backend

EXPOSE 8000

CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 180 --access-logfile - --error-logfile -"]
