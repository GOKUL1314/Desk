# core/extractor.py - Step 6: Multi-strategy rule-based data extraction engine.
# Executes 6 deterministic extraction strategies in sequence:
#   a) JSON-LD (<script type="application/ld+json">)
#   b) Embedded JSON (__NEXT_DATA__, __INITIAL_STATE__)
#   c) Repeated DOM Cards (with field_detectors)
#   d) Heading Sections (date/category headings above cards)
#   e) Label Rules ("Label: Value" lines and list sections)
#   f) HTML Tables (table rows and columns)

import json
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from bs4 import BeautifulSoup, Tag
from extractor_app.data_extractor.field_detectors import (
    detect_comments,
    detect_date,
    detect_points,
    detect_registration_status,
    extract_fields_from_dom_node,
    format_currency_amount,
)
from extractor_app.data_extractor.synonyms import ENTITY_SINGULAR_MAP, match_synonym
from extractor_app.data_extractor.schemas import ColumnSpec, ExtractionPlan, Row
from extractor_app.utils.html import make_soup
from extractor_app.utils.logger import logger


def _clean_str(val: Any) -> str:
    """Cleans a string or extracts readable text."""
    if val is None:
        return ""
    text = str(val).strip()
    return re.sub(r"\s+", " ", text)


_TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
}
_INTERNAL_LUMA_ID_RE = re.compile(r"^(?:calev|evt)-[A-Za-z0-9_-]+$", re.IGNORECASE)


def _strip_query_param(url: str, key: str, value: Optional[str] = None) -> str:
    """Removes a specific query parameter (e.g. 'k=c') from a URL."""
    parsed = urlparse(url)
    if not parsed.query:
        return url
    filtered = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not (k == key and (value is None or v == value))
    ]
    return urlunparse(parsed._replace(query=urlencode(filtered)))


def _strip_tracking_params(url: str) -> str:
    """Removes common tracking query parameters (utm_*, fbclid, gclid) from a URL."""
    parsed = urlparse((url or "").strip())
    if not parsed.query:
        return (url or "").strip()
    filtered = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_QUERY_PARAMS
    ]
    return urlunparse(parsed._replace(query=urlencode(filtered)))


def _is_internal_luma_api_id(value: str) -> bool:
    """Returns True for internal Luma API IDs (`calev-...`, `evt-...`) that are not public page slugs."""
    return bool(_INTERNAL_LUMA_ID_RE.match((value or "").strip()))


def _is_calendar_anchor(tag: Tag) -> bool:
    """Returns True if an anchor tag is a Luma calendar card link (contains '?k=c' or k=c param)."""
    href = (tag.get("href") or "").strip()
    if not href:
        return False
    if "?k=c" in href or "&k=c" in href:
        return True
    parsed = urlparse(href)
    return any(k == "k" and v == "c" for k, v in parse_qsl(parsed.query))


_CALENDAR_LIST_KEYS = {"calendars", "featured_calendars", "popular_calendars", "calendar_list"}


def _is_inside_calendar_section(tag: Tag) -> bool:
    """Returns True if the element is or sits inside a dedicated calendars container."""
    for el in [tag, *tag.parents]:
        if not isinstance(el, Tag):
            continue
        cls_str = " ".join(el.get("class") or []).lower()
        if any(k in cls_str for k in ("calendars-section", "calendar-list", "calendar-item", "calendar-card")):
            return True
    return False


def _format_iso_datetime(iso_str: str, tz_name: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """Converts an ISO 8601 datetime string to (DD-MM-YYYY, HH:MM)."""
    if not iso_str or not isinstance(iso_str, str):
        return None, None
    try:
        from datetime import datetime
        import zoneinfo

        # Normalize Zulu indicator
        clean_iso = iso_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_iso)
        if tz_name:
            try:
                dt = dt.astimezone(zoneinfo.ZoneInfo(tz_name))
            except Exception:
                pass
        date_str = dt.strftime("%d-%m-%Y")
        time_str = dt.strftime("%H:%M")
        return date_str, time_str
    except Exception:
        # Fallback regex extraction
        date_match = re.search(r"(\d{4})-(\d{2})-(\d{2})", iso_str)
        time_match = re.search(r"T(\d{2}:\d{2})", iso_str)
        d_str = f"{date_match.group(3)}-{date_match.group(2)}-{date_match.group(1)}" if date_match else None
        t_str = time_match.group(1) if time_match else None
        return d_str, t_str


def _iter_captured_api_payloads(soup: BeautifulSoup) -> List[Any]:
    """Parses captured XHR/fetch JSON payloads embedded by the Playwright fetcher."""
    captured_script = soup.find("script", id="__CAPTURED_API_DATA__")
    if not captured_script or not captured_script.string:
        return []
    try:
        raw = json.loads(captured_script.string)
        if not isinstance(raw, list):
            return []
        payloads: List[Any] = []
        for item in raw:
            if isinstance(item, dict) and "data" in item:
                payloads.append(item["data"])
            else:
                payloads.append(item)
        return payloads
    except Exception:
        return []


def _extract_luma_event_lists(payload: Any) -> List[List[Dict[str, Any]]]:
    """Finds Luma event entry arrays inside a JSON payload (__NEXT_DATA__ or API response)."""
    lists: List[List[Dict[str, Any]]] = []
    if not isinstance(payload, dict):
        return lists

    def _looks_like_event_list(val: Any) -> bool:
        return (
            isinstance(val, list)
            and len(val) > 0
            and isinstance(val[0], dict)
            and ("event" in val[0] or "start_at" in val[0] or "api_id" in val[0])
        )

    # Direct API pagination payload: {"entries": [...]} or {"events": [...]}
    for key in ("entries", "events", "upcoming_events", "featured_items", "items"):
        val = payload.get(key)
        if key in ("entries", "events") and isinstance(val, list) and val:
            lists.append(val)
        elif _looks_like_event_list(val):
            lists.append(val)

    # Nested under data: {"data": {"entries": [...]}} or {"data": {"events": [...]}}
    data_node = payload.get("data")
    if isinstance(data_node, dict):
        for key in ("entries", "events", "upcoming_events", "featured_items", "items"):
            val = data_node.get(key)
            if key in ("entries", "events") and isinstance(val, list) and val:
                lists.append(val)
            elif _looks_like_event_list(val):
                lists.append(val)

    # __NEXT_DATA__ path: props.pageProps.initialData(.data).events/entries/featured_items
    initial_data = payload.get("props", {}).get("pageProps", {}).get("initialData", {})
    if isinstance(initial_data, dict):
        for container in (initial_data, initial_data.get("data")):
            if not isinstance(container, dict):
                continue
            for key in ("entries", "events", "upcoming_events", "featured_items"):
                val = container.get(key)
                if key in ("entries", "events") and isinstance(val, list) and val:
                    lists.append(val)
                elif _looks_like_event_list(val):
                    lists.append(val)

    return lists


