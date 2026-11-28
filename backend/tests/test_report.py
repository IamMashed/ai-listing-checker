from app.report import build_report, example_query, source_info, street_of


def report(client, place_id):
    resp = client.get(f"/api/places/{place_id}/report")
    assert resp.status_code == 200
    return resp.get_json()


def test_street_of():
    assert street_of("1829 Clement St") == "Clement St"
    assert street_of("548 Market St #1234") == "Market St"
    assert street_of("1725 Montgomery St  Ste 200") == "Montgomery St"
    assert street_of("1030-1042 Polk St") == "Polk St"
    assert street_of("Fort Mason") is None
    assert street_of(None) is None


def test_example_query():
    assert example_query("Dim sum restaurant", "1829 Clement St") == (
        "where can I find a dim sum restaurant on Clement St?"
    )
    assert example_query("Art gallery", None) == "where can I find an art gallery in San Francisco?"
    assert example_query(None, "1 Main St") == "where can I find a business like yours on Main St?"


def test_source_info_links_to_facebook_page():
    assert source_info("meta", "123")["url"] == "https://www.facebook.com/123"
    assert source_info("meta", None)["url"] is None
    assert source_info("Microsoft", None)["url"] == "https://www.bingplaces.com"
    assert source_info("Microsoft", None)["cta"] == "Open Bing Places"
    assert source_info("BrightQuery", "x")["cta"] is None
    assert source_info("SomethingNew", "x")["label"] == "Another data provider"


def test_closed_business_report(client):
    data = report(client, "p1")
    assert data["place"]["name"] == "Golden Gate Dim Sum"
    assert (data["place"]["lat"], data["place"]["lon"]) == (37.78, -122.45)
    assert data["place"]["status"] == "permanently_closed"
    first = data["issues"][0]
    assert first["severity"] == "critical"
    assert first["title"] == "AI assistants think you've closed"
    assert "where can I find a dim sum restaurant on Clement St?" in first["detail"]
    assert "on your Facebook Page" in first["fix"]
    assert data["record"]["status"] == "Permanently closed"
    assert "Listed as open" not in data["looks_good"]


def test_complete_business_report(client):
    data = report(client, "p7")
    assert data["score"] == 100
    assert data["score_label"] == "Looking good"
    assert data["issues"] == []
    assert data["summary"] == {"critical": 0, "important": 0, "minor": 0}
    assert "Own website: perfectpho.com" in data["looks_good"]
    assert data["source"]["url"] == "https://www.facebook.com/fb-p7"


def test_duplicates_are_found_across_name_variants(client):
    for pid in ("p8", "p9"):
        titles = [i["title"] for i in report(client, pid)["issues"]]
        assert "You're listed 2 times" in titles


def test_platform_website_copy(client):
    titles = [i["title"] for i in report(client, "p8")["issues"]]
    assert "Your website is a Grubhub page" in titles


def test_unknown_place_is_404(client):
    resp = client.get("/api/places/nope/report")
    assert resp.status_code == 404
    assert resp.get_json()["message"] == "No San Francisco business with that id."


def _no_category_fix(source):
    place = {
        "id": "x", "name": "Stanyan Park Hotel", "address": "750 Stanyan St",
        "category_label": None, "operating_status": "open", "confidence": 1.0,
        "website": None, "phone": None, "socials": "[]", "score": 70,
        "source": source, "source_record_id": "1",
        "issues": '[{"code": "no_category", "params": {}}]', "lat": 0, "lon": 0,
    }
    [issue] = build_report(place)["issues"]
    return issue["fix"]


def test_no_category_fix_is_specific_to_each_source():
    assert "specific business category" in _no_category_fix("meta")
    assert _no_category_fix("Microsoft").startswith("In Bing Places for Business, edit your listing")
    assert "suggest an edit" in _no_category_fix("Foursquare")


def test_no_category_fix_falls_back_to_generic_text():
    assert _no_category_fix("Uberall") == "Set your business category in your Uberall account."
