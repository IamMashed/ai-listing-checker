# How do AI assistants see my business?

_Work in progress. Pitch, rationale and trade-offs will go here._

## Running locally

Requires Python 3.12+ and Node 20+.

```bash
# 1. Python env (ETL + backend share it)
python -m venv .venv
.venv/bin/pip install -r etl/requirements.txt -r backend/requirements-dev.txt

# 2. Data: extract SF places from Overture (~10 s), then build the app DB (~2 s)
.venv/bin/python etl/extract_places.py          # -> data/sf_places_raw.parquet, data/manifest.json
.venv/bin/python etl/build_db.py                # -> data/places.db

# 3. API on http://localhost:5001
cd backend && ../.venv/bin/flask run

# 4. Frontend on http://localhost:5180 (proxies /api to Flask)
cd frontend && npm install && npm run dev
```

Tests: `cd backend && ../.venv/bin/python -m pytest`

## Deployment

One Docker image (see `Dockerfile`), deployed on Render's free tier via `render.yaml`:

1. Node builds the React app.
2. Python builds `places.db` from the committed extract `data/sf_places_raw.parquet`.
   The extract is committed on purpose: Overture keeps only the latest ~2 releases
   on S3, so a deploy that re-downloaded a pinned release would start failing
   within weeks.
3. The runtime image runs gunicorn; Flask serves both `/api` and the built frontend.

Run the production image locally:

```bash
docker build -t ai-listing-checker .
docker run --rm -p 8080:10000 ai-listing-checker   # http://localhost:8080
```

The free tier sleeps when idle, so the first request after a while takes ~30-60 s.

## Layout

| Path | What |
|---|---|
| `etl/` | One-off, reproducible data pipeline: Overture S3 → parquet → SQLite |
| `backend/` | Flask API (app factory, `api` blueprint), read-only SQLite + FTS5 search |
| `frontend/` | React + TypeScript (Vite) |
| `data/` | Overture extract (`sf_places_raw.parquet`, committed) and generated files (git-ignored) |

Places data © [Overture Maps Foundation](https://overturemaps.org), release recorded in `data/manifest.json`.