def _parse_luma_event_entry(ev: Dict[str, Any], base_url: str) -> Optional[Dict[str, Any]]:
    """Converts a single Luma event entry (from SSR __NEXT_DATA__ or API) into a record dict."""
    if not isinstance(ev, dict):
        return None
    item = ev.get("event") if isinstance(ev.get("event"), dict) else ev
    cal = ev.get("calendar") if isinstance(ev.get("calendar"), dict) else {}

    name = _clean_str(item.get("name"))
    if not name:
        return None

    sources: Dict[str, str] = {"Name": "event.name"}
    rec: Dict[str, Any] = {"Name": name, "__raw_json__": ev, "__sources__": sources}

    raw_url = _clean_str(
        item.get("url")
        or item.get("event_url")
        or item.get("registration_url")
        or item.get("external_url")
        or item.get("website")
    )
    if raw_url and not _is_internal_luma_api_id(raw_url):
        rec["Link"] = _strip_tracking_params(urljoin(base_url, raw_url))
        sources["Link"] = "https://luma.com/{event.url}"

    # Date and Time with timezone support
    start_at = item.get("start_at") or ev.get("start_at")
    tz = item.get("timezone", "America/Los_Angeles")
    if start_at:
        d_str, t_str = _format_iso_datetime(start_at, tz_name=tz)
        if d_str:
            rec["Date"] = d_str
            sources["Date"] = "event.start_at"
        if t_str:
            rec["Time"] = t_str
            sources["Time"] = "event.start_at"

    # Calendar Name & Calendar Link
    cal_name = _clean_str(cal.get("name"))
    cal_slug = _clean_str(cal.get("slug"))
    is_personal_cal = bool(cal.get("is_personal")) or cal_name.lower() == "personal"
    if cal_name:
        rec["Calendar Name"] = cal_name
        sources["Calendar Name"] = "calendar.name"
    if cal_slug:
        rec["Calendar Link"] = f"https://luma.com/{cal_slug}"
        sources["Calendar Link"] = "https://luma.com/{calendar.slug}"

    # Host (existing plain 'host' behavior), Host Name, and Host Link
    hosts_list = ev.get("hosts") if isinstance(ev.get("hosts"), list) else []
    first_host = hosts_list[0] if hosts_list and isinstance(hosts_list[0], dict) else {}
    first_host_name = _clean_str(first_host.get("name"))

    if cal_name and not is_personal_cal:
        rec["Host"] = cal_name
        sources["Host"] = "calendar.name"
    elif first_host_name:
        rec["Host"] = first_host_name
        sources["Host"] = "hosts.0.name"
    elif cal_name:
        rec["Host"] = cal_name
        sources["Host"] = "calendar.name"

    if first_host_name:
        rec["Host Name"] = first_host_name
        sources["Host Name"] = "hosts.0.name"
    elif cal_name and not is_personal_cal:
        rec["Host Name"] = cal_name
        sources["Host Name"] = "calendar.name"

    if first_host:
        host_handle = _clean_str(first_host.get("username") or first_host.get("api_id"))
        if host_handle:
            rec["Host Link"] = f"https://luma.com/user/{host_handle}"
            sources["Host Link"] = (
                "https://luma.com/user/{hosts.0.username}"
                if first_host.get("username")
                else "https://luma.com/user/{hosts.0.api_id}"
            )
        else:
            host_site = _clean_str(first_host.get("website"))
            if host_site.startswith(("http://", "https://")):
                rec["Host Link"] = host_site
                sources["Host Link"] = "hosts.0.website"
    elif cal_slug and not is_personal_cal:
        rec["Host Link"] = f"https://luma.com/{cal_slug}"
        sources["Host Link"] = "https://luma.com/{calendar.slug}"

    # Location from sublocality, city_state, city, or online fallback
    geo = item.get("geo_address_info") if isinstance(item.get("geo_address_info"), dict) else {}
    for geo_key in ("sublocality", "city_state", "city"):
        geo_val = _clean_str(geo.get(geo_key))
        if geo_val:
            rec["Location"] = geo_val
            sources["Location"] = f"event.geo_address_info.{geo_key}"
            break
    geo_city = _clean_str(geo.get("city") or geo.get("city_state"))
    if geo_city:
        rec["__geo_city__"] = geo_city
    if "Location" not in rec and item.get("location_type") == "online":
        rec["Location"] = "Online"
        sources["Location"] = "event.location_type"

    # Optional Registration_status from ticket_info / registration_availability
    reg_status, reg_src = _extract_luma_registration_status(ev)
    if reg_status and reg_src:
        rec["Registration_status"] = reg_status
        sources["Registration_status"] = reg_src

    # Keep Price only for instructions that ask for a Price column
    ticket_info = ev.get("ticket_info") if isinstance(ev.get("ticket_info"), dict) else {}
    if ticket_info:
        if ticket_info.get("is_free") is True:
            rec["Price"] = "Free"
            sources["Price"] = "ticket_info.is_free"
        elif ticket_info.get("price"):
            price_obj = ticket_info.get("price")
            if isinstance(price_obj, dict) and price_obj.get("cents") is not None:
                cents = price_obj["cents"]
                curr = str(price_obj.get("currency", "")).upper()
                amount = f"{cents / 100:.2f}".rstrip("0").rstrip(".")
                rec["Price"] = f"{curr} {amount}".strip()
                sources["Price"] = "ticket_info.price"

    return rec


