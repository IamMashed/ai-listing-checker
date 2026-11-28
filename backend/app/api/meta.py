from app.api import bp
from app.db import get_db


@bp.get("/meta")
def meta():
    """Dataset facts for the UI footer, e.g. 'Overture 2026-11-18.0 · 76,025 places'."""
    rows = get_db().execute("SELECT key, value FROM meta").fetchall()
    data = {r["key"]: r["value"] for r in rows}
    return {
        "overture_release": data.get("overture_release"),
        "place_count": int(data.get("place_count", 0)),
        "built_at": data.get("built_at"),
    }
