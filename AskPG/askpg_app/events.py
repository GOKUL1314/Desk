"""Search the local event calendar and compare offers for each occurrence."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, model_validator

from askpg_app.categories import (
    CATEGORIES,
    CATEGORY_BY_SLUG,
    CONTINENT_ORDER,
    classify_event_categories,
    classify_primary_category,
    resolve_continent,
)
from askpg_app.config import Settings
from askpg_app.db import readonly_cursor
from askpg_app.locations import PICKER_LOCATIONS, location_key
from askpg_app.pricing import Comparison, Offer, compare_offers, listing_offer, seller, ticket_type
from askpg_app.timezones import INDIAN_REGIONS, check_event_active, format_region_clock, resolve_region_timezone


class EventSearch(BaseModel):
    interests: str = Field(default="", max_length=250)
    location: str = Field(default="", max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    earliest: time | None = None
    latest: time | None = None
    price: str = Field(default="any", pattern="^(any|free|under40)$")
    limit: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def check_window(self) -> EventSearch:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("The end date must be on or after the start date.")
        if any(value and value.tzinfo for value in (self.earliest, self.latest)):
            raise ValueError("Use local times without a time zone.")
        if self.earliest and self.latest and self.earliest > self.latest:
            raise ValueError("Choose a later end time for the daily window.")
        return self


class Event(BaseModel):
    id: int
    name: str
    date: date
    time: time | None
    location: str
    comparisons: list[Comparison]
    timezone: str | None = None
    timezone_abbr: str | None = None
    status_label: str | None = None
    registration_status: str | None = None


# Only the fixed location patterns below use PostgreSQL regular expressions.
# Custom city and neighbourhood searches remain literal substring matches.
_LOCATION_MATCH = """
    CASE WHEN %s = '' THEN true
         WHEN %s::boolean THEN lower(concat_ws(' ', region, location)) ~ %s
         ELSE strpos(lower(concat_ws(' ', region, location)), %s) > 0
    END
"""

# Rank title matches above description matches. Include other listings in the
# same time slot even if their descriptions do not mention the search terms.
_SEARCH = f"""
    WITH topics AS (
        SELECT plainto_tsquery('english', topic) AS query
        FROM unnest(%s::text[]) AS topic
    ), candidates AS MATERIALIZED (
        SELECT id, event_name, event_date, event_time, region, location, host_name,
               registration_link, registration_status, created_at,
               left(event_information, 16000) AS event_information,
               CASE WHEN %s::boolean THEN 1 ELSE (
                   SELECT max(CASE
                       WHEN to_tsvector('english', event_name) @@ query THEN 3
                       WHEN to_tsvector('english', left(event_information, 1500)) @@ query THEN 1
                       ELSE 0 END)
                   FROM topics
               ) END AS relevance,
               ({_LOCATION_MATCH}) AS nearby
        FROM public.events
        WHERE event_name IS NOT NULL AND btrim(event_name) <> ''
          AND event_date >= %s AND event_date <= %s
          AND (%s::time IS NULL OR event_time >= %s::time)
          AND (%s::time IS NULL OR event_time <= %s::time)
    ), slots AS (
        SELECT event_date, event_time, max(relevance) AS score
        FROM candidates WHERE relevance > 0 AND nearby
        GROUP BY event_date, event_time
        ORDER BY score DESC, event_date, event_time
        LIMIT 80
    )
    SELECT c.* FROM candidates c JOIN slots s
        ON c.event_date = s.event_date AND c.event_time IS NOT DISTINCT FROM s.event_time
    ORDER BY s.score DESC, c.event_date, c.event_time, c.relevance DESC, c.id
    LIMIT 500
