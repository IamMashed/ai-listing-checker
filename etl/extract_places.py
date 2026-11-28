"""Extract San Francisco places from Overture Maps (one-time, reproducible).

Steps:
  1. Fetch the official San Francisco city boundary from Overture's divisions theme.
  2. Pull every place whose point falls inside that boundary.
  3. Write both to data/ as GeoParquet-compatible Parquet (geometry as WKB).

Usage:
    python etl/extract_places.py [--release 2026-11-18.0]
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb

DEFAULT_RELEASE = "2026-11-18.0"
BASE = "s3://overturemaps-us-west-2/release/{release}/theme={theme}/type={type}/*"

# Generous box around SF (incl. Treasure Island) used to prune Parquet row groups.
# The real clip uses the city boundary polygon.
BBOX = dict(xmin=-122.53, ymin=37.70, xmax=-122.34, ymax=37.84)

OUT = Path(__file__).resolve().parent.parent / "data"


def bbox_filter(alias: str = "") -> str:
    p = f"{alias}." if alias else ""
    return (
        f"{p}bbox.xmin <= {BBOX['xmax']} AND {p}bbox.xmax >= {BBOX['xmin']} "
        f"AND {p}bbox.ymin <= {BBOX['ymax']} AND {p}bbox.ymax >= {BBOX['ymin']}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", default=DEFAULT_RELEASE)
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    con.sql("SET s3_region='us-west-2'; SET geometry_always_xy = true;")

    t = time.time()
    print(f"[1/2] SF boundary from divisions ({args.release}) ...")
    con.sql(f"""
        CREATE TABLE sf_boundary AS
        SELECT id, names.primary AS name, subtype, class, geometry
        FROM read_parquet('{BASE.format(release=args.release, theme="divisions", type="division_area")}',
                          hive_partitioning=1)
        WHERE {bbox_filter()}
          AND country = 'US'
          AND region = 'US-CA'
          -- SF is a consolidated city-county; Overture files it as a county.
          AND subtype IN ('locality', 'county')
          AND names.primary = 'San Francisco'
    """)
    rows = con.sql("SELECT name, subtype, class, ST_Area_Spheroid(geometry)/1e6 AS km2 FROM sf_boundary").fetchall()
    print("      ", rows, f"({time.time() - t:.0f}s)")
    if not rows:
        raise SystemExit("SF boundary not found")
    # If several match, prefer the land polygon, then locality over county.
    con.sql("""
        CREATE TABLE sf AS SELECT * FROM sf_boundary
        ORDER BY (class = 'land') DESC, (subtype = 'locality') DESC LIMIT 1
    """)
    con.sql(f"COPY sf TO '{OUT / 'sf_boundary.parquet'}' (FORMAT parquet)")

    t = time.time()
    print("[2/2] Places inside the boundary ...")
    con.sql(f"""
        CREATE TABLE places AS
        SELECT p.*
        FROM read_parquet('{BASE.format(release=args.release, theme="places", type="place")}',
                          hive_partitioning=1) p, sf
        WHERE {bbox_filter("p")}
          AND ST_Intersects(sf.geometry, p.geometry)
    """)
    n = con.sql("SELECT count(*) FROM places").fetchall()[0][0]
    con.sql(f"COPY places TO '{OUT / 'sf_places_raw.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    size = (OUT / "sf_places_raw.parquet").stat().st_size / 1e6
    print(f"       {n:,} places -> data/sf_places_raw.parquet ({size:.1f} MB, {time.time() - t:.0f}s)")

    manifest = {
        "release": args.release,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "place_count": n,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
