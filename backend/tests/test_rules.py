from app.rules import check, duplicate_key, platform_for, score, website_domain

COMPLETE = {
    "name": "Perfect Pho",
    "address": "10 Irving St",
    "category": "vietnamese_restaurant",
    "confidence": 0.99,
    "operating_status": "open",
    "website": "https://perfectpho.com",
    "phone": "+14155550100",
    "socials": ["https://www.instagram.com/perfectpho"],
}


def codes(place, duplicate_count=1):
    return [i.code for i in check(place, duplicate_count)]


def test_complete_listing_has_no_issues():
    assert codes(COMPLETE) == []
    assert score(check(COMPLETE)) == 100


def test_closed_is_critical_and_first():
    issues = check({**COMPLETE, "operating_status": "permanently_closed", "socials": []})
    assert [i.code for i in issues] == ["closed", "no_socials"]
    assert issues[0].severity == "critical"
    assert score(issues) == 100 - 30 - 3


def test_missing_status_is_minor():
    assert codes({**COMPLETE, "operating_status": None}) == ["no_status"]


def test_low_confidence_carries_value():
    [issue] = check({**COMPLETE, "confidence": 0.304})
    assert issue.code == "low_confidence"
    assert issue.params == {"confidence": 0.3}


def test_confidence_at_threshold_is_fine():
    assert codes({**COMPLETE, "confidence": 0.5}) == []


def test_status_text_in_name():
    assert codes({**COMPLETE, "name": "Marina Branch Closed 10/12 for Holiday"}) == ["name_has_status"]
    # A word like "Holiday" alone is a legitimate name.
    assert codes({**COMPLETE, "name": "Tenderloin Tessie Holiday Dinners"}) == []


def test_platform_website_detected_with_subdomains():
    [issue] = check({**COMPLETE, "website": "https://food.orders.co/0rnygoic"})
    assert issue.code == "platform_website"
    assert issue.params == {"platform": "an online-ordering service", "domain": "food.orders.co"}


def test_blank_website_counts_as_missing():
    assert codes({**COMPLETE, "website": "  "}) == ["no_website"]


def test_duplicate_count_is_reported():
    [issue] = check(COMPLETE, duplicate_count=3)
    assert issue.code == "duplicate" and issue.params == {"count": 3}


def test_score_never_negative():
    worst = {"name": "Closed", "operating_status": "permanently_closed", "confidence": 0.1,
             "socials": []}
    assert score(check(worst, duplicate_count=2)) == 0


def test_website_domain():
    assert website_domain("getkeyto.com") == "getkeyto.com"
    assert website_domain("HTTP://WWW.Example.com/contact") == "example.com"
    assert website_domain("") is None


def test_platform_for_does_not_match_lookalikes():
    assert platform_for("yelp.com") == "Yelp"
    assert platform_for("notyelp.com") is None


def test_duplicate_key_ignores_noise_words_case_and_suffixes():
    assert duplicate_key("Hong Kong Lounge", "5322 Geary Blvd") == duplicate_key(
        "Hong KONG Lounge Restaurant", "5322 Geary Boulevard"
    )
    assert duplicate_key("Restaurant", "1 Main St") is None
    assert duplicate_key("Cafe", None) is None