"""


def _normalize(value: str | None) -> str:
    return " ".join(re.findall(r"\w+", (value or "").casefold().replace("&", " and ")))


def _venue(row: dict) -> str:
    value = _normalize(row["location"])
    city = _normalize(row["region"])
    if value in {"venue", "tba", city, f"{city} united states", f"{city} california united states"}:
        return ""
    if value.startswith("with ") or (row["location"] or "").startswith("("):
        return ""
    return value


def _same_occurrence(a: dict, b: dict) -> bool:
    """A shared title alone can describe a series, or concurrent events in different cities."""
    if a["event_date"] != b["event_date"] or a["event_time"] != b["event_time"]:
        return False
    region_a, region_b = _normalize(a["region"]), _normalize(b["region"])
    if region_a and region_b and region_a != region_b:
        return False
    year = f" {a['event_date'].year}"
    name_a = _normalize(a["event_name"]).removesuffix(year)
    name_b = _normalize(b["event_name"]).removesuffix(year)
    if not name_a or not name_b:
        return False
    if name_a == name_b and a["registration_link"] and a["registration_link"] == b["registration_link"]:
        return True
    if a["event_time"] is None:
        return False
    venue_a, venue_b = _venue(a), _venue(b)
    if venue_a and venue_a == venue_b and venue_a != "online":
        return sorted(name_a.split()) == sorted(name_b.split())
    if not region_a or region_a != region_b:
        return False
    if "online" in {venue_a, venue_b} and venue_a != venue_b:
        return False
    if not venue_a or not venue_b:
        # Calendars sometimes omit a venue suffix that the organizer includes.
        short_a = _normalize(a["event_name"].partition(" @ ")[0])
        short_b = _normalize(b["event_name"].partition(" @ ")[0])
        return name_a == name_b or (
            short_a == short_b and len(short_a.split()) >= 3 and short_a in {name_a, name_b}
        )
    return name_a == name_b and (
        venue_a.startswith(venue_b + " ") or venue_b.startswith(venue_a + " ")
        or bool(a["host_name"] and _normalize(a["host_name"]) == _normalize(b["host_name"]))
    )


def _seller_quotes(cursor, ids: list[int]) -> dict[int, list[dict]]:
    """Seller feeds are optional. Existing calendars work without the extra table."""
    quotes = defaultdict(list)
    cursor.execute("SELECT has_table_privilege(to_regclass('public.event_offers'), 'SELECT')")
    if cursor.fetchone()[0]:
        cursor.execute(
            """
            SELECT event_id, booking_url, ticket_type, currency, price, fees, checked_at,
                   available AND (valid_until IS NULL OR valid_until > CURRENT_TIMESTAMP) AS active
            FROM public.event_offers
            WHERE event_id = ANY(%s::integer[]) AND checked_at <= CURRENT_TIMESTAMP
            ORDER BY checked_at DESC, booking_url
            """,
            (ids,),
        )
        for values in cursor.fetchall():
            row = dict(zip((desc[0] for desc in cursor.description), values))
            quotes[row["event_id"]].append(row)
    return quotes


def _offers(rows: list[dict], quotes: dict[int, list[dict]]) -> list[Offer]:
    # An expired or unavailable explicit quote also supersedes the site's old listing.
    result = []
    quoted_tickets = set()
    for row in rows:
        for quote in quotes.get(row["id"], []):
            site = seller(quote["booking_url"])
            if not site:
                continue
            category = ticket_type(quote["ticket_type"])
            quoted_tickets.add((site, category))
            if quote["active"]:
                result.append(Offer(
                    site=site, url=quote["booking_url"], ticket_type=category,
                    currency=quote["currency"], price=quote["price"], fees=quote["fees"],
                    recorded=quote["checked_at"].date(),
                ))
    for row in sorted(rows, key=lambda item: str(item["created_at"] or ""), reverse=True):
        site = seller((row["registration_link"] or "").strip())
        if not site or (site, "Standard") in quoted_tickets:
            continue
        quoted_tickets.add((site, "Standard"))
        offer = listing_offer(row)
        if offer:
            result.append(offer)
    return result


_LOCATION_ALIASES: dict[str, str] = {
    "all cities": "",
    "sf": "san francisco",
    "san francisco, ca": "san francisco",
    "nyc": "new york",
    "new york city": "new york",
    "blr": "bangalore",
    "bengaluru": "bangalore",
    "online / virtual": "online",
    "virtual": "online",
    "remote": "online",
}

_LOCATION_PATTERNS = {
    "online": r"(online|virtual|remote|zoom)",
    "bangalore": r"\m(bangalore|bengaluru)\M",
    "montreal": r"\mmontr[eé]al\M",
    "krakow": r"\mkrak[oó]w\M",
    "zurich": r"\mz[uü]rich\M",
    "san jose": r"\msan jos[eé]\M",
    "york": r"(?<!new )\myork\M",
    "brooklyn": r"\m(brooklyn|kings county)\M",
    "kings county": r"\m(brooklyn|kings county)\M",
    "india": r"\m(" + "|".join(INDIAN_REGIONS) + r")\M",
}

_USD_RATES: dict[str, float] = {
    "USD": 1.0,
    "$": 1.0,
    "INR": 0.012,
    "₹": 0.012,
    "EUR": 1.08,
    "€": 1.08,
    "GBP": 1.27,
    "£": 1.27,
    "CAD": 0.72,
    "AUD": 0.65,
    "MXN": 0.055,
    "SGD": 0.74,
    "AED": 0.27,
    "JPY": 0.0065,
}

_INTEREST_STOPWORDS = {
    "and", "or", "the", "in", "for", "of", "to", "a", "an", "with", "near",
    "me", "events", "event", "live", "free", "best", "new", "local", "upcoming",
    "show", "shows", "this", "weekend", "today", "tonight",
}


def _normalize_location(raw: str | None) -> str:
    cleaned = (raw or "").strip().lower()
    key = location_key(cleaned)
    return _LOCATION_ALIASES.get(key, key if key in _LOCATION_PATTERNS else cleaned)


def _location_params(raw: str) -> tuple[str, bool, str, str]:
    name = _normalize_location(raw)
    pattern = _LOCATION_PATTERNS.get(name, "")
    return name, bool(pattern), pattern, name


def _price_to_usd(amount: float, currency: str | None) -> float:
    code = (currency or "USD").strip().upper()
    rate = _USD_RATES.get(code, 1.0)
    return amount * rate


def _best_offer_price_usd(comparisons: list[Comparison], peers: list[dict]) -> float | None:
    """Return lowest ticket price converted to USD (0.0 for free events)."""
    prices_usd: list[float] = []
    for comp in comparisons:
        for offer in comp.offers:
            total = offer.total if offer.total is not None else offer.price
            if total is not None:
                prices_usd.append(_price_to_usd(float(total), offer.currency))
    if prices_usd:
        return min(prices_usd)

    # Fallback: recognize Free or explicit USD/INR prices stored directly in registration_status.
    for peer in peers:
        reg = str(peer.get("registration_status") or "").strip()
        if not reg:
            continue
        low = reg.lower()
        if low in {"free", "$0", "usd 0", "0"}:
            return 0.0
        m = re.match(r"^(USD|INR|EUR|GBP|CAD|AUD|\$|₹|€|£)\s*(\d+(?:\.\d+)?)$", reg, re.IGNORECASE)
        if m:
            return _price_to_usd(float(m.group(2)), m.group(1))
    return None


def _matches_price_filter(price_filter: str, comparisons: list[Comparison], peers: list[dict]) -> bool:
    if price_filter == "any":
        return True
    best_usd = _best_offer_price_usd(comparisons, peers)
    if price_filter == "free":
        return best_usd == 0.0
    if price_filter == "under40":
        return best_usd is not None and best_usd <= 40.0
    return True


def _matches_interest_query(raw_interests: str, haystack: str) -> bool:
    """Flexible keyword matching supporting both comma-separated and space-separated terms."""
    clauses = [c.strip().lower() for c in re.split(r"[,;]+", raw_interests) if c.strip()]
    if not clauses:
        return True
    low_haystack = haystack.lower()
    for clause in clauses:
        if clause in low_haystack:
            return True
        tokens = [
            tok for tok in re.findall(r"[a-z0-9]+", clause)
            if len(tok) >= 2 and tok not in _INTEREST_STOPWORDS
        ]
        if not tokens:
            continue
        for tok in tokens:
            # Match whole word or simple singular/plural stem (e.g., startup/startups)
            stem = tok[:-1] if len(tok) > 4 and tok.endswith("s") else tok
            if re.search(rf"\b{re.escape(stem)}", low_haystack):
                return True
    return False


def recommend_events(settings: Settings, search: EventSearch) -> list[Event]:
    now_utc = datetime.now(timezone.utc)
    earliest_global_date = (now_utc - timedelta(hours=14)).date()
    sql_start = max(earliest_global_date, search.start_date) if search.start_date else earliest_global_date
    topics = [term.strip() for term in search.interests.split(",") if term.strip()]
    with readonly_cursor(settings) as cursor:
        cursor.execute(_SEARCH, (
            topics, not topics, *_location_params(search.location), sql_start,
            search.end_date or date.max,
            search.earliest, search.earliest, search.latest, search.latest,
        ))
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, values)) for values in cursor.fetchall()]
        if not rows:
            return []
        quotes = _seller_quotes(cursor, [row["id"] for row in rows])

    # Keep only events that are active according to their own region's local timezone.
    active_by_id: dict[int, object] = {}
    active_rows = []
    for row in rows:
        status = check_event_active(
            row["event_date"],
            row["event_time"],
            row.get("region"),
            row.get("location"),
            default_tz=settings.event_timezone,
            now_utc=now_utc,
        )
        if status.is_active:
            active_by_id[row["id"]] = status
            active_rows.append(row)
    rows = active_rows
    if not rows:
        return []

    # Within each relevance level, put events with usable prices first and retain
    # chronological order. Check whole occurrences so an unpriced duplicate cannot
    # hide a price on another site.
    matches = [row for row in rows if row["nearby"] and row["relevance"]]
    matches.sort(key=lambda row: (-row["relevance"], row["event_date"], row["event_time"] or time.max))
    by_slot = defaultdict(list)
    for row in rows:
        by_slot[row["event_date"], row["event_time"]].append(row)
    used = set()
    ranked = []
    for row in matches:
        if row["id"] in used:
            continue
        slot = by_slot[row["event_date"], row["event_time"]]
        peers = [
            other for other in slot
            if other["id"] not in used and (row is other or _same_occurrence(row, other))
        ]
        used.update(peer["id"] for peer in peers)
        offers = _offers(peers, quotes)
        if not offers:
            continue
        comparisons = compare_offers(offers)
        if not _matches_price_filter(search.price, comparisons, peers):
            continue
        venue = next((other["location"] for other in peers if _venue(other)), "")
        region = row["region"] or ""
        if region and region.casefold() not in venue.casefold():
            venue = f"{venue}, {region}" if venue else region
        status = active_by_id[row["id"]]
        reg_status = next(
            (str(p.get("registration_status") or "").strip() for p in peers if str(p.get("registration_status") or "").strip()),
            None,
        )
        event = Event(
            id=row["id"], name=row["event_name"], date=row["event_date"],
            time=row["event_time"], location=venue, comparisons=comparisons,
            timezone=status.timezone, timezone_abbr=status.timezone_abbr,
            status_label=status.status_label, registration_status=reg_status,
        )
        has_price = any(offer.price is not None for offer in offers)
        ranked.append((row["relevance"], has_price, event))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [event for _, _, event in ranked[:search.limit]]


class BrowseEventsRequest(BaseModel):
    """Flexible filter payload for the Discover timeline, Categories, Calendars, and Filters modal."""

    interests: str = Field(default="", max_length=250)
    category: str = Field(default="", max_length=60)
    host: str = Field(default="", max_length=160)
    location: str = Field(default="", max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    earliest: time | None = None
    latest: time | None = None
    price: str = Field(default="any", pattern="^(any|free|under40)$")
    limit: int = Field(default=100, ge=1, le=200)

    @model_validator(mode="after")
    def check_window(self) -> BrowseEventsRequest:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("The end date must be on or after the start date.")
        if any(value and value.tzinfo for value in (self.earliest, self.latest)):
            raise ValueError("Use local times without a time zone.")
        if self.earliest and self.latest and self.earliest > self.latest:
            raise ValueError("Choose a later end time for the daily window.")
        return self


_BROWSE = f"""
    SELECT id, event_name, event_date, event_time, region, location, host_name,
           registration_link, registration_status, created_at,
           left(event_information, 16000) AS event_information
    FROM public.events
    WHERE event_name IS NOT NULL AND btrim(event_name) <> ''
      AND (%s::date IS NULL OR event_date >= %s::date)
      AND (%s::date IS NULL OR event_date <= %s::date)
      AND (%s::time IS NULL OR (event_time IS NOT NULL AND event_time >= %s::time))
      AND (%s::time IS NULL OR (event_time IS NOT NULL AND event_time <= %s::time))
      AND ({_LOCATION_MATCH})
    ORDER BY event_date ASC, event_time ASC NULLS LAST, id ASC
    LIMIT 2000
