"""Identify and backfill missing `region`, `event_date`, and `event_time` on `public.events`."""

from __future__ import annotations

import datetime as dt
import html
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit
from zoneinfo import ZoneInfo

from askpg_app.config import Settings
from askpg_app.db import readonly_cursor, write_cursor

# Curated major cities (US, India, Europe, global) merged with live DB regions.
_BUILTIN_CITIES: tuple[str, ...] = (
    # US & Canada
    "San Francisco", "New York", "Los Angeles", "Chicago", "Seattle", "Austin",
    "Boston", "Miami", "Denver", "Atlanta", "Dallas", "Houston", "San Jose",
    "San Diego", "Oakland", "Berkeley", "Palo Alto", "Mountain View", "Menlo Park",
    "Sunnyvale", "Stanford", "Santa Clara", "Brooklyn", "Jersey City", "Philadelphia",
    "Washington", "Nashville", "Las Vegas", "Phoenix", "Portland", "Minneapolis",
    "Detroit", "New Orleans", "Charlotte", "Raleigh", "Orlando", "Tampa",
    "Salt Lake City", "Sacramento", "Honolulu", "Toronto", "Vancouver", "Montreal",
    # India
    "Hyderabad", "Bengaluru", "Bangalore", "Mumbai", "New Delhi", "Delhi", "Pune",
    "Chennai", "Kolkata", "Ahmedabad", "Jaipur", "Kochi", "Goa", "Gurugram",
    "Gurgaon", "Noida", "Chandigarh", "Indore", "Lucknow", "Coimbatore",
    # Global
    "London", "Dublin", "Paris", "Berlin", "Amsterdam", "Barcelona", "Madrid",
    "Singapore", "Tokyo", "Sydney", "Melbourne", "Dubai", "Mexico City",
)

_CITY_ALIASES: dict[str, str] = {
    "sf": "San Francisco",
    "nyc": "New York",
    "new york city": "New York",
    "bengaluru": "Bengaluru",
    "bangalore": "Bangalore",
    "la": "Los Angeles",
    "dc": "Washington",
    "washington dc": "Washington",
    "washington d c": "Washington",
    "gurgaon": "Gurugram",
    "bombay": "Mumbai",
    "calcutta": "Kolkata",
    "madras": "Chennai",
    "virtual": "Online",
    "online": "Online",
}

_JUNK_LOCATIONS = {
    "",
    "followed",
    "tba",
    "tbd",
    "venue",
    "unknown",
    "none",
    "n/a",
}

