# syntax=docker/dockerfile:1

# 1. Build the React frontend.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Build the SQLite DB from the committed Overture extract (~4 s).
#    DuckDB is only needed here, so it stays out of the runtime image.
FROM python:3.12-slim AS data
WORKDIR /app
COPY etl/requirements.txt etl/requirements.txt
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r etl/requirements.txt -r backend/requirements.txt
# build_db.py imports the rules from the backend package (app/ + config.py).
COPY backend/app backend/app
COPY backend/config.py backend/config.py
COPY etl etl
COPY data/manifest.json data/sf_places_raw.parquet data/
RUN python etl/build_db.py

# 3. Runtime: Flask + gunicorn serving the API and the built frontend.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY --from=web /web/dist frontend/dist
COPY --from=data /app/data/places.db data/places.db
RUN useradd --create-home app
USER app
WORKDIR /app/backend
# Render provides $PORT. Two workers fit the free tier's 512 MB comfortably.
CMD ["sh", "-c", "exec gunicorn --workers 2 --threads 4 --bind 0.0.0.0:${PORT} --access-logfile - valid:app"]
