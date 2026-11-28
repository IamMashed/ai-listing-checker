"""Text helpers shared by the ETL (indexing) and the API (querying).

Both sides must normalize identically, otherwise "1829 Clement Street" typed by a
user would never match "1829 Clement St" as stored by Overture.
"""

import re
import unicodedata

# Overture stores SF addresses in USPS short form ("Clement St"). Map the long
# forms people type to the short forms in the data.
STREET_ABBREVIATIONS = {
    "street": "st",
    "avenue": "ave",
    "av": "ave",
    "boulevard": "blvd",
    "drive": "dr",
    "road": "rd",
    "place": "pl",
    "lane": "ln",
    "court": "ct",
    "terrace": "ter",
    "highway": "hwy",
    "square": "sq",
    "plaza": "plz",
    "alley": "aly",
    "circle": "cir",
    "parkway": "pkwy",
    "suite": "ste",
}

_TOKEN = re.compile(r"\w+")


def strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def tokens(value: str | None) -> list[str]:
    """Lowercase, accent-free word tokens with street suffixes abbreviated."""
    if not value:
        return []
    words = _TOKEN.findall(strip_accents(value).lower())
    return [STREET_ABBREVIATIONS.get(w, w) for w in words]


def normalize(value: str | None) -> str:
    return " ".join(tokens(value))


def humanize_category(slug: str | None) -> str | None:
    """'dim_sum_restaurant' -> 'Dim sum restaurant'."""
    if not slug:
        return None
    text = slug.replace("_", " ").strip()
    return text[:1].upper() + text[1:]
