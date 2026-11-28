"""Turn stored issue codes into the owner-facing report (all copy lives here)."""

import json
import re

from app.rules import SEVERITY, SEVERITY_ORDER, Issue, website_domain

# Where each source's data is managed, so we can say exactly where to fix it.
# `url` may use {record_id}, the record's id at that source.
SOURCES = {
    "meta": {
        "label": "Facebook (Meta)",
        "where": "on your Facebook Page",
        "url": "https://www.facebook.com/{record_id}",
        "cta": "Open your Facebook Page",
    },
    "Microsoft": {
        "label": "Bing (Microsoft)",
        "where": "in Bing Places for Business",
        "url": "https://www.bingplaces.com",
        "cta": "Open Bing Places",
    },
    "Foursquare": {
        "label": "Foursquare",
        "where": "on your Foursquare listing",
        "url": "https://foursquare.com/v/{record_id}",
        "cta": "Open your Foursquare listing",
    },
    "AllThePlaces": {
        "label": "Your website's store locator",
        "where": "in the store locator on your own website",
        "url": None,
    },
    "BrightQuery": {
        "label": "Business registration data (BrightQuery)",
        "where": "in your registered business details",
        "url": None,
    },
    "Uberall": {"label": "Uberall", "where": "in your Uberall account", "url": None},
    "PinMeTo": {"label": "PinMeTo", "where": "in your PinMeTo account", "url": None},
    "Birdeye": {"label": "Birdeye", "where": "in your Birdeye account", "url": None},
    "DAC": {"label": "DAC", "where": "in your DAC listing-management account", "url": None},
}
UNKNOWN_SOURCE = {"label": "Another data provider", "where": "with the provider that lists you", "url": None}

# title, detail, fix. Placeholders: {name} {query} {where} plus the issue's params.
# {where} carries its own preposition: "on your Facebook Page", "in Bing Places".
TEMPLATES = {
    "closed": (
        "AI assistants think you've closed",
        "Asked “{query}”, an assistant reading this data would skip {name} or say it has "
        "closed. If you're still open, fix this first.",
        "Update your status and hours {where} so they show you're open. The closed flag "
        "comes from activity signals, so a recently updated listing helps.",
    ),
    "temporarily_closed": (
        "You're listed as temporarily closed",
        "Assistants will tell people {name} is closed for now and suggest somewhere else.",
        "If you've reopened, update your status and hours {where}.",
    ),
    "no_category": (
        "Assistants don't know what kind of business you are",
        "With no category, {name} can't come up when someone asks for a type of business, "
        "like coffee, a dentist or a hair salon nearby.",
        "Set your business category {where}.",
    ),
    "low_confidence": (
        "Assistants may doubt you exist",
        "The data is only {confidence_pct}% confident that {name} is a real, current business. "
        "Assistants tend to leave low-confidence places out of recommendations.",
        "Complete your listing {where}: hours, phone number and website.",
    ),
    "name_has_status": (
        "Your name includes status text",
        "Your business name is stored as “{name}”. Assistants will repeat it word for word.",
        "Change the name {where} to just your business name.",
    ),
    "no_address": (
        "No street address",
        "Assistants know roughly where you are, but can't give people your address.",
        "Add your full street address {where}.",
    ),
    "no_website": (
        "No website listed",
        "When someone asks for your website, assistants have nothing to give them.",
        "Add your website {where}.",
    ),
    "platform_website": (
        "Your website is a {platform} page",
        "Your listed website is {domain}, so assistants send people there instead of to a "
        "site you control.",
        "If you have your own website, list it {where}.",
    ),
    "duplicate": (
        "You're listed {count} times",
        "Duplicate listings can split your details, so assistants may show outdated "
        "information from the other copy.",
        "Merge or remove the duplicate listing {where}.",
    ),
    "no_phone": (
        "No phone number",
        "Assistants can't tell customers how to call you.",
        "Add your phone number {where}.",
    ),
    "no_socials": (
        "No social links",
        "Assistants can't point people to your Instagram or Facebook.",
        "Add your social profiles {where}.",
    ),
    "no_status": (
        "No open/closed status",
        "Assistants can't confirm you're open, so they may hedge or suggest a competitor "
        "they can confirm.",
        "Keep your listing {where} active and up to date with your hours.",
    ),
}

# Fix text that differs by provider, keyed by (issue code, source). Anything not
# listed uses the generic fix in TEMPLATES. Menu paths are deliberately general:
# provider UIs change, and a wrong path is worse than a plain instruction.
FIX_OVERRIDES = {
    ("no_category", "meta"): (
        "In your Facebook Page settings, choose a specific business category (for "
        "example “Bakery”, not “Artist” or “Public figure”). Personal or general "
        "categories often don't carry over as a business type."
    ),
    ("no_category", "Microsoft"): (
        "In Bing Places for Business, edit your listing and choose the business "
        "category that fits best."
    ),
    ("no_category", "Foursquare"): (
        "On your Foursquare listing, suggest an edit that sets your venue's category."
    ),
}