"""


def _best_offer_price(comparisons: list[Comparison]) -> float | None:
    prices: list[float] = []
    for comp in comparisons:
        for offer in comp.offers:
            total = offer.total if offer.total is not None else offer.price
            if total is not None:
                prices.append(float(total))
    return min(prices) if prices else None


def browse_events_with_meta(
    settings: Settings, search: BrowseEventsRequest
) -> tuple[list[Event], int, list[dict[str, str]], dict[str, int]]:
    """Return ONLY active events according to each event's own region timezone.

    Returns (active_events, filtered_ended_count, live_region_clocks, category_counts).
    """
    empty_cats = {cat.slug: 0 for cat in CATEGORIES}
    now_utc = datetime.now(timezone.utc)
    earliest_global_date = (now_utc - timedelta(hours=14)).date()
    start_date = search.start_date if search.start_date is not None else earliest_global_date
    end_date = search.end_date
    raw_interests = search.interests.strip()

    with readonly_cursor(settings) as cursor:
        cursor.execute(
            _BROWSE,
            (
                start_date, start_date,
                end_date, end_date,
                search.earliest, search.earliest,
                search.latest, search.latest,
                *_location_params(search.location),
            ),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, values)) for values in cursor.fetchall()]
        if not rows:
            return [], 0, [], empty_cats
        quotes = _seller_quotes(cursor, [row["id"] for row in rows])

    category_slug = search.category.strip().lower()
    host_filter = search.host.strip().lower()

    if host_filter:
        rows = [
            row
            for row in rows
            if host_filter in str(row.get("host_name") or "").lower()
        ]
        if not rows:
            return [], 0, [], empty_cats

    if raw_interests:
        filtered_rows = []
        for row in rows:
            haystack = f"{row['event_name'] or ''} {row['host_name'] or ''} {(row['event_information'] or '')[:2000]}"
            if _matches_interest_query(raw_interests, haystack):
                filtered_rows.append(row)
        rows = filtered_rows
        if not rows:
            return [], 0, [], empty_cats

    # Evaluate active status strictly against each event's own region timezone.
    active_by_id: dict[int, object] = {}
    active_rows = []
    filtered_ended = 0
    tz_region_sample: dict[str, str] = {}

    for row in rows:
        status = check_event_active(
            row["event_date"],
            row["event_time"],
            row.get("region"),
            row.get("location"),
            default_tz=settings.event_timezone,
            now_utc=now_utc,
        )
        reg_label = (row.get("region") or "").strip()
        if reg_label and status.timezone not in tz_region_sample:
            tz_region_sample[status.timezone] = reg_label

        if status.is_active:
            active_by_id[row["id"]] = status
            active_rows.append(row)
        else:
            filtered_ended += 1

    region_clocks: list[dict[str, str]] = []
    for tz_name, reg_label in list(tz_region_sample.items())[:5]:
        clock_str, tz_abbr = format_region_clock(tz_name, now_utc=now_utc)
        region_clocks.append(
            {
                "region": reg_label,
                "timezone": tz_name,
                "timezone_abbr": tz_abbr,
                "clock": clock_str,
            }
        )

    if not active_rows:
        return [], filtered_ended, region_clocks, empty_cats

    by_slot = defaultdict(list)
    for row in active_rows:
        by_slot[row["event_date"], row["event_time"]].append(row)

    used = set()
    events: list[Event] = []
    category_counts: dict[str, int] = {cat.slug: 0 for cat in CATEGORIES}

    for row in active_rows:
        if row["id"] in used:
            continue
        slot = by_slot[row["event_date"], row["event_time"]]
        peers = [
            other for other in slot
            if other["id"] not in used and (row is other or _same_occurrence(row, other))
        ]
        used.update(peer["id"] for peer in peers)
        offers = _offers(peers, quotes)
        comparisons = compare_offers(offers) if offers else []

        if not _matches_price_filter(search.price, comparisons, peers):
            continue

        # Assign ONE single primary category per deduplicated event so counts never double-count.
        combined_title = " ".join(str(p.get("event_name") or "") for p in peers)
        combined_host = " ".join(str(p.get("host_name") or "") for p in peers)
        combined_info = " ".join(str(p.get("event_information") or "")[:1200] for p in peers)
        primary_cat = classify_primary_category(combined_title, combined_host, combined_info)
        if primary_cat:
            category_counts[primary_cat] += 1

        if category_slug and category_slug in CATEGORY_BY_SLUG and primary_cat != category_slug:
            continue

        if len(events) >= search.limit:
            continue

        venue = next((other["location"] for other in peers if _venue(other)), "")
        region = row["region"] or ""
        if region and region.casefold() not in venue.casefold():
            venue = f"{venue}, {region}" if venue else region

        status = active_by_id[row["id"]]
        reg_status = next(
            (str(p.get("registration_status") or "").strip() for p in peers if str(p.get("registration_status") or "").strip()),
            None,
        )
        events.append(
            Event(
                id=row["id"],
                name=row["event_name"],
                date=row["event_date"],
                time=row["event_time"],
                location=venue or region or "Location TBA",
                comparisons=comparisons,
                timezone=status.timezone,
                timezone_abbr=status.timezone_abbr,
                status_label=status.status_label,
                registration_status=reg_status,
            )
        )

    return events, filtered_ended, region_clocks, category_counts


def browse_events(settings: Settings, search: BrowseEventsRequest) -> list[Event]:
    """Return active calendar events for the Discover timeline and Filters modal."""
    events, _, _, _ = browse_events_with_meta(settings, search)
    return events


def list_event_regions(settings: Settings) -> list[str]:
    """Return the configured locations followed by other regions on the calendar."""
    return [item["name"] for item in list_region_counts(settings)]


def list_region_counts(settings: Settings) -> list[dict[str, object]]:
    """Return active event counts grouped by region using each region's own timezone."""
    now_utc = datetime.now(timezone.utc)
    earliest_global_date = (now_utc - timedelta(hours=14)).date()
    with readonly_cursor(settings) as cursor:
        cursor.execute(
            """
            SELECT btrim(region) AS region, event_date, event_time, location
            FROM public.events
            WHERE region IS NOT NULL AND btrim(region) <> ''
              AND event_name IS NOT NULL AND btrim(event_name) <> ''
            """
        )
        rows = cursor.fetchall()

    labels = {_normalize_location(name): name for name in PICKER_LOCATIONS}
    calendar_regions: set[str] = set()
    totals: dict[str, int] = defaultdict(int)
    actives: dict[str, int] = defaultdict(int)
    for region, ev_date, ev_time, loc in rows:
        reg = str(region)
        key = _normalize_location(reg)
        label = labels.get(key, reg)
        calendar_regions.add(label)
        groups = {label}
        # The country and online filters can include events listed under a city.
        if key in INDIAN_REGIONS or re.search(r"\bindia\b", loc or "", re.I):
            groups.add("India")
        if re.search(_LOCATION_PATTERNS["online"], f"{reg} {loc or ''}", re.I):
            groups.add("Online")
        if key in {"brooklyn", "kings county"}:
            groups.update(("Brooklyn", "Kings County"))
        for group in groups:
            totals[group] += 1
        if ev_date is not None and ev_date >= earliest_global_date:
            status = check_event_active(
                ev_date, ev_time, reg, loc,
                default_tz=settings.event_timezone,
                now_utc=now_utc,
            )
            if status.is_active:
                for group in groups:
                    actives[group] += 1

    # Keep the same popular calendar entries alongside the permanent locations.
    popular = sorted(calendar_regions, key=lambda name: (-actives[name], -totals[name], name))
    names = dict.fromkeys([*PICKER_LOCATIONS, *popular[:60]])
    return [
        {
            "name": reg,
            "count": actives[reg],
            "total": totals[reg],
            "timezone": "" if reg == "Online" else resolve_region_timezone(reg, default_tz=settings.event_timezone),
        }
        for reg in names if reg != "All Cities"
    ]


