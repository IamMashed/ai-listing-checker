"""Type-ahead search over SF places by business name and/or address."""

import sqlite3

from app.text import normalize, tokens

MAX_TOKENS = 8


def build_match_query(query: str) -> str | None:
    """'Golden Gate Clement' -> '"golden"* "gate"* "clement"*' (all must match).

    Tokens only contain word characters, so quoting them is enough to keep
    user input from being parsed as FTS5 syntax.
    """
    words = tokens(query)[:MAX_TOKENS]
    if not words:
        return None
    return " ".join(f'"{w}"*' for w in words)


def search_places(db: sqlite3.Connection, query: str, limit: int) -> list[dict]:
    match = build_match_query(query)
    if match is None:
        return []
    q_norm = normalize(query)
    rows = db.execute(
        """
        SELECT p.id, p.name, p.address, p.category_label, p.operating_status
        FROM places_fts
        JOIN places p ON p.rowid = places_fts.rowid
        WHERE places_fts MATCH :match
        ORDER BY
            p.name_norm = :q DESC,                          -- exact name first
            substr(p.name_norm, 1, length(:q)) = :q DESC,   -- then names starting with it
            -- Within those groups bm25 mostly rewards short records (e.g. ones with
            -- no address), so let confidence lead; relevance breaks ties.
            CASE WHEN substr(p.name_norm, 1, length(:q)) = :q THEN -p.confidence END,
            bm25(places_fts, 10.0, 4.0),                    -- name hits outweigh address hits
            p.confidence DESC
        LIMIT :limit
        """,
        {"match": match, "q": q_norm, "limit": limit},
    ).fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "address": r["address"],
            "category": r["category_label"],
            "status": r["operating_status"],
        }
        for r in rows
    ]