_MONTHS: dict[str, int] = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_NEAR_YOU_RE = re.compile(r"^\d+\s+events?\s+near\s+you$", re.IGNORECASE)
_STUBHUB_EVENT_SLUG_RE = re.compile(
    r"^/([a-z0-9-]+?)-tickets(?:-\d{1,2}-\d{1,2}-\d{4})?/event/\d+",
    re.IGNORECASE,
)
_STUBHUB_DATE_RE = re.compile(r"-tickets-(\d{1,2})-(\d{1,2})-(20\d{2})(?:/|$)", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b")
_MONTH_DAY_YEAR_RE = re.compile(
    r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,\s*|\s+)(20\d{2})\b",
    re.IGNORECASE,
)
_DAY_MONTH_YEAR_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|"
    r"May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)\.?(?:,\s*|\s+)(20\d{2})\b",
    re.IGNORECASE,
)
_TIME_12H_RE = re.compile(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(a\.?m\.?|p\.?m\.?)\b", re.IGNORECASE)
_TIME_24H_LABELED_RE = re.compile(
    r"\b(?:time|starts?|doors?|at)\s*:?\s*([01]?\d|2[0-3]):([0-5]\d)\b",
    re.IGNORECASE,
)
_TIME_TAG_RE = re.compile(r'<time[^>]+datetime=["\']([^"\']+)["\']', re.IGNORECASE)
_EVENT_START_META_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\'](?:event:start_time|og:start_time|startDate)["\'][^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_EVENTBRITE_DIR_RE = re.compile(r"^/d/[a-z-]+--([a-z0-9-]+)/", re.IGNORECASE)
_JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_META_CONTENT_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\'](?:og:title|og:description|description)["\'][^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_CITY_STATE_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}),\s*([A-Z]{2})\b")

_MAX_FETCH_BYTES = 262_144  # 256 KB cap per page fetch
_FETCH_TIMEOUT_SEC = 5.0


@dataclass(frozen=True)
class RegionMatch:
    region: str
    source: str


@dataclass(frozen=True)
class FieldMatch:
    value: Any
    source: str


@dataclass
class RowEnrichment:
    region: FieldMatch | None = None
    event_date: FieldMatch | None = None
    event_time: FieldMatch | None = None

    @property
    def any_found(self) -> bool:
        return bool(self.region or self.event_date or self.event_time)


def _safe_date(year: int, month: int, day: int) -> dt.date | None:
    if not (2020 <= year <= 2035):
        return None
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def _parse_time_str(raw: str) -> dt.time | None:
    """Parse 12-hour ('8pm', '7:30 PM') or 24-hour ('19:30', '19:30:00') time strings."""
    cleaned = str(raw or "").strip()
    if not cleaned:
        return None
    m12 = _TIME_12H_RE.search(cleaned)
    if m12:
        hour = int(m12.group(1))
        minute = int(m12.group(2) or 0)
        meridiem = m12.group(3).replace(".", "").lower()
        if meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        try:
            return dt.time(hour, minute)
        except ValueError:
            return None
    m24 = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?", cleaned)
    if m24:
        try:
            return dt.time(int(m24.group(1)), int(m24.group(2)), int(m24.group(3) or 0))
        except ValueError:
            return None
    return None


def parse_iso_datetime(raw: str) -> tuple[dt.date | None, dt.time | None]:
    """Extract local (date, time) from an ISO-8601 date or datetime string."""
    cleaned = str(raw or "").strip()
    if not cleaned:
        return None, None
    date_only = re.fullmatch(r"(20\d{2})-(\d{2})-(\d{2})", cleaned)
    if date_only:
        return _safe_date(int(date_only.group(1)), int(date_only.group(2)), int(date_only.group(3))), None

    iso_dt = re.match(
        r"^(20\d{2})-(\d{2})-(\d{2})[T\s](\d{2}):(\d{2})(?::(\d{2}))?",
        cleaned,
    )
    if iso_dt:
        parsed_date = _safe_date(int(iso_dt.group(1)), int(iso_dt.group(2)), int(iso_dt.group(3)))
        try:
            parsed_time = dt.time(int(iso_dt.group(4)), int(iso_dt.group(5)), int(iso_dt.group(6) or 0))
        except ValueError:
            parsed_time = None
        return parsed_date, parsed_time
    return None, None


def extract_date_from_url(url: str) -> dt.date | None:
    """Extract an explicit event date from a source/registration URL."""
    if not url or not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None

    # 1. Explicit date query parameters
    qs = parse_qs(parsed.query)
    for param in ("date", "event_date", "start_date", "startDate"):
        for val in qs.get(param, []):
            d, _ = parse_iso_datetime(unquote(val))
            if d:
                return d

    path = unquote(parsed.path or "")
    # 2. StubHub slug date: -tickets-M-D-YYYY/event/...
    sh_date = _STUBHUB_DATE_RE.search(path)
    if sh_date:
        d = _safe_date(int(sh_date.group(3)), int(sh_date.group(1)), int(sh_date.group(2)))
        if d:
            return d

    # 3. ISO YYYY-MM-DD or YYYY/MM/DD in URL path
    iso_match = _ISO_DATE_RE.search(path)
    if iso_match:
        d = _safe_date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        if d:
            return d

    return None


def extract_time_from_url(url: str) -> dt.time | None:
    """Extract an explicit event time from URL query parameters."""
    if not url or not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    qs = parse_qs(parsed.query)
    for param in ("time", "event_time", "start_time", "startTime"):
        for val in qs.get(param, []):
            decoded = unquote(val)
            _, iso_t = parse_iso_datetime(decoded)
            if iso_t:
                return iso_t
            t = _parse_time_str(decoded)
            if t:
                return t
    return None


def extract_date_from_text(text: str) -> dt.date | None:
    """Extract an explicit calendar date (with year) from event description or title text."""
    if not text:
        return None
    clean = html.unescape(text)
    iso = _ISO_DATE_RE.search(clean)
    if iso:
        d = _safe_date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        if d:
            return d
    mdy = _MONTH_DAY_YEAR_RE.search(clean)
    if mdy:
        month = _MONTHS.get(mdy.group(1).lower())
        if month:
            d = _safe_date(int(mdy.group(3)), month, int(mdy.group(2)))
            if d:
                return d
    dmy = _DAY_MONTH_YEAR_RE.search(clean)
    if dmy:
        month = _MONTHS.get(dmy.group(2).lower())
        if month:
            d = _safe_date(int(dmy.group(3)), month, int(dmy.group(1)))
            if d:
                return d
    return None


def extract_time_from_text(text: str) -> dt.time | None:
    """Extract an explicit start time ('8pm', '7:30 PM', 'Starts: 19:00') from text."""
    if not text:
        return None
    clean = html.unescape(text)
    m12 = _TIME_12H_RE.search(clean)
    if m12:
        return _parse_time_str(m12.group(0))
    m24 = _TIME_24H_LABELED_RE.search(clean)
    if m24:
        try:
            return dt.time(int(m24.group(1)), int(m24.group(2)))
        except ValueError:
            return None
    return None


def _normalize_city_lookup(known_regions: list[str] | set[str]) -> tuple[dict[str, str], list[str]]:
    """Build case-folded lookup map and longest-first city list."""
    canonical: dict[str, str] = {}
    for city in _BUILTIN_CITIES:
        canonical[city.casefold()] = city
    for region in known_regions:
        cleaned = " ".join(str(region).split()).strip()
        if cleaned:
            canonical[cleaned.casefold()] = cleaned
    for alias, target in _CITY_ALIASES.items():
        canonical.setdefault(alias, canonical.get(target.casefold(), target))

    ordered = sorted(
        (key for key in canonical if len(key) >= 4 or key in {"goa"}),
        key=len,
        reverse=True,
    )
    return canonical, ordered


def _match_city_in_text(
    text: str,
    canonical: dict[str, str],
    ordered_keys: list[str],
) -> str | None:
    """Find the strongest known city name inside free text or a tokenized URL path."""
    if not text:
        return None
    normalized = " ".join(re.findall(r"[a-z]+", text.casefold()))
    if not normalized:
        return None
    padded = f" {normalized} "
    for key in ordered_keys:
        if f" {key} " in padded:
            return canonical[key]
    return None


def _clean_candidate_region(raw: str, canonical: dict[str, str]) -> str | None:
    """Validate and normalize a region string extracted from JSON-LD or query params."""
    cleaned = " ".join(html.unescape(str(raw or "")).split()).strip(" ,.-|")
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 60:
        return None
    low = cleaned.casefold()
    if low in _JUNK_LOCATIONS or _NEAR_YOU_RE.match(cleaned):
        return None
    if low in canonical:
        return canonical[low]
    if low in _CITY_ALIASES:
        return _CITY_ALIASES[low]
    if "http" in low or re.fullmatch(r"[\d\W]+", cleaned):
        return None
    return cleaned


def extract_region_from_url(
    url: str,
    canonical: dict[str, str],
    ordered_keys: list[str],
) -> str | None:
    """Infer region from a source/registration URL path or query parameters."""
    if not url or not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None

    qs = parse_qs(parsed.query)
    for param in ("city", "region", "location", "locality"):
        for val in qs.get(param, []):
            decoded = unquote(val).replace("-", " ").replace("_", " ")
            matched = _match_city_in_text(decoded, canonical, ordered_keys)
            if matched:
                return matched
            cleaned = _clean_candidate_region(decoded, canonical)
            if cleaned and len(cleaned.split()) <= 3:
                return cleaned

    path = unquote(parsed.path or "")
    if not path or path == "/":
        return None

    eb_match = _EVENTBRITE_DIR_RE.match(path)
    if eb_match:
        slug_city = eb_match.group(1).replace("-", " ")
        matched = _match_city_in_text(slug_city, canonical, ordered_keys)
        if matched:
            return matched

    sh_match = _STUBHUB_EVENT_SLUG_RE.match(path)
    if sh_match:
        slug_words = sh_match.group(1).replace("-", " ")
        tokens = slug_words.split()
        for tail_len in (3, 2, 1):
            if len(tokens) >= tail_len:
                tail = " ".join(tokens[-tail_len:])
                matched = _match_city_in_text(tail, canonical, ordered_keys)
                if matched:
                    return matched

    path_text = path.replace("-", " ").replace("_", " ").replace("/", " ")
    matched = _match_city_in_text(path_text, canonical, ordered_keys)
    if matched:
        return matched

    if re.search(r"\b(online|virtual)\b", path_text, re.IGNORECASE):
        return "Online"

    return None


def _is_safe_public_url(url: str) -> bool:
    """Ensure URL is public http/https and does not resolve to private/loopback networks."""
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
        return False
    if not parsed.path or parsed.path.strip("/") == "":
        return False
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        return False
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except OSError:
        return False
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def _extract_locality_from_jsonld(obj: Any, canonical: dict[str, str]) -> str | None:
    """Recursively look for schema.org Event/Place addressLocality in JSON-LD."""
    if isinstance(obj, list):
        for item in obj:
            found = _extract_locality_from_jsonld(item, canonical)
            if found:
                return found
        return None
    if not isinstance(obj, dict):
        return None

    loc = obj.get("location")
    if isinstance(loc, dict):
        loc_type = str(loc.get("@type") or "").casefold()
        if "virtuallocation" in loc_type:
            return "Online"
        addr = loc.get("address")
        if isinstance(addr, dict):
            locality = addr.get("addressLocality")
            if locality:
                cleaned = _clean_candidate_region(str(locality), canonical)
                if cleaned:
                    return cleaned
        elif isinstance(addr, str):
            m = _CITY_STATE_RE.search(addr)
            if m:
                cleaned = _clean_candidate_region(m.group(1), canonical)
                if cleaned:
                    return cleaned

    if "addressLocality" in obj and obj["addressLocality"]:
        cleaned = _clean_candidate_region(str(obj["addressLocality"]), canonical)
        if cleaned:
            return cleaned

    if "@graph" in obj:
        return _extract_locality_from_jsonld(obj["@graph"], canonical)

    return None


def _collect_jsonld_start_dates(obj: Any, results: list[tuple[dt.date, dt.time | None]]) -> None:
    """Collect (date, time) pairs from schema.org Event / subEvent `startDate` fields."""
    if isinstance(obj, list):
        for item in obj:
            _collect_jsonld_start_dates(item, results)
        return
    if not isinstance(obj, dict):
        return

    raw_start = obj.get("startDate")
    if isinstance(raw_start, str):
        d, t = parse_iso_datetime(raw_start)
        if d:
            results.append((d, t))

    if "subEvent" in obj:
        _collect_jsonld_start_dates(obj["subEvent"], results)
    if "@graph" in obj:
        _collect_jsonld_start_dates(obj["@graph"], results)


def extract_fields_from_html(
    page_html: str,
    canonical: dict[str, str],
    ordered_keys: list[str],
    today: dt.date | None = None,
) -> RowEnrichment:
    """Extract region, event_date, and event_time from HTML JSON-LD, <time>, and meta tags."""
    out = RowEnrichment()
    if not page_html:
        return out

    jsonld_starts: list[tuple[dt.date, dt.time | None]] = []
    for block in _JSONLD_RE.findall(page_html):
        try:
            parsed = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        if out.region is None:
            locality = _extract_locality_from_jsonld(parsed, canonical)
            if locality:
                out.region = FieldMatch(value=locality, source="page_jsonld")
        _collect_jsonld_start_dates(parsed, jsonld_starts)

    if jsonld_starts:
        # Prefer the earliest upcoming occurrence if available; otherwise the earliest date listed.
        ref = today or dt.date.today()
        upcoming = sorted((pair for pair in jsonld_starts if pair[0] >= ref), key=lambda p: (p[0], p[1] or dt.time.max))
        chosen = upcoming[0] if upcoming else sorted(jsonld_starts, key=lambda p: (p[0], p[1] or dt.time.max))[0]
        out.event_date = FieldMatch(value=chosen[0], source="page_jsonld")
        if chosen[1] is not None:
            out.event_time = FieldMatch(value=chosen[1], source="page_jsonld")

    # <meta property="event:start_time"> and <time datetime="...">
    if out.event_date is None or out.event_time is None:
        for raw_dt in _EVENT_START_META_RE.findall(page_html) + _TIME_TAG_RE.findall(page_html):
            d, t = parse_iso_datetime(raw_dt)
            if d and out.event_date is None:
                out.event_date = FieldMatch(value=d, source="page_time_tag")
            if t and out.event_time is None:
                out.event_time = FieldMatch(value=t, source="page_time_tag")
            if out.event_date and out.event_time:
                break

    snippets: list[str] = []
    title_match = _TITLE_RE.search(page_html)
    if title_match:
        snippets.append(html.unescape(title_match.group(1)))
    for meta_val in _META_CONTENT_RE.findall(page_html):
        snippets.append(html.unescape(meta_val))

    combined = " | ".join(snippets)
    if combined:
        if out.region is None:
            matched = _match_city_in_text(combined, canonical, ordered_keys)
            if matched:
                out.region = FieldMatch(value=matched, source="page_meta")
            else:
                cs = _CITY_STATE_RE.search(combined)
                if cs:
                    cleaned = _clean_candidate_region(cs.group(1), canonical)
                    if cleaned:
                        out.region = FieldMatch(value=cleaned, source="page_meta")
        if out.event_date is None:
            d = extract_date_from_text(combined)
            if d:
                out.event_date = FieldMatch(value=d, source="page_meta")
        if out.event_time is None:
            t = extract_time_from_text(combined)
            if t:
                out.event_time = FieldMatch(value=t, source="page_meta")

    return out


def extract_region_from_html(
    page_html: str,
    canonical: dict[str, str],
    ordered_keys: list[str],
) -> RegionMatch | None:
    """Backward-compatible wrapper returning only the region match from HTML."""
    fields = extract_fields_from_html(page_html, canonical, ordered_keys)
    if fields.region:
        return RegionMatch(region=str(fields.region.value), source=fields.region.source)
    return None


def _fetch_html(url: str) -> str | None:
    """Safely fetch public HTML up to _MAX_FETCH_BYTES with short timeout."""
    if not _is_safe_public_url(url):
        return None
    req = urllib.request.Request(
        url.strip(),
        headers={
            "User-Agent": "AskPG-EventEnricher/1.0 (+local)",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=_FETCH_TIMEOUT_SEC) as resp:
            content_type = str(resp.headers.get("Content-Type") or "").lower()
            if "html" not in content_type and "json" not in content_type and content_type:
                return None
            raw = resp.read(_MAX_FETCH_BYTES)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return raw.decode("utf-8", errors="ignore")


def _candidate_urls(row: dict[str, Any]) -> list[str]:
    seen: set[str] = set()
    urls: list[str] = []
    for key in ("registration_link", "host_link", "source_website"):
        u = str(row.get(key) or "").strip()
        if u and u not in seen:
            seen.add(u)
            urls.append(u)
    return urls


def infer_missing_fields_from_row(
    row: dict[str, Any],
    canonical: dict[str, str],
    ordered_keys: list[str],
    *,
    fetch_remote: bool = True,
    today: dt.date | None = None,
    peer_regions_by_name: dict[str, set[str]] | None = None,
    peer_dates_by_name: dict[str, set[dt.date]] | None = None,
    peer_times_by_name: dict[str, set[dt.time]] | None = None,
    html_cache: dict[str, str | None] | None = None,
) -> RowEnrichment:
    """Infer any missing `region`, `event_date`, and `event_time` for a single event row."""
    need_region = not str(row.get("region") or "").strip()
    need_date = row.get("event_date") is None
    need_time = row.get("event_time") is None

    out = RowEnrichment()
    if not (need_region or need_date or need_time):
        return out

    urls = _candidate_urls(row)

    # Stage 1: URL slug & query params
    for url in urls:
        if need_region and out.region is None:
            reg = extract_region_from_url(url, canonical, ordered_keys)
            if reg:
                out.region = FieldMatch(value=reg, source="url_slug")
        if need_date and out.event_date is None:
            d = extract_date_from_url(url)
            if d:
                out.event_date = FieldMatch(value=d, source="url_slug")
        if need_time and out.event_time is None:
            t = extract_time_from_url(url)
            if t:
                out.event_time = FieldMatch(value=t, source="url_slug")

    # Stage 2: Row `location` & `event_information` text
    if need_region and out.region is None:
        loc_text = str(row.get("location") or "").strip()
        if loc_text and loc_text.casefold() not in _JUNK_LOCATIONS and not _NEAR_YOU_RE.match(loc_text):
            matched = _match_city_in_text(loc_text, canonical, ordered_keys)
            if matched:
                out.region = FieldMatch(value=matched, source="location_text")
            else:
                cs = _CITY_STATE_RE.search(loc_text)
                if cs:
                    cleaned = _clean_candidate_region(cs.group(1), canonical)
                    if cleaned:
                        out.region = FieldMatch(value=cleaned, source="location_text")

    info_text = str(row.get("event_information") or "")[:4000]
    if info_text:
        if need_date and out.event_date is None:
            d = extract_date_from_text(info_text)
            if d:
                out.event_date = FieldMatch(value=d, source="event_info_text")
        if need_time and out.event_time is None:
            t = extract_time_from_text(info_text)
            if t:
                out.event_time = FieldMatch(value=t, source="event_info_text")

    # Stage 3: Live source-link HTML fetch (JSON-LD, <time>, meta/title)
    still_missing = (
        (need_region and out.region is None)
        or (need_date and out.event_date is None)
        or (need_time and out.event_time is None)
    )
    if fetch_remote and still_missing:
        cache = html_cache if html_cache is not None else {}
        for url in urls:
            if url not in cache:
                cache[url] = _fetch_html(url)
            page_html = cache[url]
            if not page_html:
                continue
            parsed = extract_fields_from_html(page_html, canonical, ordered_keys, today=today)
            if need_region and out.region is None and parsed.region:
                out.region = parsed.region
            if need_date and out.event_date is None and parsed.event_date:
                out.event_date = parsed.event_date
            if need_time and out.event_time is None and parsed.event_time:
                out.event_time = parsed.event_time
            if not (
                (need_region and out.region is None)
                or (need_date and out.event_date is None)
                or (need_time and out.event_time is None)
            ):
                break

    # Stage 4: Unambiguous peer-event matching in public.events
    norm_name = " ".join(re.findall(r"\w+", str(row.get("event_name") or "").casefold()))
    if norm_name:
        if need_region and out.region is None and peer_regions_by_name:
            peers = peer_regions_by_name.get(norm_name)
            if peers and len(peers) == 1:
                out.region = FieldMatch(value=next(iter(peers)), source="peer_event")
        if need_date and out.event_date is None and peer_dates_by_name:
            peers = peer_dates_by_name.get(norm_name)
            if peers and len(peers) == 1:
                out.event_date = FieldMatch(value=next(iter(peers)), source="peer_event")
        if need_time and out.event_time is None and peer_times_by_name:
            peers = peer_times_by_name.get(norm_name)
            if peers and len(peers) == 1:
                out.event_time = FieldMatch(value=next(iter(peers)), source="peer_event")

    return out


def infer_region_from_row(
    row: dict[str, Any],
    canonical: dict[str, str],
    ordered_keys: list[str],
    *,
    fetch_remote: bool = True,
    peer_regions_by_name: dict[str, set[str]] | None = None,
) -> RegionMatch | None:
    """Backward-compatible helper that returns only the inferred region for a row."""
    res = infer_missing_fields_from_row(
        {**row, "event_date": row.get("event_date") or dt.date(2026, 1, 1), "event_time": row.get("event_time") or dt.time(0, 0)},
        canonical,
        ordered_keys,
        fetch_remote=fetch_remote,
        peer_regions_by_name=peer_regions_by_name,
    )
    if res.region:
        return RegionMatch(region=str(res.region.value), source=res.region.source)
    return None


def backfill_missing_event_fields(
    settings: Settings,
    *,
    fetch_remote: bool = True,
    limit: int = 200,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Identify and update missing `region`, `event_date`, and `event_time` from source links."""
    today = dt.datetime.now(ZoneInfo(settings.event_timezone)).date()

    with readonly_cursor(settings) as cursor:
        cursor.execute("SELECT to_regclass('public.events')")
        if cursor.fetchone()[0] is None:
            return {
                "checked": 0,
                "updated": 0,
                "region_updated": 0,
                "date_updated": 0,
                "time_updated": 0,
                "unresolved": 0,
                "updates": [],
                "skipped": "no_events_table",
            }

        cursor.execute("SELECT has_table_privilege(to_regclass('public.events'), 'UPDATE')")
        can_update = bool(cursor.fetchone()[0])

        cursor.execute(
            """
            SELECT DISTINCT btrim(region)
            FROM public.events
            WHERE region IS NOT NULL AND btrim(region) <> ''
            """
        )
        known_regions = [str(r[0]) for r in cursor.fetchall()]

        cursor.execute(
            """
            SELECT event_name, btrim(region), event_date, event_time
            FROM public.events
            WHERE event_name IS NOT NULL AND btrim(event_name) <> ''
            """
        )
        peer_regions: dict[str, set[str]] = defaultdict(set)
        peer_dates: dict[str, set[dt.date]] = defaultdict(set)
        peer_times: dict[str, set[dt.time]] = defaultdict(set)
        for ev_name, reg, ev_date, ev_time in cursor.fetchall():
            norm = " ".join(re.findall(r"\w+", str(ev_name).casefold()))
            if not norm:
                continue
            if reg:
                peer_regions[norm].add(str(reg))
            if ev_date is not None:
                peer_dates[norm].add(ev_date)
            if ev_time is not None:
                peer_times[norm].add(ev_time)

        cursor.execute(
            """
            SELECT id, event_name, location, region, event_date, event_time,
                   registration_link, host_link, source_website,
                   left(coalesce(event_information, ''), 4000) AS event_information
            FROM public.events
            WHERE region IS NULL OR btrim(region) = ''
               OR event_date IS NULL
               OR event_time IS NULL
            ORDER BY event_date DESC NULLS LAST, id DESC
            LIMIT %s
            """,
            (max(1, min(int(limit), 1000)),),
        )
        cols = [desc[0] for desc in cursor.description]
        missing_rows = [dict(zip(cols, vals)) for vals in cursor.fetchall()]

    if not missing_rows:
        return {
            "checked": 0,
            "updated": 0,
            "region_updated": 0,
            "date_updated": 0,
            "time_updated": 0,
            "unresolved": 0,
            "updates": [],
            "can_update": can_update,
        }

    canonical, ordered_keys = _normalize_city_lookup(known_regions)
    html_cache: dict[str, str | None] = {}

    # Pass 1: Direct URL / text / remote page enrichment so newly discovered fields enrich peer maps.
    enrichments: dict[int, tuple[dict[str, Any], RowEnrichment]] = {}
    for row in missing_rows:
        res = infer_missing_fields_from_row(
            row,
            canonical,
            ordered_keys,
            fetch_remote=fetch_remote,
            today=today,
            html_cache=html_cache,
        )
        enrichments[row["id"]] = (row, res)
        norm = " ".join(re.findall(r"\w+", str(row.get("event_name") or "").casefold()))
        if norm:
            if res.region:
                peer_regions[norm].add(str(res.region.value))
            if res.event_date:
                peer_dates[norm].add(res.event_date.value)
            if res.event_time:
                peer_times[norm].add(res.event_time.value)

    # Pass 2: Fill any remaining NULL fields using unambiguous peer events.
    for row_id, (row, res) in enrichments.items():
        still_need_region = not str(row.get("region") or "").strip() and res.region is None
        still_need_date = row.get("event_date") is None and res.event_date is None
        still_need_time = row.get("event_time") is None and res.event_time is None
        if not (still_need_region or still_need_date or still_need_time):
            continue
        norm = " ".join(re.findall(r"\w+", str(row.get("event_name") or "").casefold()))
        if not norm:
            continue
        if still_need_region and len(peer_regions.get(norm, ())) == 1:
            res.region = FieldMatch(value=next(iter(peer_regions[norm])), source="peer_event")
        if still_need_date and len(peer_dates.get(norm, ())) == 1:
            res.event_date = FieldMatch(value=next(iter(peer_dates[norm])), source="peer_event")
        if still_need_time and len(peer_times.get(norm, ())) == 1:
            res.event_time = FieldMatch(value=next(iter(peer_times[norm])), source="peer_event")

    updates_summary: list[dict[str, Any]] = []
    region_count = 0
    date_count = 0
    time_count = 0

    for row, res in enrichments.values():
        if not res.any_found:
            continue
        entry: dict[str, Any] = {
            "id": row["id"],
            "event_name": row.get("event_name") or "",
            "link": row.get("registration_link") or row.get("source_website") or "",
            "fields": {},
        }
        if res.region:
            entry["fields"]["region"] = {"value": str(res.region.value), "source": res.region.source}
            region_count += 1
        if res.event_date:
            entry["fields"]["event_date"] = {
                "value": res.event_date.value.isoformat(),
                "source": res.event_date.source,
            }
            date_count += 1
        if res.event_time:
            entry["fields"]["event_time"] = {
                "value": res.event_time.value.isoformat(timespec="minutes"),
                "source": res.event_time.source,
            }
            time_count += 1
        updates_summary.append(entry)

    updated_rows = 0
    if updates_summary and not dry_run and can_update:
        with write_cursor(settings) as cursor:
            for row, res in enrichments.values():
                if not res.any_found:
                    continue
                set_clauses: list[str] = []
                where_guards: list[str] = []
                params: list[Any] = []
                if res.region:
                    set_clauses.append(
                        "region = CASE WHEN region IS NULL OR btrim(region) = '' THEN %s ELSE region END"
                    )
                    where_guards.append("(region IS NULL OR btrim(region) = '')")
                    params.append(str(res.region.value))
                if res.event_date:
                    set_clauses.append("event_date = COALESCE(event_date, %s)")
                    where_guards.append("event_date IS NULL")
                    params.append(res.event_date.value)
                if res.event_time:
                    set_clauses.append("event_time = COALESCE(event_time, %s)")
                    where_guards.append("event_time IS NULL")
                    params.append(res.event_time.value)
                if not set_clauses:
                    continue
                params.append(row["id"])
                cursor.execute(
                    f"UPDATE public.events SET {', '.join(set_clauses)} "
                    f"WHERE id = %s AND ({' OR '.join(where_guards)})",
                    tuple(params),
                )
                updated_rows += max(cursor.rowcount, 0)

    return {
        "checked": len(missing_rows),
        "updated": updated_rows if not dry_run else len(updates_summary),
        "region_updated": region_count,
        "date_updated": date_count,
        "time_updated": time_count,
        "unresolved": len(missing_rows) - len(updates_summary),
        "updates": updates_summary,
        "can_update": can_update,
    }


def backfill_missing_regions(
    settings: Settings,
    *,
    fetch_remote: bool = True,
    limit: int = 200,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Alias for unified enrichment of missing region, event_date, and event_time."""
    return backfill_missing_event_fields(
        settings,
        fetch_remote=fetch_remote,
        limit=limit,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    from askpg_app.config import load_settings

    result = backfill_missing_event_fields(load_settings(), fetch_remote=True)
    print(json.dumps(result, indent=2))
