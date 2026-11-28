import importlib.util
from pathlib import Path

import pytest

from app import create_app
from config import Config

ETL = Path(__file__).resolve().parents[2] / "etl" / "build_db.py"
_spec = importlib.util.spec_from_file_location("build_db", ETL)
build_db = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_db)


def place(id, name, address=None, category=None, confidence=0.9, status="open", **extra):
    return {
        "id": id, "name": name, "address": address, "postcode": None,
        "category": category, "basic_category": None, "lat": 37.78, "lon": -122.45,
        "confidence": confidence, "operating_status": status, "source": "meta",
        "source_record_id": f"fb-{id}", "website": None, "phone": None, "socials": [],
        **extra,
    }


PLACES = [
    place("p1", "Golden Gate Dim Sum", "1829 Clement St", "dim_sum_restaurant", 0.92, "permanently_closed"),
    place("p2", "Dragon Beaux", "5700 Geary Blvd", "dim_sum_restaurant", 0.99),
    place("p3", "Golden Gate Bakery", "1029 Grant Ave", "bakery", 0.95),
    place("p4", "Gate Keepers LLC", "100 Golden Gate Ave", None, 0.40),
    place("p5", "Café Réveille", "200 Missouri St", "coffee_shop", 0.97),
    place("p6", "Golden", "1 Main St", None, 0.30),
    # A complete listing, and a duplicate pair that differs only by "Restaurant".
    place("p7", "Perfect Pho", "10 Irving St", "vietnamese_restaurant", 0.99,
          website="https://perfectpho.com", phone="+14155550100",
          socials=["https://www.instagram.com/perfectpho"]),
    place("p8", "Hong Kong Lounge", "5322 Geary Blvd", "dim_sum_restaurant", 0.95,
          website="https://grubhub.com/restaurant/hkl", phone="+14155550101",
          socials=["https://www.facebook.com/123"]),
    place("p9", "Hong KONG Lounge Restaurant", "5322 Geary Blvd", "restaurant", 0.83),
]

# A separate neighborhood for nearby-competitor tests (~4 km from the places
# above). 0.0009 degrees of latitude is roughly 100 m.
LAT, LON = 37.75, -122.42


def nearby(id, name, meters_north, category="dim_sum_restaurant", basic="restaurant", **kw):
    kw.setdefault("address", f"{id} Test St")
    return place(id, name, kw.pop("address"), category, kw.pop("confidence", 0.95),
                 kw.pop("status", "open"), basic_category=basic,
                 lat=LAT + meters_north / 111_320, lon=LON, **kw)


COMPARE_PLACES = [
    nearby("c1", "Target Dim Sum", 0, address="1 Test St", status="permanently_closed"),
    nearby("c2", "Near Dim Sum", 200),
    nearby("c3", "Mid Dim Sum", 500),
    nearby("c4", "Closed Dim Sum", 100, status="permanently_closed"),
    nearby("c5", "Doubtful Dim Sum", 120, confidence=0.3),
    nearby("c6", "Far Dim Sum", 2_000),
    nearby("c7", "Italian Place", 300, category="italian_restaurant"),
    nearby("c8", "Foo Holdings Inc", 50, source="BrightQuery"),
    nearby("c9", "Target Dim Sum Restaurant", 0, address="1 Test St"),
    nearby("c10", "Bakery Next Door", 30, category="bakery", basic="bakery"),
    nearby("c11", "Mystery Spot", 40, category=None, basic=None),
]


class TestConfig(Config):
    TESTING = True
    SEARCH_LIMIT = 8


@pytest.fixture
def app(tmp_path):
    db_path = tmp_path / "places.db"
    build_db.build(PLACES + COMPARE_PLACES, db_path, meta={"overture_release": "test-release"})

    class Cfg(TestConfig):
        DATABASE = str(db_path)

    return create_app(Cfg)


@pytest.fixture
def client(app):
    return app.test_client()
