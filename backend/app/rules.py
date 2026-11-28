"""Listing checks: what's wrong with a place record, from an AI assistant's view.

Pure functions over plain dicts so the ETL can run them for every place (and
tests can run them on hand-made records). Each check yields an Issue with a
stable `code` and the `params` its message template needs; wording lives in
app/report.py so copy changes don't require rebuilding the data.
"""

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.text import normalize, tokens

CRITICAL, IMPORTANT, MINOR = "critical", "important", "minor"
SEVERITY_ORDER = (CRITICAL, IMPORTANT, MINOR)
PENALTY = {CRITICAL: 30, IMPORTANT: 10, MINOR: 3}

SEVERITY = {
    "closed": CRITICAL,
    "no_category": CRITICAL,
    "low_confidence": CRITICAL,
    "name_has_status": CRITICAL,
    "temporarily_closed": IMPORTANT,
    "no_address": IMPORTANT,
    "no_website": IMPORTANT,
    "platform_website": IMPORTANT,
    "duplicate": IMPORTANT,
    "no_phone": IMPORTANT,
    "no_socials": MINOR,
    "no_status": MINOR,
}

LOW_CONFIDENCE = 0.5

# Sites that host a page *about* a business rather than being its own website.
# Matched against the registered domain and its subdomains.
PLATFORM_DOMAINS = {
    "facebook.com": "Facebook",
    "instagram.com": "Instagram",
    "linktr.ee": "Linktree",
    "yelp.com": "Yelp",
    "grubhub.com": "Grubhub",
    "doordash.com": "DoorDash",
    "ubereats.com": "Uber Eats",
    "toasttab.com": "Toast",
    "orders.co": "an online-ordering service",
    "square.site": "Square",
    "business.site": "Google Business",
    "sites.google.com": "Google Sites",
    "millionsofcafes.com": "a cafe directory",
    "tripadvisor.com": "Tripadvisor",
}

# Words that don't distinguish one listing from another when spotting duplicates
# ("Hong Kong Lounge" vs "Hong KONG Lounge Restaurant").
_DUPLICATE_NOISE = {"the", "restaurant", "inc", "llc", "ltd", "corp", "co", "company"}

_STATUS_IN_NAME = re.compile(r"\b(closed|temporarily|permanently)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Issue:
    code: str
    params: dict = field(default_factory=dict)

    @property
    def severity(self) -> str:
        return SEVERITY[self.code]


def website_domain(url: str | None) -> str | None:
    if not url or not url.strip():
        return None
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.") or None


def platform_for(domain: str | None) -> str | None:
    if not domain:
        return None
    for platform_domain, label in PLATFORM_DOMAINS.items():
        if domain == platform_domain or domain.endswith("." + platform_domain):
            return label
    return None


def duplicate_key(name: str | None, address: str | None) -> tuple[str, str] | None:
    """Key under which two records count as the same business, or None."""
    if not name or not address:
        return None
    name_part = " ".join(t for t in tokens(name) if t not in _DUPLICATE_NOISE)
    return (name_part, normalize(address)) if name_part else None


def check(place: dict, duplicate_count: int = 1) -> list[Issue]:
    """Run every rule on one place. `duplicate_count` is how many records share
    its duplicate_key (computed by the caller across the whole dataset)."""
    issues: list[Issue] = []
    status = place.get("operating_status")
    confidence = place.get("confidence")
    website = place.get("website")

    if status == "permanently_closed":
        issues.append(Issue("closed"))
    elif status == "temporarily_closed":
        issues.append(Issue("temporarily_closed"))
    elif status is None:
        issues.append(Issue("no_status"))

    if not place.get("category"):
        issues.append(Issue("no_category"))
    if confidence is not None and confidence < LOW_CONFIDENCE:
        issues.append(Issue("low_confidence", {"confidence": round(confidence, 2)}))
    if _STATUS_IN_NAME.search(place.get("name") or ""):
        issues.append(Issue("name_has_status"))

    if not place.get("address"):
        issues.append(Issue("no_address"))

    domain = website_domain(website)
    if domain is None:
        issues.append(Issue("no_website"))
    elif platform := platform_for(domain):
        issues.append(Issue("platform_website", {"platform": platform, "domain": domain}))

    if duplicate_count > 1:
        issues.append(Issue("duplicate", {"count": duplicate_count}))
    if not place.get("phone"):
        issues.append(Issue("no_phone"))
    if not place.get("socials"):
        issues.append(Issue("no_socials"))

    issues.sort(key=lambda i: SEVERITY_ORDER.index(i.severity))
    return issues


def score(issues: list[Issue]) -> int:
    return max(0, 100 - sum(PENALTY[i.severity] for i in issues))
