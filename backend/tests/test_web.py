import pytest

from app import create_app
from tests.conftest import TestConfig


@pytest.fixture
def web(tmp_path, app):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>")
    (dist / "assets" / "index-abc123.js").write_text("console.log(1)")
    app.config["FRONTEND_DIST"] = str(dist)
    return app.test_client()


def test_root_serves_app_shell(web):
    resp = web.get("/")
    assert resp.status_code == 200
    assert b"<title>app</title>" in resp.data
    assert "no-cache" in resp.headers["Cache-Control"]


def test_client_routes_fall_back_to_app_shell(web):
    assert b"<title>app</title>" in web.get("/some/client/route").data


def test_fingerprinted_assets_are_cached_forever(web):
    resp = web.get("/assets/index-abc123.js")
    assert resp.status_code == 200
    cache = resp.headers["Cache-Control"]
    assert "immutable" in cache and "max-age=31536000" in cache
    assert "no-cache" not in cache


def test_unknown_api_route_stays_json(web):
    resp = web.get("/api/nope")
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "Not Found"


def test_api_still_works_alongside_frontend(web):
    assert web.get("/api/meta").status_code == 200


def test_missing_build_is_a_clear_404(tmp_path):
    class NoDist(TestConfig):
        FRONTEND_DIST = str(tmp_path / "missing")

    resp = create_app(NoDist).test_client().get("/")
    assert resp.status_code == 404
    assert "npm run build" in resp.get_json()["message"]
