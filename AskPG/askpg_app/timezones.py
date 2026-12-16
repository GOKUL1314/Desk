"""Per-region IANA timezone resolution and active-event comparison."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

# Region / city -> IANA timezone mapping covering all DB regions plus major global hubs.
_REGION_TIMEZONES: dict[str, str] = {
    # Pacific Time (America/Los_Angeles)
    "alameda": "America/Los_Angeles",
    "anaheim": "America/Los_Angeles",
    "bellevue": "America/Los_Angeles",
    "bellingham": "America/Los_Angeles",
    "berkeley": "America/Los_Angeles",
    "half moon bay": "America/Los_Angeles",
    "hollywood": "America/Los_Angeles",
    "las vegas": "America/Los_Angeles",
    "long beach": "America/Los_Angeles",
    "los angeles": "America/Los_Angeles",
    "menlo park": "America/Los_Angeles",
    "mercer island": "America/Los_Angeles",
    "mountain view": "America/Los_Angeles",
    "oakland": "America/Los_Angeles",
    "palo alto": "America/Los_Angeles",
    "pasadena": "America/Los_Angeles",
    "portland": "America/Los_Angeles",
    "redmond": "America/Los_Angeles",
    "redwood city": "America/Los_Angeles",
    "redwood shores": "America/Los_Angeles",
    "riverside": "America/Los_Angeles",
    "sacramento": "America/Los_Angeles",
    "san diego": "America/Los_Angeles",
    "san francisco": "America/Los_Angeles",
    "san jose": "America/Los_Angeles",
    "santa barbara": "America/Los_Angeles",
    "santa clara": "America/Los_Angeles",
    "santa cruz": "America/Los_Angeles",
    "seattle": "America/Los_Angeles",
    "stanford": "America/Los_Angeles",
    "sunnyvale": "America/Los_Angeles",
    "vancouver": "America/Vancouver",

    # Mountain Time (America/Denver) & Arizona (America/Phoenix)
    "aspen": "America/Denver",
    "denver": "America/Denver",
    "las cruces": "America/Denver",
    "park city": "America/Denver",
    "saint george": "America/Denver",
    "salt lake city": "America/Denver",
    "sandy": "America/Denver",
    "mesa": "America/Phoenix",
    "phoenix": "America/Phoenix",
    "scottsdale": "America/Phoenix",

    # Central Time (America/Chicago) & Mexico
    "austin": "America/Chicago",
    "chicago": "America/Chicago",
    "dallas": "America/Chicago",
    "dallas fort worth": "America/Chicago",
    "glenpool": "America/Chicago",
    "houston": "America/Chicago",
    "huntsville": "America/Chicago",
    "kansas city": "America/Chicago",
    "lincoln": "America/Chicago",
    "madison": "America/Chicago",
    "milwaukee": "America/Chicago",
    "minneapolis": "America/Chicago",
    "murfreesboro": "America/Chicago",
    "nashville": "America/Chicago",
    "new orleans": "America/Chicago",
    "omaha": "America/Chicago",
    "rosemont": "America/Chicago",
    "saint paul": "America/Chicago",
    "springfield": "America/Chicago",
    "st louis": "America/Chicago",
    "st paul": "America/Chicago",
    "guadalajara": "America/Mexico_City",
    "mexico city": "America/Mexico_City",
    "monterrey": "America/Monterrey",

    # Eastern Time (America/New_York / America/Toronto)
    "atlanta": "America/New_York",
    "baltimore": "America/New_York",
    "boston": "America/New_York",
    "brooklyn": "America/New_York",
    "charleston": "America/New_York",
    "charlotte": "America/New_York",
    "charlottesville": "America/New_York",
    "chattanooga": "America/New_York",
    "columbia": "America/New_York",
    "columbus": "America/New_York",
    "detroit": "America/New_York",
    "fairborn": "America/New_York",
    "grand rapids": "America/New_York",
    "jersey city": "America/New_York",
    "miami": "America/New_York",
    "new york": "America/New_York",
    "orlando": "America/New_York",
    "philadelphia": "America/New_York",
    "princeton": "America/New_York",
    "raleigh": "America/New_York",
    "reston": "America/New_York",
    "richmond": "America/New_York",
    "sandusky": "America/New_York",
    "st petersburg": "America/New_York",
    "tampa": "America/New_York",
    "washington": "America/New_York",
    "montreal": "America/Toronto",
    "toronto": "America/Toronto",

    # Atlantic & Hawaii
    "halifax": "America/Halifax",
    "honolulu": "Pacific/Honolulu",

    # India (Asia/Kolkata)
    "ahmedabad": "Asia/Kolkata",
    "bangalore": "Asia/Kolkata",
    "bengaluru": "Asia/Kolkata",
    "chandigarh": "Asia/Kolkata",
    "chennai": "Asia/Kolkata",
    "coimbatore": "Asia/Kolkata",
    "delhi": "Asia/Kolkata",
    "goa": "Asia/Kolkata",
    "gurgaon": "Asia/Kolkata",
    "gurugram": "Asia/Kolkata",
    "hyderabad": "Asia/Kolkata",
    "indore": "Asia/Kolkata",
    "jaipur": "Asia/Kolkata",
    "kochi": "Asia/Kolkata",
    "kolkata": "Asia/Kolkata",
    "lucknow": "Asia/Kolkata",
    "mumbai": "Asia/Kolkata",
    "new delhi": "Asia/Kolkata",
    "noida": "Asia/Kolkata",
    "pune": "Asia/Kolkata",

    # Europe, Middle East & APAC
    "amsterdam": "Europe/Amsterdam",
    "barcelona": "Europe/Madrid",
    "berlin": "Europe/Berlin",
    "dubai": "Asia/Dubai",
    "dublin": "Europe/Dublin",
    "london": "Europe/London",
    "madrid": "Europe/Madrid",
    "melbourne": "Australia/Melbourne",
    "paris": "Europe/Paris",
    "singapore": "Asia/Singapore",
    "sydney": "Australia/Sydney",
    "tokyo": "Asia/Tokyo",
}

_STATE_TIMEZONES: dict[str, str] = {
    "CA": "America/Los_Angeles",
    "WA": "America/Los_Angeles",
    "OR": "America/Los_Angeles",
    "NV": "America/Los_Angeles",
    "AZ": "America/Phoenix",
    "CO": "America/Denver",
    "UT": "America/Denver",
    "NM": "America/Denver",
    "TX": "America/Chicago",
    "IL": "America/Chicago",
    "MN": "America/Chicago",
    "WI": "America/Chicago",
    "MO": "America/Chicago",
    "TN": "America/Chicago",
    "LA": "America/Chicago",
    "NE": "America/Chicago",
    "OK": "America/Chicago",
    "AL": "America/Chicago",
    "NY": "America/New_York",
    "NJ": "America/New_York",
    "MA": "America/New_York",
    "PA": "America/New_York",
    "DC": "America/New_York",
    "MD": "America/New_York",
    "VA": "America/New_York",
    "NC": "America/New_York",
    "SC": "America/New_York",
    "GA": "America/New_York",
    "FL": "America/New_York",
    "OH": "America/New_York",
    "MI": "America/New_York",
    "HI": "Pacific/Honolulu",
}

_STATE_RE = re.compile(r",\s*([A-Z]{2})\b")
_TZ_ABBR_FRIENDLY: dict[str, str] = {
    "Asia/Kolkata": "IST",
    "Asia/Dubai": "GST",
    "Asia/Singapore": "SGT",
    "Asia/Tokyo": "JST",
}


@dataclass(frozen=True)
class ActiveCheck:
    is_active: bool
    timezone: str
    timezone_abbr: str
    local_now: dt.datetime
    status_label: str


def _norm(value: str | None) -> str:
    return " ".join(re.findall(r"[a-z]+", (value or "").casefold()))


def resolve_region_timezone(
    region: str | None,
    location: str | None = None,
    default_tz: str = "America/Los_Angeles",
) -> str:
    """Resolve an event's region/location to its IANA timezone name."""
    norm_region = _norm(region)
    if norm_region in _REGION_TIMEZONES:
        return _REGION_TIMEZONES[norm_region]

    # Try substring match on multi-part region or location text (longest city keys first)
    combined = f" {norm_region} {_norm(location)} "
    for city_key, tz_name in _REGION_TIMEZONES.items():
        if len(city_key) >= 4 and f" {city_key} " in combined:
            return tz_name

    # Fallback to US state abbreviation in location (e.g., "San Jose, CA")
    for text in (region or "", location or ""):
        state_match = _STATE_RE.search(text)
        if state_match and state_match.group(1) in _STATE_TIMEZONES:
            return _STATE_TIMEZONES[state_match.group(1)]

    return default_tz


