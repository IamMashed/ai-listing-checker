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

## Layout

| Path | What |
|---|---|
| `etl/` | One-off, reproducible data pipeline: Overture S3 → parquet → SQLite |
| `backend/` | Flask API (app factory, `api` blueprint), read-only SQLite + FTS5 search |
| `frontend/` | React + TypeScript (Vite) |
| `data/` | Generated files (git-ignored) |

Places data © [Overture Maps Foundation](https://overturemaps.org), release recorded in `data/manifest.json`.
