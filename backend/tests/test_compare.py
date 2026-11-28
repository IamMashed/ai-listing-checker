from app.compare import distance_m, is_registry_entity


def compare(client, place_id):
    resp = client.get(f"/api/places/{place_id}/compare")
    assert resp.status_code == 200
    return resp.get_json()


def test_distance_is_accurate_at_city_scale():
    # 0.009 deg latitude is ~1 km anywhere.
    assert round(distance_m(37.75, -122.42, 37.759, -122.42)) == 1002


def test_competitors_nearest_first_with_filters(client):
    data = compare(client, "c1")
    names = [c["name"] for c in data["competitors"]]
    # Excluded: closed (c4), low confidence (c5), registry record (c8), the
    # target's own duplicate (c9), different category (c10), uncategorized (c11).
    assert names == ["Near Dim Sum", "Italian Place", "Mid Dim Sum", "Far Dim Sum"]
    assert [c["distance_m"] for c in data["competitors"]] == [200, 300, 500, 2000]


def test_match_reflects_category_not_search_tier(client):
    matches = {c["name"]: c["match"] for c in compare(client, "c1")["competitors"]}
    assert matches["Italian Place"] == "similar"
    # Found by the wider search, but it is the same category.
    assert matches["Far Dim Sum"] == "same"


def test_summary_numbers(client):
    data = compare(client, "c1")
    scores = [c["score"] for c in data["competitors"]]
    assert data["average_score"] == round(sum(scores) / len(scores))
    target = data["target"]
    assert target["checks"]["status"] == "closed"
    # Closed is the one critical issue: fixing it adds its full penalty.
    assert target["issues"]["critical"] == 1
    assert data["score_if_critical_fixed"] == target["score"] + 30


def test_column_shape(client):
    col = compare(client, "c1")["competitors"][0]
    assert set(col) >= {"id", "name", "lat", "lon", "score", "score_label", "checks",
                        "issues", "distance_m", "match"}
    assert set(col["checks"]) == {"status", "category", "website", "phone", "socials",
                                  "confidence", "single_listing"}


def test_no_category_cannot_be_compared(client):
    data = compare(client, "c11")
    assert data["competitors"] == []
    assert data["reason"] == "no_category"


def test_isolated_business_has_no_competitors(client):
    data = compare(client, "p5")  # the only coffee shop in the fixtures
    assert data["competitors"] == []
    assert data["reason"] == "none_nearby"


def test_registry_entity_detection():
    assert is_registry_entity({"source": "BrightQuery", "name": "Foo Holdings Inc."})
    assert not is_registry_entity({"source": "BrightQuery", "name": "Iza Ramen"})
    assert not is_registry_entity({"source": "meta", "name": "Foo Holdings Inc"})


def test_unknown_place_is_404(client):
    assert client.get("/api/places/nope/compare").status_code == 404
