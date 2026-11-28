from flask import abort

from app.api import bp
from app.db import get_db
from app.compare import build_comparison
from app.report import build_report


@bp.get("/places/<place_id>/report")
def place_report(place_id: str):
    row = get_db().execute("SELECT * FROM places WHERE id = ?", (place_id,)).fetchone()
    if row is None:
        abort(404, description="No San Francisco business with that id.")
    return build_report(dict(row))


@bp.get("/places/<place_id>/compare")
def place_compare(place_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM places WHERE id = ?", (place_id,)).fetchone()
    if row is None:
        abort(404, description="No San Francisco business with that id.")
    return build_comparison(db, dict(row))
