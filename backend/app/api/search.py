from flask import current_app, request

from app.api import bp
from app.api.errors import bad_request
from app.db import get_db
from app.search import search_places


@bp.get("/search")
def search():
    query = request.args.get("q", "").strip()
    if len(query) > current_app.config["SEARCH_MAX_QUERY_LENGTH"]:
        return bad_request("Query is too long.")
    results = search_places(get_db(), query, current_app.config["SEARCH_LIMIT"])
    return {"query": query, "results": results}