def count_upcoming_events(settings: Settings) -> int:
    """Return total active events across all regions using each event's own region timezone."""
    now_utc = datetime.now(timezone.utc)
    earliest_global_date = (now_utc - timedelta(hours=14)).date()
    with readonly_cursor(settings) as cursor:
        cursor.execute(
            """
            SELECT event_date, event_time, region, location
            FROM public.events
            WHERE event_name IS NOT NULL AND btrim(event_name) <> ''
              AND event_date IS NOT NULL
              AND event_date >= %s
            """,
            (earliest_global_date,),
        )
        rows = cursor.fetchall()

    return sum(
        1
        for ev_date, ev_time, reg, loc in rows
        if check_event_active(
            ev_date, ev_time, reg, loc,
            default_tz=settings.event_timezone,
            now_utc=now_utc,
        ).is_active
    )


def get_discover_hub(settings: Settings) -> dict[str, object]:
    """Return live Discover sections: Browse by Category, Featured Calendars, Explore Local Events."""
    now_utc = datetime.now(timezone.utc)
    earliest_global_date = (now_utc - timedelta(hours=14)).date()

    with readonly_cursor(settings) as cursor:
        cursor.execute(
            """
            SELECT id, event_name, event_date, event_time, region, location,
                   host_name, left(coalesce(event_information, ''), 2500) AS event_information
            FROM public.events
            WHERE event_name IS NOT NULL AND btrim(event_name) <> ''
              AND event_date IS NOT NULL
              AND event_date >= %s
            ORDER BY event_date ASC, event_time ASC NULLS LAST
            """,
            (earliest_global_date,),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, values)) for values in cursor.fetchall()]

    cat_counts: dict[str, int] = {cat.slug: 0 for cat in CATEGORIES}
    host_counts: dict[str, int] = defaultdict(int)
    host_samples: dict[str, dict[str, str]] = {}
    city_counts: dict[str, int] = defaultdict(int)

    for row in rows:
        status = check_event_active(
            row["event_date"],
            row["event_time"],
            row.get("region"),
            row.get("location"),
            default_tz=settings.event_timezone,
            now_utc=now_utc,
        )
        if not status.is_active:
            continue

        matched_cats = classify_event_categories(
            row.get("event_name"),
            row.get("host_name"),
            row.get("event_information"),
        )
        for slug in matched_cats:
            cat_counts[slug] += 1

        reg = str(row.get("region") or "").strip()
        if reg:
            city_counts[reg] += 1

        host = " ".join(str(row.get("host_name") or "").split()).strip()
        if host and host.casefold() not in {"unknown", "n/a", "tba", "none"}:
            host_counts[host] += 1
            if host not in host_samples:
                info = " ".join(str(row.get("event_information") or "").split())
                snippet = info[:115].rstrip() + ("..." if len(info) > 115 else "")
                if not snippet or snippet.lower().startswith("page title:"):
                    snippet = f"Upcoming community events including {row['event_name']}."
                host_samples[host] = {
                    "summary": snippet,
                    "region": reg or "Multiple locations",
                }

    categories_out = [
        {
            "slug": cat.slug,
            "label": cat.label,
            "color": cat.color,
            "count": cat_counts[cat.slug],
        }
        for cat in CATEGORIES
    ]

    top_hosts = sorted(host_counts.items(), key=lambda item: (-item[1], item[0].casefold()))[:9]
    featured_calendars = [
        {
            "name": name,
            "count": count,
            "summary": host_samples[name]["summary"],
            "region": host_samples[name]["region"],
        }
        for name, count in top_hosts
    ]

    continents_map: dict[str, list[dict[str, object]]] = {c: [] for c in CONTINENT_ORDER}
    for city_name, count in sorted(city_counts.items(), key=lambda item: (-item[1], item[0].casefold())):
        continent = resolve_continent(city_name)
        continents_map[continent].append(
            {
                "name": city_name,
                "count": count,
                "timezone": resolve_region_timezone(city_name, default_tz=settings.event_timezone),
            }
        )

    local_continents = [
        {
            "continent": cont,
            "total_events": sum(int(c["count"]) for c in continents_map[cont]),
            "cities": continents_map[cont],
        }
        for cont in CONTINENT_ORDER
    ]

    return {
        "categories": categories_out,
        "featured_calendars": featured_calendars,
        "local_continents": local_continents,
    }
