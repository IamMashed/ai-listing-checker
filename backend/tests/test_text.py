from app.text import humanize_category, normalize


def test_normalize_abbreviates_street_suffixes():
    assert normalize("1829 Clement Street") == "1829 clement st"
    assert normalize("5700 Geary Boulevard") == "5700 geary blvd"


def test_normalize_strips_accents_and_punctuation():
    assert normalize("Café Réveille!") == "cafe reveille"


def test_normalize_handles_empty():
    assert normalize(None) == ""
    assert normalize("   ") == ""


def test_humanize_category():
    assert humanize_category("dim_sum_restaurant") == "Dim sum restaurant"
    assert humanize_category(None) is None
