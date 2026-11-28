import os
from pathlib import Path

from dotenv import load_dotenv

basedir = Path(__file__).resolve().parent
load_dotenv(basedir / ".env")


class Config:
    # Built by etl/build_db.py. Overridable so a deploy can point elsewhere.
    DATABASE = os.environ.get("DATABASE") or str(basedir.parent / "data" / "places.db")
    # Built React app, served by app/web.py in production.
    FRONTEND_DIST = os.environ.get("FRONTEND_DIST") or str(basedir.parent / "frontend" / "dist")
    SEARCH_LIMIT = int(os.environ.get("SEARCH_LIMIT") or 8)
    SEARCH_MAX_QUERY_LENGTH = 100
