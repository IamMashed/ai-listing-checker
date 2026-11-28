"""Find a place's closest similar businesses and summarize each for comparison."""

import json
import math
import re
import sqlite3

from app.rules import (
    CRITICAL,
    LOW_CONFIDENCE,
    PENALTY,
    SEVERITY,
    duplicate_key,
    platform_for,
    website_domain,
)
from app.report import scorecard_label

COMPETITOR_COUNT = 5
# Search radii in metres: same category first, then the broader category.
SAME_CATEGORY_RADIUS = 1_500
SIMILAR_CATEGORY_RADIUS = 5_000
# Fetch extra candidates so filtering (duplicates, registry records) can't starve us.
CANDIDATE_POOL = 40

METERS_PER_DEG_LAT = 111_320

# Business-registration records with a corporate name ("Amie Business Services
# Center Inc" filed as a restaurant) are usually not storefronts. Real shops from
# the same source ("Iza Ramen") don't carry the suffix, so they still count.
_CORPORATE_SUFFIX = re.compile(r"\b(inc|llc|corp|corporation|ltd)\.?\s*$", re.IGNORECASE)


def is_registry_entity(place: dict) -> bool:
    return place.get("source") == "BrightQuery" and bool(_CORPORATE_SUFFIX.search(place["name"]))


def meters_per_deg_lon(lat: float) -> float:
    return METERS_PER_DEG_LAT * math.cos(math.radians(lat))


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Equirectangular approximation; accurate to well under 1% at city scale."""
    dx = (lon2 - lon1) * meters_per_deg_lon((lat1 + lat2) / 2)
    dy = (lat2 - lat1) * METERS_PER_DEG_LAT
    return math.hypot(dx, dy)


def _candidates(db: sqlite3.Connection, target: dict, column: str, radius: float) -> list[dict]:
    lat, lon = target["lat"], target["lon"]
    dlat = radius / METERS_PER_DEG_LAT
    dlon = radius / meters_per_deg_lon(lat)
    kx = meters_per_deg_lon(lat)
    rows = db.execute(
        f"""
        SELECT * FROM places
        WHERE {column} = :value
          AND lat BETWEEN :lat - :dlat AND :lat + :dlat
          AND lon BETWEEN :lon - :dlon AND :lon + :dlon
          AND id <> :id
          -- Not real competition: closed, or too doubtful to recommend.
          AND coalesce(operating_status, '') <> 'permanently_closed'
          AND coalesce(confidence, 0) >= :min_conf
        ORDER BY ((lat - :lat) * :ky) * ((lat - :lat) * :ky)
               + ((lon - :lon) * :kx) * ((lon - :lon) * :kx)
        LIMIT :pool
        """,
        {
            "value": target[column], "lat": lat, "lon": lon, "dlat": dlat, "dlon": dlon,
            "id": target["id"], "min_conf": LOW_CONFIDENCE, "ky": METERS_PER_DEG_LAT,
            "kx": kx, "pool": CANDIDATE_POOL,
        },
    ).fetchall()
    return [dict(r) for r in rows]


def nearby_competitors(db: sqlite3.Connection, target: dict) -> list[dict]:
    """Up to COMPETITOR_COUNT closest similar businesses, nearest first.

    Each result gets `distance_m` and `match` ('same' category or 'similar').
    """
    if not target.get("category"):
        return []
    own_key = duplicate_key(target["name"], target.get("address"))
    chosen: list[dict] = []
    seen: set[str] = set()

    tiers = [("category", SAME_CATEGORY_RADIUS)]
    if target.get("basic_category"):
        tiers.append(("basic_category", SIMILAR_CATEGORY_RADIUS))

    for column, radius in tiers:
        for c in _candidates(db, target, column, radius):
            if len(chosen) == COMPETITOR_COUNT:
                break
            if c["id"] in seen or is_registry_entity(c):
                continue
            if own_key and duplicate_key(c["name"], c.get("address")) == own_key:
                continue
            d = distance_m(target["lat"], target["lon"], c["lat"], c["lon"])
            if d > radius:  # the bounding box is a square; trim its corners
                continue
            seen.add(c["id"])
            match = "same" if c["category"] == target["category"] else "similar"
            chosen.append({**c, "distance_m": round(d), "match": match})
    chosen.sort(key=lambda c: c["distance_m"])
    return chosen


def summarize(place: dict) -> dict:
    """One comparison column: the facts an owner would compare side by side."""
    codes = {i["code"] for i in json.loads(place["issues"])}
    domain = website_domain(place.get("website"))
    if "closed" in codes:
        status = "closed"
    elif "temporarily_closed" in codes:
        status = "temporarily_closed"
    elif "no_status" in codes:
        status = "unknown"
    else:
        status = "open"
    issue_counts = {"critical": 0, "important": 0, "minor": 0}
    for code in codes:
        issue_counts[SEVERITY[code]] += 1
    return {
        "id": place["id"],
        "name": place["name"],
        "address": place.get("address"),
        "category": place.get("category_label"),
        "lat": place["lat"],
        "lon": place["lon"],
        "score": place["score"],
        "score_label": scorecard_label(place["score"]),
        "issues": issue_counts,
        "checks": {
            "status": status,
            "category": place.get("category_label"),
            "website": None if domain is None else {"domain": domain, "platform": platform_for(domain)},
            "phone": bool(place.get("phone")),
            "socials": len(json.loads(place.get("socials") or "[]")),
            "confidence": place.get("confidence"),
            "single_listing": "duplicate" not in codes,
        },
    }


def build_comparison(db: sqlite3.Connection, target: dict) -> dict:
    competitors = nearby_competitors(db, target)
    target_summary = summarize(target)
    columns = []
    for c in competitors:
        s = summarize(c)
        s["distance_m"] = c["distance_m"]
        s["match"] = c["match"]
        columns.append(s)

    critical = target_summary["issues"]["critical"]
    avg = round(sum(c["score"] for c in columns) / len(columns)) if columns else None
    return {
        "target": target_summary,
        "competitors": columns,
        "average_score": avg,
        # Score if every critical issue were fixed (the most motivating number).
        "score_if_critical_fixed": min(100, target["score"] + PENALTY[CRITICAL] * critical) if critical else None,
        "reason": None if columns else ("no_category" if not target.get("category") else "none_nearby"),
    }
