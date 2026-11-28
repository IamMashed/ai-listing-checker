from app.search import build_match_query


def names(resp):
    return [r["name"] for r in resp.get_json()["results"]]


def test_match_query_quotes_tokens_as_prefixes():
    assert build_match_query("Golden Gate") == '"golden"* "gate"*'


def test_match_query_neutralizes_fts_syntax():
    # Operators and quotes must not reach FTS5 as syntax.
    assert build_match_query('dim" OR sum*') == '"dim"* "or"* "sum"*'
    assert build_match_query("*()^") is None


def test_single_character_returns_suggestions(client):
    assert len(names(client.get("/api/search?q=g"))) > 0


def test_search_by_name_prefix(client):
    assert names(client.get("/api/search?q=drag")) == ["Dragon Beaux"]


def test_search_by_address_with_long_street_suffix(client):
    resp = client.get("/api/search?q=1829 Clement Street")
    assert names(resp) == ["Golden Gate Dim Sum"]


def test_search_mixing_name_and_street(client):
    assert names(client.get("/api/search?q=golden clement")) == ["Golden Gate Dim Sum"]


def test_accent_insensitive(client):
    assert names(client.get("/api/search?q=cafe reveil")) == ["Café Réveille"]


def test_ranking_exact_then_prefix_then_other_matches(client):
    result = names(client.get("/api/search?q=golden"))
    # Exact name first, then names starting with the query (by confidence),
    # then places that only match elsewhere (address "Golden Gate Ave").
    assert result == ["Golden", "Golden Gate Bakery", "Golden Gate Dim Sum", "Gate Keepers LLC"]


def test_result_shape_includes_closed_status(client):
    result = client.get("/api/search?q=1829 clement").get_json()["results"][0]
    assert result == {
        "id": "p1",
        "name": "Golden Gate Dim Sum",
        "address": "1829 Clement St",
        "category": "Dim sum restaurant",
        "status": "permanently_closed",
    }


def test_blank_query_returns_empty(client):
    resp = client.get("/api/search?q=%20%20")
    assert resp.status_code == 200
    assert resp.get_json()["results"] == []


def test_no_match_returns_empty(client):
    assert names(client.get("/api/search?q=zzzxq")) == []


def test_too_long_query_is_rejected(client):
    resp = client.get("/api/search?q=" + "a" * 101)
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Bad Request"


def test_limit_is_respected(client, app):
    app.config["SEARCH_LIMIT"] = 2
    assert len(names(client.get("/api/search?q=g"))) == 2


def test_meta(client):
    data = client.get("/api/meta").get_json()
    assert data["overture_release"] == "test-release"
    from tests.conftest import COMPARE_PLACES, PLACES

    assert data["place_count"] == len(PLACES) + len(COMPARE_PLACES)


def test_missing_database_returns_503(tmp_path):
    from app import create_app
    from tests.conftest import TestConfig

    class Missing(TestConfig):
        DATABASE = str(tmp_path / "nope.db")

    resp = create_app(Missing).test_client().get("/api/search?q=a")
    assert resp.status_code == 503
    assert "build_db.py" in resp.get_json()["message"]


def test_unknown_route_returns_json_404(client):
    resp = client.get("/api/nope")
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "Not Found"
