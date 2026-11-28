"""Serve the built React app (frontend/dist) in production.

In development Vite serves the frontend and proxies /api here, so these routes
only matter once `npm run build` has produced the dist folder.
"""

from pathlib import Path

from flask import Blueprint, abort, current_app, send_from_directory

bp = Blueprint("web", __name__)

# Vite fingerprints everything under /assets, so it can be cached forever.
IMMUTABLE = 60 * 60 * 24 * 365


def _dist() -> Path:
    dist = Path(current_app.config["FRONTEND_DIST"])
    if not (dist / "index.html").exists():
        abort(404, description="Frontend not built. Run `npm run build` in frontend/.")
    return dist


@bp.get("/", defaults={"path": ""})
@bp.get("/<path:path>")
def frontend(path: str):
    if path.startswith("api/"):
        abort(404)  # unknown API route: JSON 404, never the HTML app
    dist = _dist()
    if path and (dist / path).is_file():
        response = send_from_directory(dist, path)
        if path.startswith("assets/"):
            response.cache_control.no_cache = None  # Flask adds no-cache by default
            response.cache_control.public = True
            response.cache_control.max_age = IMMUTABLE
            response.cache_control.immutable = True
        return response
    # Client-side routes (e.g. /?place=...) all load the app shell.
    response = send_from_directory(dist, "index.html")
    response.cache_control.no_cache = True
    return response
