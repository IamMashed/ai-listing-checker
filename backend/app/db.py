"""Read-only access to the SQLite database produced by the ETL."""

import sqlite3
from pathlib import Path

from flask import Flask, current_app, g


class DatabaseMissingError(RuntimeError):
    pass


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        if not path.exists():
            raise DatabaseMissingError(
                f"{path} not found. Build it with: python etl/build_db.py"
            )
        # The app never writes; open read-only so a bug can't corrupt the data.
        g.db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