def _extract_luma_registration_status(ev: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """
    Deterministically derives standardized Registration_status for a Luma event entry.
    Prioritizes explicit registration status (Waitlist, Sold Out, Registration Closed,
    Near Capacity, Price TBA) over ticket price / Free, and never assumes missing price is Free.
    """
    ra = str(ev.get("registration_availability") or "").strip().lower()
    ti = ev.get("ticket_info") if isinstance(ev.get("ticket_info"), dict) else {}

    # 1. Explicit status overrides
    if ra == "waitlist" or ev.get("waitlist_active") is True:
        return "Waitlist", "registration_availability / waitlist_active"
    if ra in ("sold-out", "sold_out") or ti.get("is_sold_out") is True:
        return "Sold Out", "registration_availability / ticket_info.is_sold_out"
    if ra in ("closed", "registration-closed", "registration_closed", "ended", "past"):
        return "Registration Closed", "registration_availability"
    if ti.get("is_near_capacity") is True or ra in ("near-capacity", "near_capacity", "almost-full", "almost_full"):
        return "Near Capacity", "ticket_info.is_near_capacity"
    if ra in ("tba", "price-tba", "price_tba") or (
        ti.get("is_free") is False and ti.get("price") is None and ti.get("max_price") is None
    ):
        return "Price TBA", "ticket_info"

    # 2. Paid ticket price with currency
    if ti.get("is_free") is not True:
        price_obj = ti.get("price") or ti.get("max_price")
        if isinstance(price_obj, dict) and price_obj.get("cents") is not None:
            try:
                cents = float(price_obj["cents"])
            except (TypeError, ValueError):
                cents = 0.0
            if cents > 0:
                curr = str(price_obj.get("currency") or "USD").upper()
                return format_currency_amount(curr, cents / 100.0), "ticket_info.price"

    # 3. Free admission
    if ti.get("is_free") is True:
        return "Free", "ticket_info.is_free"
    if isinstance(ti.get("price"), dict) and ti["price"].get("cents") == 0 and ti.get("is_free") is not False:
        return "Free", "ticket_info.price"

    # 4. Explicit open registration when no price/free info was provided
    if ra == "open":
        return "Open", "registration_availability"

    return None, None


def _extract_json_ld_registration_status(item: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """Extracts standardized Registration_status from schema.org JSON-LD Event fields."""
    offers_raw = item.get("offers")
    offer_list = offers_raw if isinstance(offers_raw, list) else ([offers_raw] if isinstance(offers_raw, dict) else [])

    # 1. Explicit text statuses in offer name/description
    for off in offer_list:
        if not isinstance(off, dict):
            continue
        for key in ("name", "description"):
            text_val = _clean_str(off.get(key))
            if text_val:
                detected = detect_registration_status(text_val)
                if detected in ("Waitlist", "Sold Out", "Registration Closed", "Near Capacity", "Price TBA"):
                    return detected, f"JSON-LD offers.{key}"

    # 2. Schema.org availability flags
    avail_strings = [str(off.get("availability", "")) for off in offer_list if isinstance(off, dict)]
    if any("SoldOut" in a for a in avail_strings):
        return "Sold Out", "JSON-LD offers.availability"
    if any("LimitedAvailability" in a for a in avail_strings):
        return "Near Capacity", "JSON-LD offers.availability"

    # 3. Paid price > 0
    for off in offer_list:
        if not isinstance(off, dict) or "price" not in off:
            continue
        raw_price = off.get("price")
        curr = str(off.get("priceCurrency") or "USD").strip().upper()
        try:
            num_price = float(str(raw_price).replace(",", "").strip())
        except (TypeError, ValueError):
            num_price = None
        if num_price is not None and num_price > 0:
            return format_currency_amount(curr, num_price), "JSON-LD offers.price"
        if isinstance(raw_price, str):
            detected = detect_registration_status(raw_price)
            if detected:
                return detected, "JSON-LD offers.price"

    # 4. Free admission
    if item.get("isAccessibleForFree") is True:
        return "Free", "JSON-LD isAccessibleForFree"
    for off in offer_list:
        if not isinstance(off, dict):
            continue
        raw_price = off.get("price")
        if raw_price is not None:
            try:
                if float(str(raw_price).replace(",", "").strip()) == 0:
                    return "Free", "JSON-LD offers.price"
            except (TypeError, ValueError):
                pass

    # 5. InStock without price -> Open
    if any("InStock" in a for a in avail_strings):
        return "Open", "JSON-LD offers.availability"

    return None, None


def _extract_generic_json_registration_status(item: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """Extracts Registration_status from generic event JSON objects (non-Luma APIs)."""
    for key in ("registration_status", "ticket_status", "availability", "status"):
        val = item.get(key)
        if isinstance(val, str) and val.strip():
            detected = detect_registration_status(val.strip())
            if detected:
                return detected, f"JSON {key}"

    if item.get("waitlist_active") is True or item.get("is_waitlist") is True:
        return "Waitlist", "JSON waitlist"
    if item.get("is_sold_out") is True or item.get("sold_out") is True:
        return "Sold Out", "JSON is_sold_out"
    if item.get("is_near_capacity") is True or item.get("near_capacity") is True:
        return "Near Capacity", "JSON is_near_capacity"

    for key in ("price", "ticket_price", "cost", "fee"):
        val = item.get(key)
        if val is not None and str(val).strip():
            detected = detect_registration_status(str(val))
            if detected:
                return detected, f"JSON {key}"
            try:
                num = float(str(val).replace(",", "").strip())
                curr = str(item.get("currency") or item.get("priceCurrency") or "USD").upper()
                if num > 0:
                    return format_currency_amount(curr, num), f"JSON {key}"
                if num == 0:
                    return "Free", f"JSON {key}"
            except (TypeError, ValueError):
                pass

    if item.get("is_free") is True:
        return "Free", "JSON is_free"

    return None, None


def _find_luma_sublocalities(soup: BeautifulSoup) -> Dict[str, str]:
    """Finds specific sublocalities (e.g. SoMa, South Beach) from __NEXT_DATA__ and captured API data."""
    sublocalities: Dict[str, str] = {}
    payloads: List[Any] = _iter_captured_api_payloads(soup)
    next_script = soup.find("script", id="__NEXT_DATA__")
    if next_script and next_script.string:
        try:
            payloads.append(json.loads(next_script.string))
        except Exception:
            pass

    for payload in payloads:
        for ev_list in _extract_luma_event_lists(payload):
            for ev in ev_list:
                if not isinstance(ev, dict):
                    continue
                item = ev.get("event") if isinstance(ev.get("event"), dict) else ev
                url_slug = item.get("url", "")
                geo = item.get("geo_address_info") if isinstance(item.get("geo_address_info"), dict) else {}
                sublocality = geo.get("sublocality") or geo.get("city")
                if url_slug and sublocality:
                    sublocalities[str(url_slug).rstrip("/").split("/")[-1]] = sublocality
    return sublocalities


# ---------------------------------------------------------------------------
# Strategy a: JSON-LD Extraction
# ---------------------------------------------------------------------------

def _extract_json_ld(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Extracts records from application/ld+json scripts."""
    records: List[Dict[str, Any]] = []
    sublocalities = _find_luma_sublocalities(soup)

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        content = (script.string or "").strip()
        if not content:
            continue
        try:
            data = json.loads(content)
            items = data if isinstance(data, list) else [data]
            for root_item in items:
                if not isinstance(root_item, dict):
                    continue

                candidates: List[Dict[str, Any]] = []
                # Check for ItemList
                if root_item.get("@type") == "ItemList" and "itemListElement" in root_item:
                    for el in root_item["itemListElement"]:
                        if isinstance(el, dict):
                            sub = el.get("item") if isinstance(el.get("item"), dict) else el
                            candidates.append(sub)
                elif "@graph" in root_item and isinstance(root_item["@graph"], list):
                    candidates.extend([g for g in root_item["@graph"] if isinstance(g, dict)])
                else:
                    candidates.append(root_item)

                for item in candidates:
                    t_val = str(item.get("@type", ""))
                    if not any(k in t_val for k in ("Event", "JobPosting", "Article", "NewsArticle", "Product", "Course")):
                        continue

                    sources: Dict[str, str] = {}
                    rec: Dict[str, Any] = {"__raw_json__": item, "__sources__": sources}
                    # Name
                    rec["Name"] = _clean_str(item.get("name") or item.get("headline") or item.get("title"))
                    if rec["Name"]:
                        sources["Name"] = "JSON-LD name"

                    # Link
                    raw_link = item.get("url") or item.get("@id") or ""
                    if raw_link:
                        rec["Link"] = urljoin(base_url, raw_link)
                        sources["Link"] = "JSON-LD url"

                    # Date and Time
                    start_date = item.get("startDate") or item.get("datePublished") or item.get("datePosted")
                    if start_date:
                        d_str, t_str = _format_iso_datetime(start_date)
                        if d_str:
                            rec["Date"] = d_str
                            sources["Date"] = "JSON-LD startDate"
                        if t_str:
                            rec["Time"] = t_str
                            sources["Time"] = "JSON-LD startDate"

                    # Host / Organizer (handle both Organization/Calendar and Person/Host entries)
                    org_raw = item.get("organizer") or item.get("hiringOrganization") or item.get("author") or item.get("publisher")
                    org_list = org_raw if isinstance(org_raw, list) else ([org_raw] if org_raw else [])
                    first_org = org_list[0] if org_list else None
                    if isinstance(first_org, dict):
                        rec["Host"] = _clean_str(first_org.get("name"))
                        if rec["Host"]:
                            sources["Host"] = "JSON-LD organizer.0.name"
                    elif isinstance(first_org, str):
                        rec["Host"] = _clean_str(first_org)
                        if rec["Host"]:
                            sources["Host"] = "JSON-LD organizer"

                    for org_idx, org_entry in enumerate(org_list):
                        if not isinstance(org_entry, dict):
                            continue
                        org_type = str(org_entry.get("@type", "")).lower()
                        org_name = _clean_str(org_entry.get("name"))
                        org_url = _clean_str(org_entry.get("url"))
                        if org_type == "organization":
                            if org_name and "Calendar Name" not in rec:
                                rec["Calendar Name"] = org_name
                                sources["Calendar Name"] = f"JSON-LD organizer.{org_idx}.name"
                            if org_url and "Calendar Link" not in rec:
                                rec["Calendar Link"] = org_url
                                sources["Calendar Link"] = f"JSON-LD organizer.{org_idx}.url"
                        elif org_type == "person":
                            if org_name and "Host Name" not in rec:
                                rec["Host Name"] = org_name
                                sources["Host Name"] = f"JSON-LD organizer.{org_idx}.name"
                            if org_url and "Host Link" not in rec:
                                rec["Host Link"] = org_url
                                sources["Host Link"] = f"JSON-LD organizer.{org_idx}.url"

                    # Location (with sublocality enrichment if available)
                    loc = item.get("location")
                    url_slug = raw_link.rstrip("/").split("/")[-1] if raw_link else ""
                    if url_slug in sublocalities:
                        rec["Location"] = sublocalities[url_slug]
                        sources["Location"] = "event.geo_address_info.sublocality"
                    elif isinstance(loc, dict):
                        rec["Location"] = _clean_str(loc.get("name") or loc.get("address", {}).get("addressLocality"))
                        if rec["Location"]:
                            sources["Location"] = "JSON-LD location"
                    elif isinstance(loc, str):
                        rec["Location"] = _clean_str(loc)
                        if rec["Location"]:
                            sources["Location"] = "JSON-LD location"

                    # Description
                    if item.get("description"):
                        rec["Description"] = _clean_str(item.get("description"))
                        sources["Description"] = "JSON-LD description"

                    # Price & Registration_status
                    reg_status, reg_src = _extract_json_ld_registration_status(item)
                    if reg_status and reg_src:
                        rec["Registration_status"] = reg_status
                        sources["Registration_status"] = reg_src

                    offers = item.get("offers")
                    if isinstance(offers, list) and offers:
                        offers = offers[0]
                    if isinstance(offers, dict) and "price" in offers:
                        price_val = str(offers["price"])
                        curr = offers.get("priceCurrency", "")
                        rec["Price"] = f"{curr} {price_val}".strip() if curr else price_val
                        sources["Price"] = "JSON-LD offers.price"

                    if rec.get("Name") or rec.get("Link"):
                        records.append(rec)
        except Exception:
            continue

    return records


# ---------------------------------------------------------------------------
# Strategy b: Embedded JSON Extraction (__NEXT_DATA__ and similar)
# ---------------------------------------------------------------------------

def _record_identity_key(rec: Dict[str, Any]) -> str:
    """Returns a stable deduplication key for a raw extracted record."""
    link = _strip_tracking_params(_clean_str(rec.get("Link"))).rstrip("/").lower()
    if link:
        link = re.sub(r"^https?://(?:www\.)?lu\.ma/", "https://luma.com/", link)
        return f"link::{link}"
    return _record_meta_key(rec)


def _record_meta_key(rec: Dict[str, Any]) -> str:
    """Returns a fallback metadata key from (Name, Date) so linkless API items merge with DOM/JSON-LD rows."""
    name = _clean_str(rec.get("Name")).lower()
    date = _clean_str(rec.get("Date")).lower()
    if name and date:
        return f"meta::{name}|{date}"
    time = _clean_str(rec.get("Time")).lower()
    return f"meta::{name}|{date}|{time}"


def _merge_one_record(existing: Dict[str, Any], incoming: Dict[str, Any]) -> None:
    """Fills missing fields and metadata on existing record from incoming record."""
    for k, v in incoming.items():
        if k == "__sources__" and isinstance(v, dict):
            ex_src = existing.setdefault("__sources__", {})
            for sk, sv in v.items():
                if sv and sk not in ex_src:
                    ex_src[sk] = sv
        elif k == "__raw_json__" and v is not None:
            raw_list = existing.setdefault("__raw_jsons__", [])
            if "__raw_json__" in existing and existing["__raw_json__"] not in raw_list:
                raw_list.insert(0, existing["__raw_json__"])
            if v not in raw_list:
                raw_list.append(v)
            if "__raw_json__" not in existing:
                existing["__raw_json__"] = v
        elif v and not existing.get(k):
            existing[k] = v


def _merge_record_lists(
    primary: List[Dict[str, Any]],
    secondary: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Merges two lists of raw record dicts by link identity key and (Name, Date) metadata key,
    keeping primary field values when present and filling missing fields from secondary.
    """
    merged: List[Dict[str, Any]] = []
    index_by_key: Dict[str, int] = {}
    index_by_meta: Dict[str, int] = {}

    def _add_or_merge(rec: Dict[str, Any]) -> None:
        key = _record_identity_key(rec)
        meta_key = _record_meta_key(rec)
        target_idx = index_by_key.get(key)
        if target_idx is None and meta_key.startswith("meta::") and "|" in meta_key:
            # Merge linkless API records into existing DOM/JSON-LD records (or vice versa)
            existing_meta_idx = index_by_meta.get(meta_key)
            if existing_meta_idx is not None:
                existing_has_link = bool(_clean_str(merged[existing_meta_idx].get("Link")))
                incoming_has_link = bool(_clean_str(rec.get("Link")))
                if not existing_has_link or not incoming_has_link:
                    target_idx = existing_meta_idx

        if target_idx is not None:
            _merge_one_record(merged[target_idx], rec)
            merged_key = _record_identity_key(merged[target_idx])
            index_by_key.setdefault(merged_key, target_idx)
            return

        new_idx = len(merged)
        copy_rec = dict(rec)
        if isinstance(rec.get("__sources__"), dict):
            copy_rec["__sources__"] = dict(rec["__sources__"])
        merged.append(copy_rec)
        index_by_key[key] = new_idx
        if meta_key not in index_by_meta:
            index_by_meta[meta_key] = new_idx

    for rec in primary:
        _add_or_merge(rec)
    for rec in secondary:
        _add_or_merge(rec)

    return merged


def _extract_embedded_json(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Extracts records from captured XHR/fetch JSON payloads and __NEXT_DATA__."""
    luma_records: List[Dict[str, Any]] = []
    payloads: List[Any] = _iter_captured_api_payloads(soup)

    next_script = soup.find("script", id="__NEXT_DATA__")
    if next_script and next_script.string:
        try:
            payloads.append(json.loads(next_script.string))
        except Exception:
            pass

    if not payloads:
        return []

    # 1. Specifically check Luma events structure across all captured API pages and __NEXT_DATA__
    for payload in payloads:
        for ev_list in _extract_luma_event_lists(payload):
            page_records: List[Dict[str, Any]] = []
            for ev in ev_list:
                rec = _parse_luma_event_entry(ev, base_url)
                if rec:
                    page_records.append(rec)
            if page_records:
                luma_records = _merge_record_lists(luma_records, page_records)

    if luma_records:
        return luma_records

    # 2. Generic scan for arrays of objects with title and url keys across all payloads
    generic_records: List[Dict[str, Any]] = []
    for data in payloads:
        collected_arrays: List[List[Dict[str, Any]]] = []

        def find_candidate_arrays(node: Any, depth: int = 0):
            if depth > 7:
                return
            if isinstance(node, list):
                if len(node) >= 2 and all(isinstance(x, dict) for x in node[:5]):
                    first = node[0]
                    has_title = any(k in first for k in ("name", "title", "headline", "job_title"))
                    has_url = any(k in first for k in ("url", "link", "href", "slug", "path"))
                    if has_title and has_url:
                        collected_arrays.append(node)
                for item in node:
                    find_candidate_arrays(item, depth + 1)
            elif isinstance(node, dict):
                for k, v in node.items():
                    if str(k).lower() in _CALENDAR_LIST_KEYS:
                        continue
                    find_candidate_arrays(v, depth + 1)

        find_candidate_arrays(data)
        for arr in collected_arrays:
            arr_records: List[Dict[str, Any]] = []
            for item in arr:
                sources: Dict[str, str] = {}
                rec: Dict[str, Any] = {"__raw_json__": item, "__sources__": sources}
                name = item.get("title") or item.get("name") or item.get("headline")
                if not name or not isinstance(name, str):
                    continue
                rec["Name"] = _clean_str(name)
                sources["Name"] = "JSON title/name"
                link_val = item.get("url") or item.get("link") or item.get("href") or item.get("slug")
                if link_val:
                    rec["Link"] = urljoin(base_url, str(link_val))
                    sources["Link"] = "JSON url/link/slug"
                if item.get("date") or item.get("created_at") or item.get("start_at"):
                    raw_d = item.get("start_at") or item.get("date") or item.get("created_at")
                    d_str, t_str = _format_iso_datetime(str(raw_d))
                    rec["Date"] = d_str or _clean_str(raw_d)
                    sources["Date"] = "JSON start_at/date"
                    if t_str and "Time" not in rec:
                        rec["Time"] = t_str
                        sources["Time"] = "JSON start_at/date"
                reg_status, reg_src = _extract_generic_json_registration_status(item)
                if reg_status and reg_src:
                    rec["Registration_status"] = reg_status
                    sources["Registration_status"] = reg_src
                arr_records.append(rec)
            if arr_records:
                generic_records = _merge_record_lists(generic_records, arr_records)
                break

    return generic_records


# ---------------------------------------------------------------------------
# Generic Flattened JSON Path Matcher
# ---------------------------------------------------------------------------

def _flatten_json(obj: Any, prefix: str = "", max_depth: int = 6) -> Dict[str, Any]:
    """Flattens a nested JSON dict/list into dotted paths (e.g. 'calendar.name', 'hosts.0.name')."""
    flat: Dict[str, Any] = {}
    if max_depth <= 0 or obj is None:
        return flat

    if isinstance(obj, dict):
        for k, v in obj.items():
            key_str = str(k).strip()
            if not key_str:
                continue
            next_prefix = f"{prefix}.{key_str}" if prefix else key_str
            if isinstance(v, (dict, list)):
                flat.update(_flatten_json(v, next_prefix, max_depth - 1))
            elif v is not None and str(v).strip():
                flat[next_prefix] = v
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            next_prefix = f"{prefix}.{idx}" if prefix else str(idx)
            if isinstance(v, (dict, list)):
                flat.update(_flatten_json(v, next_prefix, max_depth - 1))
            elif v is not None and str(v).strip():
                flat[next_prefix] = v
    return flat


def _tokenize_path(path: str) -> List[str]:
    """Splits a dotted/underscored JSON path into normalized lowercase tokens."""
    raw_tokens = [t for t in re.split(r"[._]+", path.lower()) if t]
    normalized: List[str] = []
    for tok in raw_tokens:
        normalized.append(ENTITY_SINGULAR_MAP.get(tok, tok))
    return normalized


def _score_json_path(path: str, val: Any, col_words: List[str], is_url_col: bool) -> Optional[float]:
    """
    Scores a flattened JSON path against requested column words.
    Prefers paths matching all column words and ending in name/url/link when requested.
    For URL/link columns, accepts only string values starting with 'http' or '/'.
    """
    if not col_words or val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None

    if is_url_col:
        lower_val = val_str.lower()
        if not (lower_val.startswith("http://") or lower_val.startswith("https://") or val_str.startswith("/")):
            return None

    path_tokens = _tokenize_path(path)
    if not path_tokens:
        return None

    token_set = set(path_tokens)
    matched = [w for w in col_words if w in token_set]
    if not matched:
        return None

    score = len(matched) * 20.0
    if len(matched) == len(col_words):
        score += 100.0

    last_col_word = col_words[-1]
    last_path_tok = path_tokens[-1]

    if last_path_tok == "handle" and not any(
        w in col_words for w in ("handle", "linkedin", "twitter", "instagram", "youtube", "tiktok", "social")
    ):
        return None

    if last_col_word == "name" and last_path_tok == "name":
        score += 30.0
    elif last_col_word in ("url", "link", "website"):
        if any(
            t in ("avatar", "image", "social", "cover", "icon", "hero", "thumbnail")
            for t in path_tokens
        ) and not any(
            w in col_words for w in ("avatar", "image", "cover", "social", "photo", "icon", "hero", "thumbnail")
        ):
            return None
        if last_path_tok in ("url", "link", "website", "href"):
            score += 30.0
        elif last_col_word == "website" and "website" not in token_set:
            return None
    elif last_col_word == last_path_tok:
        score += 15.0

    if last_path_tok in ("id", "api") and not any(w in col_words for w in ("id", "api")):
        score -= 15.0

    # Prefer shallower paths and index 0 in lists
    score -= len(path_tokens) * 0.5
    for tok in path_tokens:
        if tok.isdigit():
            score -= int(tok) * 1.5

    return score if score > 0 else None


def _resolve_column_from_json(
    raw_json: Any,
    col_spec: ColumnSpec,
    flat_cache: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Attempts to fill an unresolved ColumnSpec from a record's flattened JSON paths.
    Returns (value, matched_dotted_path) or (None, None).
    """
    if raw_json is None:
        return None, None
    flat = flat_cache if flat_cache is not None else _flatten_json(raw_json)
    if not flat:
        return None, None

    col_words = [
        ENTITY_SINGULAR_MAP.get(w, w)
        for w in re.findall(r"[a-z0-9]+", col_spec.name.lower())
    ]
    if not col_words:
        return None, None

    is_url_col = col_spec.data_type == "url" or col_words[-1] in ("link", "url", "href", "website")

    best_score = -1.0
    best_path: Optional[str] = None
    best_val: Optional[str] = None

    for path, val in flat.items():
        score = _score_json_path(path, val, col_words, is_url_col)
        if score is not None and score > best_score:
            best_score = score
            best_path = path
            best_val = _clean_str(val)

    if best_path and best_val:
        return best_val, best_path
    return None, None


# ---------------------------------------------------------------------------
# Strategy c & d: Repeated Cards and Heading Sections
# ---------------------------------------------------------------------------

def _extract_hacker_news_rows(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Specialized detector for Hacker News (news.ycombinator.com) post structure."""
    records: List[Dict[str, Any]] = []
    athings = soup.find_all("tr", class_="athing")
    for athing in athings:
        titleline = athing.find(class_="titleline")
        if not titleline:
            continue
        link_tag = titleline.find("a", href=True)
        if not link_tag:
            continue

        title = link_tag.get_text(strip=True)
        link = urljoin(base_url, link_tag["href"])
        rec: Dict[str, Any] = {"Name": title, "Link": link}

        # Subtext row is immediate next sibling tr containing class="subtext" or class="subline"
        subtext = athing.find_next_sibling("tr")
        if subtext:
            subline = subtext.find(class_="subtext") or subtext.find(class_="subline") or subtext
            score_tag = subline.find(class_="score")
            if score_tag:
                rec["Points"] = detect_points(score_tag.get_text()) or score_tag.get_text(strip=True)

            user_tag = subline.find(class_="hnuser")
            if user_tag:
                rec["Host"] = user_tag.get_text(strip=True)

            # Comments are in the subtext link with comments/discuss
            links = subline.find_all("a", href=True)
            for lk in links:
                txt = lk.get_text(strip=True).replace("\xa0", " ")
                if "comment" in txt or "discuss" in txt:
                    rec["Comments"] = detect_comments(txt) or ("0" if "discuss" in txt else txt)

        records.append(rec)
    return records


def _extract_repeated_cards(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Extracts records by detecting repeated card groups or timeline sections."""
    records: List[Dict[str, Any]] = []

    # 1. Check for Hacker News
    hn_records = _extract_hacker_news_rows(soup, base_url)
    if hn_records:
        return hn_records

    # 2. Check for Heading Sections (e.g., Luma .timeline-section with date headings)
    # Prefer the accumulated #preserved-timeline-sections container if Playwright created it
    preserved_container = soup.find(id="preserved-timeline-sections")
    search_root = preserved_container if preserved_container is not None else soup
    timeline_sections = search_root.find_all(class_=lambda c: c and "timeline-section" in str(c).lower())
    if timeline_sections:
        for section in timeline_sections:
            date_label = None
            date_title_tag = section.find(class_=lambda c: c and any(k in str(c).lower() for k in ("date-title", "timeline-title")))
            if date_title_tag:
                date_label = " ".join(date_title_tag.stripped_strings)

            cards = section.find_all(class_=lambda c: c and any(k in str(c).lower() for k in ("card-wrapper", "content-card", "event-card")))
            if not cards:
                cards = [
                    a for a in section.find_all("a", href=True)
                    if a.get("aria-label") and not _is_calendar_anchor(a)
                ]

            for card in cards:
                rec = extract_fields_from_dom_node(card, base_url, inherited_date=date_label)
                if rec.get("Link") and "k=c" in rec["Link"]:
                    continue
                if rec.get("Name") or rec.get("Link"):
                    records.append(rec)

        if records:
            return records

    # 3. Repeated card container detection by CSS class frequency
    class_groups: Dict[str, List[Tag]] = {}
    for el in soup.find_all(["div", "article", "section", "li"]):
        classes = el.get("class")
        if not classes or _is_inside_calendar_section(el):
            continue
        # Join classes into a normalized selector
        cls_key = f"{el.name}." + ".".join(classes)
        # Must contain at least one non-calendar link
        anchors = el.find_all("a", href=True)
        if any(not _is_calendar_anchor(a) for a in anchors):
            class_groups.setdefault(cls_key, []).append(el)

    # Find the largest repeated group of cards
    valid_groups = [grp for grp in class_groups.values() if len(grp) >= 2]
    if valid_groups:
        # Choose the group with the most items and reasonable card length
        best_group = max(valid_groups, key=lambda g: len(g))
        # Determine if preceding heading exists
        for node in best_group:
            # Look for heading before this card
            inherited_date = None
            prev = node.find_previous(["h1", "h2", "h3", "h4"])
            if prev:
                prev_text = prev.get_text(strip=True)
                if detect_date(prev_text):
                    inherited_date = prev_text

            rec = extract_fields_from_dom_node(node, base_url, inherited_date=inherited_date)
            if rec.get("Link") and "k=c" in rec["Link"]:
                continue
            if rec.get("Name") or rec.get("Link"):
                records.append(rec)

    return records


# ---------------------------------------------------------------------------
# Section-Targeted Extraction (Generic Heading -> Container -> Cards & Calendars)
# ---------------------------------------------------------------------------

def _find_section_container(
    soup: BeautifulSoup,
    keywords: Sequence[str],
    card_predicate: Optional[Callable[[Tag], bool]] = None,
    max_ancestors: int = 4,
) -> Tuple[Optional[Tag], Optional[Tag]]:
    """
    Finds the heading matching any keyword and returns (heading_tag, section_container).
    Walks up to max_ancestors parents (stopping before body/html) to locate the tightest
    container holding the section's cards.
    """
    lowered_keywords = [k.lower() for k in keywords if k]
    if not lowered_keywords:
        return None, None

    heading_candidates = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
    if not heading_candidates:
        heading_candidates = soup.find_all(
            attrs={"role": "heading"}
        ) or soup.find_all(
            class_=lambda c: c and any(k in str(c).lower() for k in ("section-title", "heading", "title"))
        )

    matched_heading: Optional[Tag] = None
    for kw in lowered_keywords:
        for h in heading_candidates:
            txt = _clean_str(h.get_text(" ", strip=True)).lower()
            if kw in txt:
                matched_heading = h
                break
        if matched_heading is not None:
            break

    if matched_heading is None:
        return None, None

    ancestors: List[Tag] = []
    curr = matched_heading.parent
    for _ in range(max_ancestors):
        if not isinstance(curr, Tag) or curr.name in ("body", "html", "[document]"):
            break
        ancestors.append(curr)
        curr = curr.parent

    if card_predicate is not None:
        for min_count in (2, 1):
            for anc in ancestors:
                matched_links = [a for a in anc.find_all("a", href=True) if card_predicate(a)]
                if len(matched_links) >= min_count:
                    return matched_heading, anc

    for min_count in (2, 1):
        for anc in ancestors:
            if len(anc.find_all("a", href=True)) >= min_count:
                return matched_heading, anc

    return matched_heading, (ancestors[0] if ancestors else matched_heading.parent)


def _extract_card_name_and_description(card: Tag) -> Tuple[str, str]:
    """Builds (Name, Description) from a card's meaningful text lines, excluding 'Follow'."""
    lines: List[str] = []
    for chunk in card.stripped_strings:
        for subline in chunk.splitlines():
            cleaned = _clean_str(subline)
            if not cleaned or cleaned == "\u200b":
                continue
            if cleaned.lower() == "follow":
                continue
            lines.append(cleaned)

    if not lines:
        return "", ""
    name = lines[0]
    description = _clean_str(" ".join(lines[1:])) if len(lines) > 1 else ""
    return name, description


def _extract_section_cards(
    soup: BeautifulSoup,
    base_url: str,
    heading_keywords: Sequence[str],
    link_predicate: Optional[Callable[[Tag], bool]] = None,
    strip_query_key: Optional[str] = None,
    strip_query_val: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Generic section-targeted extractor: locates heading by keyword, scopes to its
    section container, and extracts repeated card records inside that container.
    """
    heading_tag, container = _find_section_container(
        soup, heading_keywords, card_predicate=link_predicate
    )
    heading_text = _clean_str(heading_tag.get_text(" ", strip=True)) if heading_tag else None

    if container is not None:
        all_anchors = container.find_all("a", href=True)
        candidate_anchors = (
            [a for a in all_anchors if link_predicate(a)]
            if link_predicate is not None
            else all_anchors
        )
    else:
        all_anchors = soup.find_all("a", href=True)
        candidate_anchors = (
            [a for a in all_anchors if link_predicate(a)]
            if link_predicate is not None
            else []
        )

    section_diag: Dict[str, Any] = {
        "section_heading_found": heading_tag is not None,
        "section_heading_text": heading_text,
        "candidate_anchors_seen": len(candidate_anchors),
    }

    if container is None:
        return [], section_diag

    records: List[Dict[str, Any]] = []
    if link_predicate is not None:
        for anchor in candidate_anchors:
            name, description = _extract_card_name_and_description(anchor)
            abs_link = urljoin(base_url, anchor["href"].strip())
            if strip_query_key:
                abs_link = _strip_query_param(abs_link, strip_query_key, strip_query_val)
            rec: Dict[str, Any] = {"__sources__": {}}
            if name:
                rec["Name"] = name
                rec["Calendar Name"] = name
                rec["__sources__"]["Name"] = "calendar card heading"
                rec["__sources__"]["Calendar Name"] = "calendar card heading"
            if description:
                rec["Description"] = description
                rec["__sources__"]["Description"] = "calendar card description"
            if abs_link:
                rec["Link"] = abs_link
                rec["Calendar Link"] = abs_link
                rec["__sources__"]["Link"] = "calendar card anchor href"
                rec["__sources__"]["Calendar Link"] = "calendar card anchor href"
            if rec.get("Name") or rec.get("Link"):
                records.append(rec)
        return records, section_diag

    # Generic repeated-card mode within the scoped section container
    class_groups: Dict[str, List[Tag]] = {}
    for el in container.find_all(["div", "article", "li", "a"]):
        if el.name == "a" and not el.get("href"):
            continue
        classes = el.get("class")
        cls_key = f"{el.name}." + ".".join(classes) if classes else el.name
        if el.name == "a" or el.find("a", href=True):
            class_groups.setdefault(cls_key, []).append(el)

    valid_groups = [grp for grp in class_groups.values() if len(grp) >= 2]
    cards = max(valid_groups, key=len) if valid_groups else candidate_anchors
    for card in cards:
        if card.name == "a":
            name, description = _extract_card_name_and_description(card)
            rec = {"Link": urljoin(base_url, card["href"].strip())}
            if name:
                rec["Name"] = name
            if description:
                rec["Description"] = description
        else:
            rec = extract_fields_from_dom_node(card, base_url)
        if rec.get("Name") or rec.get("Link"):
            records.append(rec)

    return records, section_diag


def _extract_calendar_cards(
    soup: BeautifulSoup,
    base_url: str,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts calendar cards from a Calendars heading section (e.g., 'Popular Calendars').
    Collects anchors whose href contains '?k=c', builds Name (excluding 'Follow'),
    Description, and absolute Link with '?k=c' stripped.
    """
    records, section_diag = _extract_section_cards(
        soup=soup,
        base_url=base_url,
        heading_keywords=("calendars", "calendar"),
        link_predicate=_is_calendar_anchor,
        strip_query_key="k",
        strip_query_val="c",
    )
    if diagnostics is not None:
        diagnostics.update(section_diag)
    return records


def _clean_calendar_link(url: str) -> str:
    cleaned = _strip_query_param(url.strip(), "k", "c")
    if len(cleaned) > 10:
        cleaned = cleaned.rstrip("/")
    return cleaned


def _extract_anchor_calendar_name(anchor: Tag) -> str:
    """Extracts a clean calendar display name from a calendar anchor or its card wrapper."""
    heading_el = anchor.find(["h1", "h2", "h3", "h4", "h5", "h6"])
    if heading_el:
        txt = _clean_str(heading_el.get_text(" ", strip=True))
        if txt and txt.lower() != "follow":
            return txt

    name, _ = _extract_card_name_and_description(anchor)
    if name:
        return name

    for attr in ("aria-label", "title"):
        val = _clean_str(anchor.get(attr))
        if val and val.lower() != "follow":
            return val

    img = anchor.find("img", alt=True)
    if img:
        alt = _clean_str(img.get("alt"))
        if alt:
            return alt

    return ""


def _extract_calendars_from_json_payloads(
    soup: BeautifulSoup,
    base_url: str,
) -> List[Dict[str, str]]:
    """Scans __CAPTURED_API_DATA__ and __NEXT_DATA__ for calendar collections (e.g. featured_calendars)."""
    payloads: List[Any] = _iter_captured_api_payloads(soup)
    next_script = soup.find("script", id="__NEXT_DATA__")
    if next_script and next_script.string:
        try:
            payloads.append(json.loads(next_script.string))
        except Exception:
            pass

    if not payloads:
        return []

    results: List[Dict[str, str]] = []

    def _scan(node: Any, depth: int = 0) -> None:
        if depth > 8:
            return
        if isinstance(node, dict):
            for key, val in node.items():
                if str(key).lower() in _CALENDAR_LIST_KEYS and isinstance(val, list):
                    for item in val:
                        if not isinstance(item, dict):
                            continue
                        cal = item.get("calendar") if isinstance(item.get("calendar"), dict) else item
                        if cal.get("is_personal") is True:
                            continue
                        name = _clean_str(
                            cal.get("name") or cal.get("calender_name") or cal.get("title")
                        )
                        raw_ref = _clean_str(
                            cal.get("url")
                            or cal.get("calender_link")
                            or cal.get("link")
                            or cal.get("href")
                            or cal.get("slug")
                        )
                        if not name or not raw_ref or name.lower() == "personal":
                            continue
                        if raw_ref.startswith(("http://", "https://")):
                            abs_link = raw_ref
                        elif "/" not in raw_ref:
                            abs_link = urljoin(base_url, f"/{raw_ref}")
                        else:
                            abs_link = urljoin(base_url, raw_ref)
                        results.append(
                            {
                                "calender_name": name,
                                "calender_link": _clean_calendar_link(abs_link),
                            }
                        )
                else:
                    _scan(val, depth + 1)
        elif isinstance(node, list):
            for child in node:
                _scan(child, depth + 1)

    for payload in payloads:
        _scan(payload)

    return results


def extract_calendars_from_html(html_content: str, source_url: str) -> List[Dict[str, str]]:
    """
    Inspects a scraped page for calendars across:
      1. Dedicated Calendars DOM sections ('Popular Calendars', '.calendars-section', etc.)
      2. Luma calendar anchor links ('?k=c')
      3. Embedded/captured JSON calendar lists ('featured_calendars', 'calendars', etc.)
    Returns a deduplicated list of `{'calender_name': ..., 'calender_link': ...}` dicts.
    """
    if not html_content:
        return []

    soup = make_soup(html_content)
    candidates: List[Dict[str, str]] = []

    # 1. Existing section-targeted DOM calendar cards
    for rec in _extract_calendar_cards(soup, source_url):
        name = _clean_str(rec.get("Calendar Name") or rec.get("Name"))
        link = _clean_str(rec.get("Calendar Link") or rec.get("Link"))
        if name and link:
            candidates.append({"calender_name": name, "calender_link": _clean_calendar_link(link)})

    # 2. Standalone '?k=c' calendar anchors or anchors inside dedicated calendar containers
    for anchor in soup.find_all("a", href=True):
        if not (_is_calendar_anchor(anchor) or _is_inside_calendar_section(anchor)):
            continue
        href = (anchor.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:")):
            continue
        name = _extract_anchor_calendar_name(anchor)
        abs_link = _clean_calendar_link(urljoin(source_url, href))
        if name and abs_link:
            candidates.append({"calender_name": name, "calender_link": abs_link})

    # 3. Dedicated heading section named "Popular Calendars" / "Calendars" on non-Luma pages
    heading_tag, container = _find_section_container(
        soup,
        keywords=("popular calendars", "featured calendars", "event calendars", "calendars"),
    )
    if heading_tag is not None and container is not None:
        heading_txt = _clean_str(heading_tag.get_text(" ", strip=True)).lower()
        if len(heading_txt) <= 50 and re.search(r"\bcalendars\b", heading_txt):
            for anchor in container.find_all("a", href=True):
                href = (anchor.get("href") or "").strip()
                if not href or href.startswith(("#", "javascript:")):
                    continue
                if anchor.find_parent(["nav", "footer"]):
                    continue
                if any(
                    any(k in " ".join(p.get("class") or []).lower() for k in ("timeline-section", "event-card"))
                    for p in anchor.parents
                    if isinstance(p, Tag)
                ):
                    continue
                if re.search(r"/(?:e|event)/", href, re.IGNORECASE):
                    continue
                name = _extract_anchor_calendar_name(anchor)
                if not name or name.lower() in ("view all", "see all", "see more", "show more", "discover"):
                    continue
                abs_link = _clean_calendar_link(urljoin(source_url, href))
                if abs_link:
                    candidates.append({"calender_name": name, "calender_link": abs_link})

    # 4. Embedded JSON / captured XHR calendar lists
    candidates.extend(_extract_calendars_from_json_payloads(soup, source_url))

    # Deduplicate preserving order (keeping first non-empty name per normalized calendar URL)
    unique: List[Dict[str, str]] = []
    seen_keys: set[str] = set()
    for item in candidates:
        name = _clean_str(item.get("calender_name"))
        link = _clean_calendar_link(item.get("calender_link") or "")
        if not name or not link:
            continue
        norm_key = re.sub(r"^https?://(?:www\.)?lu\.ma/", "https://luma.com/", link.lower())
        if norm_key in seen_keys:
            continue
        seen_keys.add(norm_key)
        unique.append({"calender_name": name, "calender_link": link})

    return unique


# ---------------------------------------------------------------------------
# Strategy e: Label Rule Extraction ("Label: Value" and List Sections)
# ---------------------------------------------------------------------------

def _extract_label_rules(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Extracts records using 'Label: value' lines and definition lists."""
    records: List[Dict[str, Any]] = []
    # Search for blocks containing multiple 'Label: value' patterns
    for container in soup.find_all(["div", "section", "article"]):
        text = container.get_text()
        pairs = re.findall(r"([A-Za-z\s]{3,20}):\s*([^\n\r]+)", text)
        if len(pairs) >= 3:
            rec: Dict[str, Any] = {}
            for label, val in pairs:
                rec[label.strip()] = val.strip()
            first_link = container.find("a", href=True)
            if first_link:
                rec["Link"] = urljoin(base_url, first_link["href"])
            records.append(rec)
            break
    return records


# ---------------------------------------------------------------------------
# Strategy f: HTML Table Extraction
# ---------------------------------------------------------------------------

def _extract_tables(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    """Extracts records from <table> elements where rows become records."""
    records: List[Dict[str, Any]] = []
    tables = soup.find_all("table")
    for table in tables:
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue

        # Extract headers from first row
        headers: List[str] = []
        first_row_cells = rows[0].find_all(["th", "td"])
        for cell in first_row_cells:
            headers.append(cell.get_text(strip=True) or f"Col_{len(headers)+1}")

        # Extract subsequent rows
        for r in rows[1:]:
            cells = r.find_all("td")
            if not cells:
                continue
            rec: Dict[str, Any] = {}
            for i, cell in enumerate(cells):
                col_name = headers[i] if i < len(headers) else f"Col_{i+1}"
                link = cell.find("a", href=True)
                if link and "Link" not in rec:
                    rec["Link"] = urljoin(base_url, link["href"])

                if col_name.lower() == "link" and link:
                    rec["Link"] = urljoin(base_url, link["href"])
                else:
                    rec[col_name] = cell.get_text(strip=True)

            if any(rec.values()):
                records.append(rec)

        if records:
            break

    return records


# ---------------------------------------------------------------------------
# Main Orchestrator: Multi-Strategy Execution & Mapping
# ---------------------------------------------------------------------------

def _is_login_or_block_page(html: str) -> Tuple[bool, str]:
    """Detects if page content indicates a CAPTCHA, bot block, or login wall."""
    lower = html.lower()
    if any(k in lower for k in ("challenge-running", "cf-browser-verification", "turnstile", "captcha", "datadome", "perimeterx")):
        return True, "Cloudflare / Bot Challenge Page"
    if any(k in lower for k in ("access denied", "403 forbidden", "just a moment...")):
        return True, "Access Denied / 403 Forbidden"
    if "<input type=\"password\"" in lower or ("sign in" in lower and "log in" in lower and len(lower) < 2000):
        return True, "Authentication / Login Wall"
    return False, ""


def extract_rows_from_text(
    html_content: str,
    source_url: str,
    plan: ExtractionPlan,
    manual_selectors: Optional[Dict[str, str]] = None,
) -> Tuple[List[Row], str, Dict[str, Any]]:
    """
    Extracts structured rows matching the plan by trying extraction strategies in order.
    
    Strategies tried in sequence:
      1. JSON-LD (<script type="application/ld+json">)
      2. Embedded JSON (__NEXT_DATA__)
      3. Repeated DOM Cards & Heading Sections
      4. Label Rules
      5. HTML Tables
      
    Args:
        html_content: Raw rendered HTML of the web page.
        source_url: The URL being processed.
        plan: Planned schema columns and types.
        manual_selectors: Optional dictionary mapping column names to CSS selectors.
        
    Returns:
        Tuple[List[Row], str, Dict[str, Any]]: (Extracted rows, Strategy used, Diagnostics dict).
    """
    soup = make_soup(html_content)
    target_section = getattr(plan, "target_section", None)

    raw_records: List[Dict[str, Any]] = []
    strategy_used = "None"
    section_diag: Dict[str, Any] = {}

    if target_section == "calendars":
        strategies_tried = ["Section-Targeted Calendars (_extract_calendar_cards)"]
        raw_records = _extract_calendar_cards(soup, source_url, diagnostics=section_diag)
        if raw_records:
            strategy_used = "Section-Targeted Calendars (_extract_calendar_cards)"
    elif target_section:
        strategies_tried = [f"Section-Targeted Cards ({target_section})"]
        raw_records, section_diag = _extract_section_cards(
            soup, source_url, heading_keywords=(target_section,)
        )
        if raw_records:
            strategy_used = f"Section-Targeted Cards ({target_section})"
    else:
        strategies_tried = [
            "JSON-LD (<script type='application/ld+json'>)",
            "Embedded JSON (__CAPTURED_API_DATA__ & __NEXT_DATA__)",
            "Repeated DOM Cards & Heading Sections",
            "Label Rules",
            "HTML Tables",
        ]

        # Strategy 1 & 2: Collect both JSON-LD and Embedded/Captured API JSON so a
        # partial 20-item SSR JSON-LD block never masks paginated API records.
        json_ld_records = _extract_json_ld(soup, source_url)
        embedded_records = _extract_embedded_json(soup, source_url)

        if embedded_records and json_ld_records:
            if len(embedded_records) >= len(json_ld_records):
                raw_records = _merge_record_lists(embedded_records, json_ld_records)
                strategy_used = "Embedded JSON (Captured API & __NEXT_DATA__) + JSON-LD"
            else:
                raw_records = _merge_record_lists(json_ld_records, embedded_records)
                strategy_used = "JSON-LD + Embedded JSON"
        elif json_ld_records:
            raw_records = json_ld_records
            strategy_used = "JSON-LD (<script type='application/ld+json'>)"
        elif embedded_records:
            raw_records = embedded_records
            strategy_used = "Embedded JSON (Captured API & __NEXT_DATA__)"

        # Also check accumulated DOM timeline cards if present (captures any scrolled
        # DOM items that were not part of the JSON-LD or JSON API responses).
        has_timeline_dom = bool(
            soup.find(id="preserved-timeline-sections")
            or soup.find(class_=lambda c: c and "timeline-section" in str(c).lower())
        )
        if not raw_records or has_timeline_dom:
            dom_records = _extract_repeated_cards(soup, source_url)
            if not raw_records and dom_records:
                raw_records = dom_records
                strategy_used = "Repeated Cards & Heading Sections"
            elif dom_records and len(dom_records) > len(raw_records):
                raw_records = _merge_record_lists(raw_records, dom_records)
                strategy_used = f"{strategy_used} + Scrolled DOM Cards"

        # Strategy 5: Label Rules
        if not raw_records:
            raw_records = _extract_label_rules(soup, source_url)
            if raw_records:
                strategy_used = "Label Rules"

        # Strategy 6: HTML Tables
        if not raw_records:
            raw_records = _extract_tables(soup, source_url)
            if raw_records:
                strategy_used = "HTML Tables"

    # Diagnostics if no records were found
    is_blocked, block_reason = _is_login_or_block_page(html_content)
    diagnostics: Dict[str, Any] = {
        "text_length": len(soup.get_text().strip()),
        "is_block_or_login": is_blocked,
        "block_reason": block_reason,
        "strategies_tried": strategies_tried,
    }
    if target_section:
        diagnostics["target_section"] = target_section
        diagnostics.update(section_diag)

    if not raw_records:
        logger.warning(f"No records extracted from {source_url}. Diagnostics: {diagnostics}")
        return [], "No matching records found", diagnostics

    # Apply manual CSS selectors if specified by user
    if manual_selectors:
        for col_name, selector in manual_selectors.items():
            if not selector or not selector.strip():
                continue
            matched_nodes = soup.select(selector.strip())
            for idx, raw_rec in enumerate(raw_records):
                if idx < len(matched_nodes):
                    raw_rec[col_name] = matched_nodes[idx].get_text(strip=True)
                    raw_rec.setdefault("__sources__", {})[col_name] = f"manual CSS ({selector.strip()})"

    # Determine primary item link column for deduplication (e.g. 'Link' or 'Registration Link')
    dedup_link_col = "Link"
    for c in plan.columns:
        if c.name == "Link" or c.canonical_role == "Link":
            dedup_link_col = c.name
            break

    # Normalize extracted records against planned columns and track per-column sources
    final_rows: List[Row] = []
    seen_links: Set[str] = set()
    duplicate_count = 0
    column_sources: Dict[str, str] = {}

    for item in raw_records:
        normalized_data: Dict[str, Any] = {}
        item_sources = item.get("__sources__") if isinstance(item.get("__sources__"), dict) else {}
        raw_jsons = item.get("__raw_jsons__") if isinstance(item.get("__raw_jsons__"), list) else []
        if not raw_jsons and item.get("__raw_json__") is not None:
            raw_jsons = [item.get("__raw_json__")]
        flat_caches: List[Dict[str, Any]] = []

        for col_spec in plan.columns:
            col_name = col_spec.name
            if col_name == "Source Website":
                normalized_data["Source Website"] = source_url
                column_sources.setdefault("Source Website", "input URL")
                continue

            val: Any = None
            matched_source: Optional[str] = None

            # 1. Exact key match on built-in / manual record dict
            if col_name in item and item[col_name] is not None and str(item[col_name]).strip():
                val = item[col_name]
                matched_source = item_sources.get(col_name) or strategy_used

            # 2. Case-insensitive key match
            if val is None:
                for k, v in item.items():
                    if k.startswith("__"):
                        continue
                    if k.lower() == col_name.lower() and v is not None and str(v).strip():
                        val = v
                        matched_source = item_sources.get(k) or strategy_used
                        break

            # 3. Canonical role lookup (e.g. 'Event Name' -> 'Name', 'Registration Link' -> 'Link')
            if val is None:
                role = col_spec.canonical_role or match_synonym(col_name)
                if role and role in item and item[role] is not None and str(item[role]).strip():
                    val = item[role]
                    matched_source = item_sources.get(role) or strategy_used

            # 4. Generic flattened JSON path scoring across any JSON-based record
            # (Skip for Registration_status, which uses dedicated prioritized status/price rules)
            is_reg_status_col = (
                col_spec.canonical_role == "Registration_status"
                or col_name == "Registration_status"
            )
            if val is None and raw_jsons and not is_reg_status_col:
                if not flat_caches:
                    flat_caches = [_flatten_json(rj) for rj in raw_jsons]
                for rj, fc in zip(raw_jsons, flat_caches):
                    json_val, json_path = _resolve_column_from_json(rj, col_spec, flat_cache=fc)
                    if json_val is not None and json_path:
                        val = json_val
                        matched_source = json_path
                        break

            if val is not None and str(val).strip():
                normalized_data[col_name] = str(val).strip()
                if matched_source and col_name not in column_sources:
                    column_sources[col_name] = matched_source
            else:
                normalized_data[col_name] = "Not found"

        if item.get("__geo_city__"):
            normalized_data["__geo_city__"] = str(item["__geo_city__"]).strip()

        link_val = normalized_data.get(dedup_link_col, "")
        if link_val and link_val != "Not found":
            link_val = _strip_tracking_params(link_val)
            if len(link_val) > 10:
                link_val = link_val.rstrip("/")
            normalized_data[dedup_link_col] = link_val
            dedup_key = re.sub(r"^https?://(?:www\.)?lu\.ma/", "https://luma.com/", link_val.lower())
            if dedup_key in seen_links:
                duplicate_count += 1
                continue
            seen_links.add(dedup_key)

        final_rows.append(Row(data=normalized_data, source_url=source_url))

    # Finalize column_sources for any column that stayed "Not found" across all rows
    for col_spec in plan.columns:
        if col_spec.name not in column_sources:
            column_sources[col_spec.name] = "Not found"
            logger.warning(f"No source found for column '{col_spec.name}' on {source_url}.")

    source_summary = ", ".join(f"{col} <- {src}" for col, src in column_sources.items())
    logger.info(f"Column sources for {source_url}: {source_summary}")
    logger.info(
        f"Extracted {len(final_rows)} rows from {source_url} using strategy: '{strategy_used}' "
        f"({duplicate_count} duplicates removed)."
    )
    diagnostics["duplicate_count"] = duplicate_count
    diagnostics["column_sources"] = column_sources
    return final_rows, strategy_used, diagnostics
