from flask import jsonify
from werkzeug.exceptions import HTTPException
from werkzeug.http import HTTP_STATUS_CODES

from app.api import bp
from app.db import DatabaseMissingError


def error_response(status_code: int, message: str | None = None):
    payload = {"error": HTTP_STATUS_CODES.get(status_code, "Unknown error")}
    if message:
        payload["message"] = message
    return jsonify(payload), status_code


def bad_request(message: str):
    return error_response(400, message)


@bp.app_errorhandler(HTTPException)
def handle_http_exception(e: HTTPException):
    return error_response(e.code or 500, e.description)


@bp.app_errorhandler(DatabaseMissingError)
def handle_missing_db(e: DatabaseMissingError):
    return error_response(503, str(e))
