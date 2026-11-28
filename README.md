# How do AI assistants see my business?

**Live:** https://ai-listing-checker.onrender.com (free tier: the first visit may take ~50 s to wake)

**Pitch:** San Francisco business owners type their business name or address and see what
open place data says about them, what's wrong with it, exactly where to fix it, and how they
compare with the five closest similar businesses.

## Why I chose it

Overture pitches its places data as grounding for AI assistants, but the owners being
described have never heard of it. Profiling SF's 76,025 places showed real gaps: 79.5% have
at least one issue, 3,703 are marked closed, and 1,830 have no category, so they can't come
up for "a dentist near me". Google shows owners their Google listing. Nothing shows them
this data.

## Key trade-offs and cuts

- **No LLM.** The checks are deterministic rules and the copy is templated, so reports are
  testable, free and can't invent anything. I cut "simulate an assistant's answer" and
  "suggest a missing category" because of this.
- **Honest claims.** I couldn't confirm that ChatGPT or Gemini use Overture, so the app
  explains what assistants reading this data would see and never claims more.
- **Precompute, then query.** The ETL scores every place (~4 s). Nearby competitors are one
  indexed query at request time (~5 ms).
- **SQLite, not PostGIS.** The data is read-only and monthly; FTS5 plus a lat/lon index
  covers search and "nearest five" without running a database server.
- **The extract is committed** (8 MB). Overture keeps only ~2 releases on S3, so deploys that
  re-download a pinned release would break within weeks.
- **Not done:** score weights are a judgment call; duplicate detection is name plus address
  only; registry-sourced listings (41%) have no owner fix link; SF and places only; no
  change tracking between releases.

## Running locally

Requires Python 3.12+ and Node 20+.

```bash
python -m venv .venv
.venv/bin/pip install -r etl/requirements.txt -r backend/requirements-dev.txt
.venv/bin/python etl/build_db.py               # builds data/places.db from the committed extract
cd backend && ../.venv/bin/flask run           # API on http://localhost:5001
cd frontend && npm install && npm run dev      # app on http://localhost:5180
```

- Tests: `cd backend && ../.venv/bin/python -m pytest`
- Refresh the data from a newer Overture release: `.venv/bin/python etl/extract_places.py --release <version>`
- Production image: `docker build -t ai-listing-checker . && docker run --rm -p 8080:10000 ai-listing-checker`

Places data © [Overture Maps Foundation](https://overturemaps.org), release `2026-11-18.0`.