def _friendly_tz_abbr(tz_name: str, local_dt: dt.datetime) -> str:
    abbr = local_dt.tzname() or ""
    if abbr and not abbr.startswith(("+", "-")):
        return abbr
    return _TZ_ABBR_FRIENDLY.get(tz_name, abbr or tz_name)


def check_event_active(
    event_date: dt.date | None,
    event_time: dt.time | None,
    region: str | None,
    location: str | None = None,
    *,
    default_tz: str = "America/Los_Angeles",
    now_utc: dt.datetime | None = None,
) -> ActiveCheck:
    """Determine if an event is active by comparing against current time in its own region timezone."""
    tz_name = resolve_region_timezone(region, location, default_tz=default_tz)
    zone = ZoneInfo(tz_name)
    utc_ref = now_utc if now_utc is not None else dt.datetime.now(dt.timezone.utc)
    if utc_ref.tzinfo is None:
        utc_ref = utc_ref.replace(tzinfo=dt.timezone.utc)
    local_now = utc_ref.astimezone(zone)
    tz_abbr = _friendly_tz_abbr(tz_name, local_now)

    if event_date is None:
        return ActiveCheck(
            is_active=False,
            timezone=tz_name,
            timezone_abbr=tz_abbr,
            local_now=local_now,
            status_label="Date TBA",
        )

    local_today = local_now.date()
    if event_date < local_today:
        return ActiveCheck(
            is_active=False,
            timezone=tz_name,
            timezone_abbr=tz_abbr,
            local_now=local_now,
            status_label="Ended",
        )

    if event_date == local_today:
        if event_time is None:
            return ActiveCheck(
                is_active=True,
                timezone=tz_name,
                timezone_abbr=tz_abbr,
                local_now=local_now,
                status_label=f"Active today ({tz_abbr})",
            )
        event_dt = dt.datetime.combine(event_date, event_time, tzinfo=zone)
        if event_dt < local_now:
            return ActiveCheck(
                is_active=False,
                timezone=tz_name,
                timezone_abbr=tz_abbr,
                local_now=local_now,
                status_label="Ended",
            )
        delta_minutes = int((event_dt - local_now).total_seconds() // 60)
        if delta_minutes < 60:
            label = f"Starts in {max(delta_minutes, 1)}m ({tz_abbr})"
        else:
            hours, mins = divmod(delta_minutes, 60)
            label = (
                f"Starts in {hours}h {mins}m ({tz_abbr})"
                if mins
                else f"Starts in {hours}h ({tz_abbr})"
            )
        return ActiveCheck(
            is_active=True,
            timezone=tz_name,
            timezone_abbr=tz_abbr,
            local_now=local_now,
            status_label=label,
        )

    days_away = (event_date - local_today).days
    if days_away == 1:
        label = f"Tomorrow ({tz_abbr})"
    else:
        label = f"Active · {tz_abbr}"
    return ActiveCheck(
        is_active=True,
        timezone=tz_name,
        timezone_abbr=tz_abbr,
        local_now=local_now,
        status_label=label,
    )


def format_region_clock(tz_name: str, now_utc: dt.datetime | None = None) -> tuple[str, str]:
    """Return (formatted local clock '4:10 AM', tz_abbr 'PST') for a timezone."""
    zone = ZoneInfo(tz_name)
    utc_ref = now_utc if now_utc is not None else dt.datetime.now(dt.timezone.utc)
    if utc_ref.tzinfo is None:
        utc_ref = utc_ref.replace(tzinfo=dt.timezone.utc)
    local_now = utc_ref.astimezone(zone)
    hour = local_now.hour % 12 or 12
    suffix = "PM" if local_now.hour >= 12 else "AM"
    clock = f"{hour}:{local_now.minute:02d} {suffix}"
    return clock, _friendly_tz_abbr(tz_name, local_now)
