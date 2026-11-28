"""Build the app's SQLite database from the extracted Overture parquet.

Input:  data/sf_places_raw.parquet + data/manifest.json (from extract_places.py)
Output: data/places.db

    python etl/build_db.py [--out data/places.db]

The DB is read-only at runtime. It holds one row per SF place (with its listing
issues and score precomputed by app/rules.py) plus an FTS5 index over normalized
name and address for type-ahead search.
"""

import argparse
import json
import sqlite3
import sys
import time
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import rules  # noqa: E402
from app.text import humanize_category, normalize  # noqa: E402

DATA = ROOT / "data"

SCHEMA = """
CREATE TABLE places (
    rowid            INTEGER PRIMARY KEY,
    id               TEXT NOT NULL UNIQUE,   -- Overture GERS id (stable across releases)
    name             TEXT NOT NULL,
    address          TEXT,
    postcode         TEXT,
    category         TEXT,                   -- taxonomy.primary, e.g. dim_sum_restaurant
    category_label   TEXT,                   -- 'Dim sum restaurant'
    basic_category   TEXT,                   -- e.g. restaurant
    lat              REAL NOT NULL,
    lon              REAL NOT NULL,
    confidence       REAL,
    operating_status TEXT,
    source           TEXT,                   -- dataset of the primary source record
    source_record_id TEXT,                   -- id at that source (e.g. Facebook Page id)
    website          TEXT,
    phone            TEXT,
    socials          TEXT NOT NULL,          -- JSON array of URLs
    issues           TEXT NOT NULL,          -- JSON [{code, params}], see app/rules.py
    score            INTEGER NOT NULL,       -- 0-100
    name_norm        TEXT NOT NULL
);

-- Nearby-competitor lookups: same category, then a latitude band.
CREATE INDEX places_category_lat ON places (category, lat);
CREATE INDEX places_basic_category_lat ON places (basic_category, lat);

-- Normalized text only; display values live in `places`.
CREATE VIRTUAL TABLE places_fts USING fts5(
    name, address,
    tokenize = 'unicode61 remove_diacritics 2',
    prefix = '1 2 3'
);

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

COLUMNS = (
    "id", "name", "address", "postcode", "category", "basic_category",
    "lat", "lon", "confidence", "operating_status", "source", "source_record_id",
    "website", "phone",
)


def read_parquet(path: Path) -> list[dict]:
    import duckdb

    con = duckdb.connect()
    # INSTALL is a no-op when present; needed on fresh machines (e.g. Docker).
    con.sql("INSTALL spatial; LOAD spatial; SET geometry_always_xy = true;")
    rel = con.sql(f"""
        SELECT id,
               trim(names.primary)                      AS name,
               nullif(trim(addresses[1].freeform), '')  AS address,
               nullif(trim(addresses[1].postcode), '')  AS postcode,
               taxonomy.primary                         AS category,
               basic_category,
               ST_Y(geometry)                           AS lat,
               ST_X(geometry)                           AS lon,
               confidence,
               operating_status,
               sources[1].dataset                       AS source,
               sources[1].record_id                     AS source_record_id,
               list_filter(websites, lambda w: trim(w) <> '')[1] AS website,
               list_filter(phones, lambda x: trim(x) <> '')[1]   AS phone,
               coalesce(list_filter(socials, lambda x: trim(x) <> ''), []) AS socials
        FROM read_parquet('{path}')
        WHERE nullif(trim(names.primary), '') IS NOT NULL
    """)
    return [dict(zip(rel.columns, row)) for row in rel.fetchall()]


def build(places: Iterable[dict], out: Path, meta: dict[str, str]) -> int:
    """Write a fresh database to `out` atomically. Returns the row count."""
    places = list(places)
    duplicates = Counter(
        k for p in places if (k := rules.duplicate_key(p.get("name"), p.get("address")))
    )
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.executescript(SCHEMA)
        n = 0
        for n, p in enumerate(places, start=1):
            row = {c: p.get(c) for c in COLUMNS}
            row["category_label"] = humanize_category(row["category"])
            row["name_norm"] = normalize(row["name"])
            socials = list(p.get("socials") or [])
            key = rules.duplicate_key(row["name"], row["address"])
            issues = rules.check({**row, "socials": socials}, duplicates[key] if key else 1)
            row["socials"] = json.dumps(socials)
            row["issues"] = json.dumps([{"code": i.code, "params": i.params} for i in issues])
            row["score"] = rules.score(issues)
            con.execute(
                """INSERT INTO places (rowid, id, name, address, postcode, category,
                       category_label, basic_category, lat, lon, confidence,
                       operating_status, source, source_record_id, website, phone,
                       socials, issues, score, name_norm)
                   VALUES (:rowid, :id, :name, :address, :postcode, :category,
                       :category_label, :basic_category, :lat, :lon, :confidence,
                       :operating_status, :source, :source_record_id, :website, :phone,
                       :socials, :issues, :score, :name_norm)""",
                {"rowid": n, **row},
            )
            con.execute(
                "INSERT INTO places_fts (rowid, name, address) VALUES (?, ?, ?)",
                (n, row["name_norm"], normalize(row["address"])),
            )
        con.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [*meta.items(), ("place_count", str(n))],
        )
        con.execute("INSERT INTO places_fts (places_fts) VALUES ('optimize')")
        con.commit()
    finally:
        con.close()
    tmp.replace(out)
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DATA / "sf_places_raw.parquet")
    ap.add_argument("--out", type=Path, default=DATA / "places.db")
    args = ap.parse_args()

    manifest = json.loads((args.src.parent / "manifest.json").read_text())
    t = time.time()
    places = read_parquet(args.src)
    n = build(
        places,
        args.out,
        meta={
            "overture_release": manifest["release"],
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )
    size = args.out.stat().st_size / 1e6
    print(f"{n:,} places -> {args.out.relative_to(ROOT)} ({size:.1f} MB, {time.time() - t:.1f}s)")


if __name__ == "__main__":
    main()