STATUS_LABELS = {
    "open": "Open",
    "permanently_closed": "Permanently closed",
    "temporarily_closed": "Temporarily closed",
    None: "Unknown",
}

_STREET = re.compile(
    r"^\s*\d+[A-Za-z]?(?:-\d+[A-Za-z]?)?\s+(?P<street>.+?)"
    r"(?:\s*(?:#|\b(?:ste|suite|fl|floor|unit|apt|rm|room)\b).*)?\s*$",
    re.IGNORECASE,
)


def street_of(address: str | None) -> str | None:
    """'1829 Clement St' -> 'Clement St'; '548 Market St #1234' -> 'Market St'."""
    if not address:
        return None
    m = _STREET.match(address)
    return m.group("street").rstrip(".,") if m else None


def with_article(phrase: str) -> str:
    return ("an " if phrase[:1].lower() in "aeiou" else "a ") + phrase


def example_query(category_label: str | None, address: str | None) -> str:
    """What a customer might ask an assistant: 'where can I find a dim sum
    restaurant on Clement St?'"""
    what = with_article(category_label.lower()) if category_label else "a business like yours"
    street = street_of(address)
    where = f"on {street}" if street else "in San Francisco"
    return f"where can I find {what} {where}?"


def scorecard_label(score: int) -> str:
    if score >= 90:
        return "Looking good"
    if score >= 70:
        return "A few gaps"
    if score >= 40:
        return "Needs attention"
    return "At risk"


def source_info(source: str | None, record_id: str | None) -> dict:
    info = SOURCES.get(source or "", UNKNOWN_SOURCE)
    url = info["url"]
    if url and "{record_id}" in url:
        url = url.format(record_id=record_id) if record_id else None
    cta = info.get("cta") if url else None
    return {"label": info["label"], "where": info["where"], "url": url, "cta": cta}


def render_issue(issue: Issue, place: dict, source: dict) -> dict:
    title, detail, fix = TEMPLATES[issue.code]
    fix = FIX_OVERRIDES.get((issue.code, place.get("source")), fix)
    params = dict(issue.params)
    if "confidence" in params:
        params["confidence_pct"] = round(params["confidence"] * 100)
    values = {
        "name": place["name"],
        "query": example_query(place.get("category_label"), place.get("address")),
        "where": source["where"],
        **params,
    }
    return {
        "code": issue.code,
        "severity": issue.severity,
        "title": title.format(**values),
        "detail": detail.format(**values),
        "fix": fix.format(**values),
    }


def looks_good(place: dict, codes: set[str]) -> list[str]:
    good = []
    if place.get("operating_status") == "open":
        good.append("Listed as open")
    if "no_category" not in codes:
        good.append(f"Category: {place['category_label']}")
    if not codes & {"no_website", "platform_website"}:
        good.append(f"Own website: {website_domain(place['website'])}")
    if "no_phone" not in codes:
        good.append("Phone number")
    if "no_address" not in codes:
        good.append("Street address")
    if "no_socials" not in codes:
        good.append("Social links")
    if "low_confidence" not in codes and place.get("confidence") is not None:
        good.append(f"High confidence ({round(place['confidence'] * 100)}%)")
    if "duplicate" not in codes:
        good.append("Listed only once")
    return good


def build_report(place: dict) -> dict:
    """`place` is a row from the places table (issues stored as JSON)."""
    issues = [Issue(i["code"], i.get("params", {})) for i in json.loads(place["issues"])]
    source = source_info(place.get("source"), place.get("source_record_id"))
    rendered = [render_issue(i, place, source) for i in issues]
    codes = {i.code for i in issues}
    return {
        "place": {
            "id": place["id"],
            "name": place["name"],
            "address": place.get("address"),
            "category": place.get("category_label"),
            "status": place.get("operating_status"),
            "lat": place["lat"],
            "lon": place["lon"],
        },
        "score": place["score"],
        "score_label": scorecard_label(place["score"]),
        "summary": {s: sum(1 for i in issues if i.severity == s) for s in SEVERITY_ORDER},
        "issues": rendered,
        "looks_good": looks_good(place, codes),
        # The raw facts, so owners see exactly what assistants read.
        "record": {
            "name": place["name"],
            "category": place.get("category_label"),
            "address": place.get("address"),
            "website": place.get("website"),
            "phone": place.get("phone"),
            "socials": json.loads(place.get("socials") or "[]"),
            "status": STATUS_LABELS.get(place.get("operating_status"), "Unknown"),
            "confidence": place.get("confidence"),
        },
        "source": source,
    }


# Keep templates and rules in sync; fail fast at import if a code is missing.
assert set(TEMPLATES) == set(SEVERITY), set(TEMPLATES) ^ set(SEVERITY)
assert all(code in TEMPLATES and src in SOURCES for code, src in FIX_OVERRIDES)
