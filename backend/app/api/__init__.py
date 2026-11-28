from flask import Blueprint

bp = Blueprint("api", __name__)

from app.api import errors, meta, places, search  # noqa: E402,F401
