"""Data-Extractor orchestration service: extracts listing events and batch-inserts into PostgreSQL."""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from extractor_app.data_extractor.classifier import classify_site
from extractor_app.data_extractor.date_utils import (
    standardize_row_dates,
    standardize_row_hosts,
    standardize_row_times,
)
from extractor_app.data_extractor.extractor import extract_calendars_from_html, extract_rows_from_text
from extractor_app.data_extractor.fetcher import fetch_pages_batch
from extractor_app.data_extractor.instruction_parser import build_unified_event_plan
from extractor_app.data_extractor.region_utils import (
    infer_region_from_instruction,
    infer_region_from_url,
    normalize_region_name,
    resolve_event_region,
)
from extractor_app.data_extractor.schemas import ExtractionPlan, Result, Row, SiteInfo
from extractor_app.data_extractor.synonyms import TOPIC_KEYWORDS
from extractor_app.data_extractor.url_handler import clean_url, explain_invalid_urls, process_url_input
from extractor_app.db.repository import (
    _is_incomplete_event_information,
    get_events_by_ids,
    insert_calenders_batch,
    insert_events_batch,
    list_calenders,
)
from extractor_app.utils.logger import logger


def _clean_nullable(val: Any) -> Optional[str]:
    if val is None:
        return None
    text = str(val).strip()
    if not text or text.lower() in ("not found", "none", "null"):
        return None
    return text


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


def _strip_tracking_params(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if not parsed.query:
        return (url or "").strip()
    filtered = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_QUERY_PARAMS
    ]
    return urlunparse(parsed._replace(query=urlencode(filtered)))


def _canonical_event_link_key(url: str) -> str:
    cleaned = _strip_tracking_params(url).rstrip("/")
    cleaned = re.sub(r"^http://", "https://", cleaned, flags=re.IGNORECASE)
    return re.sub(
        r"^https://(?:www\.)?lu\.ma/",
        "https://luma.com/",
        cleaned.lower(),
    )


def deduplicate_rows_by_link(rows: List[Row], link_column: str = "Registration Link") -> Tuple[List[Row], int]:
    """Deduplicates extracted Row objects based on their primary item link."""
    unique_rows: List[Row] = []
    seen_links: set[str] = set()
    dup_count = 0

    for row in rows:
        link_val = _clean_nullable(row.data.get(link_column)) or _clean_nullable(row.data.get("Link"))
        if link_val:
            normalized = _canonical_event_link_key(link_val)
            if normalized in seen_links:
                dup_count += 1
                continue
            seen_links.add(normalized)
        unique_rows.append(row)

    return unique_rows, dup_count


def _select_item_name_column(plan: ExtractionPlan) -> Optional[str]:
    for col in plan.columns:
        if col.canonical_role == "Name" or col.name == "Name":
            return col.name
    for col in plan.columns:
        if col.data_type == "string" and col.name != "Source Website":
            return col.name
    return None


def filter_rows_by_topic(rows: List[Row], plan: ExtractionPlan) -> Tuple[List[Row], int]:
    """Filters rows by topic keyword when instruction specifies a recognized topic."""
    if not rows or not plan.topic or plan.topic not in TOPIC_KEYWORDS:
        return rows, 0

    keywords = TOPIC_KEYWORDS[plan.topic]
    name_col = _select_item_name_column(plan)
    if not name_col or not keywords:
        return rows, 0

    pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(kw) for kw in keywords) + r")\b",
        re.IGNORECASE,
    )
    kept = [r for r in rows if pattern.search(str(r.data.get(name_col, "")))]
    removed = len(rows) - len(kept)
    logger.info(f"Topic filter '{plan.topic}' on '{name_col}': kept {len(kept)}/{len(rows)} ({removed} removed).")
    return kept, removed


def map_row_to_db_record(
    row: Row,
    plan: ExtractionPlan,
    default_region: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """
    Maps a normalized Data-Extractor `Row` into the exact `events` PostgreSQL table columns.
    `event_information` is intentionally set to None (NULL initially).
    """
    by_role: Dict[str, str] = {}
    by_lower: Dict[str, str] = {}

    for col in plan.columns:
        val = _clean_nullable(row.data.get(col.name))
        if val is None:
            continue
        by_lower.setdefault(col.name.lower(), val)
        if col.canonical_role:
            by_role.setdefault(col.canonical_role, val)

    for k, v in row.data.items():
        cleaned = _clean_nullable(v)
        if cleaned is not None:
            by_lower.setdefault(k.lower(), cleaned)

    reg_link = (
        by_role.get("Link")
        or by_lower.get("registration link")
        or by_lower.get("link")
    )
    if reg_link:
        reg_link = _strip_tracking_params(reg_link)
        if reg_link.endswith("/") and len(reg_link) > 10:
            reg_link = reg_link.rstrip("/")

    location_val = by_role.get("Location") or by_lower.get("location")
    source_website = by_role.get("Source Website") or _clean_nullable(row.source_url)
    extracted_region = by_role.get("Region") or by_lower.get("region")
    geo_city = _clean_nullable(row.data.get("__geo_city__"))
    region_val = (
        normalize_region_name(extracted_region)
        or infer_region_from_url(source_website)
        or normalize_region_name(default_region)
        or resolve_event_region(
            source_url=source_website,
            location=geo_city or location_val,
        )
    )

    return {
        "event_date": by_role.get("Date") or by_lower.get("date") or by_lower.get("event_date"),
        "event_time": by_role.get("Time") or by_lower.get("time") or by_lower.get("event_time"),
        "event_name": by_role.get("Name") or by_lower.get("event name") or by_lower.get("event_name") or by_lower.get("name"),
        "host_name": by_role.get("Host") or by_role.get("Host Name") or by_lower.get("host_name") or by_lower.get("host"),
        "host_link": by_role.get("Host Link") or by_lower.get("host link") or by_lower.get("host_link"),
        "registration_status": (
            by_role.get("Registration_status")
            or by_lower.get("registration_status")
            or by_lower.get("registration status")
        ),
        "location": location_val,
        "region": region_val,
        "registration_link": reg_link,
        "source_website": source_website,
        "event_information": None,
    }


def _normalize_extracted_rows(rows: List[Row], plan: ExtractionPlan) -> None:
    """Standardizes Date, Time, and Host fields across extracted Row objects in place."""
    for c in plan.columns:
        if c.data_type == "date" or "date" in c.name.lower():
            standardize_row_dates(rows, date_column=c.name)
        elif c.data_type == "time" or "time" in c.name.lower():
            standardize_row_times(rows, time_column=c.name)
        elif c.data_type != "url" and "host" in c.name.lower() and "link" not in c.name.lower():
            standardize_row_hosts(rows, host_column=c.name)


def _primary_link_column(plan: ExtractionPlan) -> str:
    for c in plan.columns:
        if c.canonical_role == "Link" or c.name == "Link":
            return c.name
    return "Registration Link"


def _merge_unique_ids(first: List[int], second: List[int]) -> List[int]:
    merged: List[int] = []
    seen: set[int] = set()
    for item in (*first, *second):
        val = int(item)
        if val not in seen:
            seen.add(val)
            merged.append(val)
    return merged


def _merge_enrichment_targets(
    first: List[Dict[str, Any]],
    second: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    seen: set[int] = set()
    for target in (*first, *second):
        tid = int(target["id"])
        if tid not in seen:
            seen.add(tid)
            merged.append(target)
    return merged


def _parse_fetch_metadata(html: str) -> Dict[str, Any]:
    """Extracts Playwright audit metadata embedded by `fetcher.py` if present."""
    if not html:
        return {}
    match = re.search(
        r'<script[^>]*id=["\']__FETCH_METADATA__["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return {}
    raw = match.group(1).strip().replace("<\\/", "</")
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _empty_calendar_events_summary(
    checked_count: int = 0,
    unreachable_count: int = 0,
    empty_count: int = 0,
    calendar_results: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    return {
        "checked_count": checked_count,
        "unreachable_count": unreachable_count,
        "empty_count": empty_count,
        "extracted_count": 0,
        "inserted_count": 0,
        "updated_count": 0,
        "duplicate_count": 0,
        "failed_count": 0,
        "inserted_ids": [],
        "updated_ids": [],
        "existing_incomplete_ids": [],
        "matched_ids": [],
        "enrichment_targets": [],
        "failed_events": [],
        "calendar_results": calendar_results or [],
        "summary_report": "",
    }


def format_calendar_summary_report(calendar_results: List[Dict[str, Any]]) -> str:
    """Formats a human-readable per-calendar Extraction Summary Report."""
    if not calendar_results:
        return "No calendar URLs processed."

    lines = ["=== Calendar Extraction Summary Report ==="]
    tot_detected = 0
    tot_inserted = 0
    tot_updated = 0
    tot_dups = 0
    tot_failed = 0

    for item in calendar_results:
        url = item.get("url", "")
        status = item.get("status", "unknown")
        detected = int(item.get("detected_on_page", item.get("rows_found", 0)) or 0)
        inserted = int(item.get("inserted_count", 0) or 0)
        updated = int(item.get("updated_count", 0) or 0)
        dups = int(item.get("duplicate_count", 0) or 0)
        failed_list = item.get("failed_events") or []
        failed_cnt = int(item.get("failed_count", len(failed_list)) or 0)

        tot_detected += detected
        tot_inserted += inserted
        tot_updated += updated
        tot_dups += dups
        tot_failed += failed_cnt

        tabs = item.get("available_tabs") or []
        active_tab = item.get("active_tab")
        checked_past = item.get("checked_past_tab")
        tab_note = ""
        if tabs:
            tab_note = f" | tabs={tabs}, active={active_tab!r}"
            if checked_past:
                tab_note += " (checked Past)"
        has_more = item.get("pagination_has_more")
        pag_note = f" | has_more={has_more}" if has_more is not None else ""

        lines.append(
            f"- {url} [{status}]: detected={detected}, inserted={inserted}, "
            f"updated={updated}, skipped_duplicates={dups}, failed={failed_cnt}{tab_note}{pag_note}"
        )
        if item.get("error") and not failed_list:
            lines.append(f"    error: {item['error']}")
        for ferr in failed_list:
            ev_name = ferr.get("event_name") or ferr.get("name") or "(unknown)"
            ev_url = ferr.get("registration_link") or ferr.get("url") or url
            ev_err = ferr.get("error") or ferr.get("reason") or "unknown error"
            lines.append(f"    FAILED [{ev_name}] {ev_url} -> {ev_err}")

    lines.append(
        f"TOTAL ({len(calendar_results)} calendar(s)): detected={tot_detected}, "
        f"inserted={tot_inserted}, updated={tot_updated}, skipped_duplicates={tot_dups}, failed={tot_failed}"
    )
    return "\n".join(lines)


def finalize_calendar_summary_after_enrichment(
    calendar_results: List[Dict[str, Any]],
    enrich_summary: Dict[str, Any] | None = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Reconciles per-calendar `updated_count` (existing rows whose missing `event_information`
    was backfilled during enrichment), pure `duplicate_count`, and per-event `failed_events`
    (combining parse/DB failures + detail-page scraping failures).
    """
    if not calendar_results:
        return [], "No calendar URLs processed."

    enrich_summary = enrich_summary or {}
    failures = enrich_summary.get("failures") or []

    all_backfill_ids: List[int] = []
    for item in calendar_results:
        all_backfill_ids.extend(int(x) for x in (item.get("pending_backfill_ids") or []))

    completed_backfill_ids: set[int] = set()
    if all_backfill_ids:
        rows_after = get_events_by_ids(list(dict.fromkeys(all_backfill_ids)))
        for row in rows_after:
            if not _is_incomplete_event_information(row.get("event_information")):
                completed_backfill_ids.add(int(row["id"]))

    failure_by_url_key: Dict[str, Dict[str, str]] = {}
    for fail in failures:
        f_url = str(fail.get("url") or "").strip()
        f_key = _canonical_event_link_key(f_url)
        if f_key:
            failure_by_url_key[f_key] = {
                "event_name": str(fail.get("name") or f_url),
                "registration_link": f_url,
                "reason": "detail_enrichment_failed",
                "error": str(fail.get("error") or "detail scrape failed"),
            }

    finalized: List[Dict[str, Any]] = []
    for item in calendar_results:
        copy_item = {
            k: v
            for k, v in item.items()
            if k not in ("pending_backfill_ids", "enrichment_target_ids", "target_url_by_id")
        }
        backfill_ids = [int(x) for x in (item.get("pending_backfill_ids") or [])]
        inline_updated = int(copy_item.get("updated_count", 0) or 0)
        enriched_existing = sum(1 for rid in backfill_ids if rid in completed_backfill_ids)
        total_updated = inline_updated + enriched_existing
        raw_dups = int(copy_item.get("duplicate_count", 0) or 0)
        copy_item["updated_count"] = total_updated
        copy_item["duplicate_count"] = max(0, raw_dups - total_updated)

        existing_failures = list(copy_item.get("failed_events") or [])
        seen_fail_keys = {
            (_canonical_event_link_key(str(fe.get("registration_link") or fe.get("url") or "")), str(fe.get("error") or ""))
            for fe in existing_failures
        }
        for target_url in (item.get("target_url_by_id") or {}).values():
            t_key = _canonical_event_link_key(str(target_url))
            matched_fail = failure_by_url_key.get(t_key)
            if matched_fail:
                sig = (t_key, matched_fail["error"])
                if sig not in seen_fail_keys:
                    seen_fail_keys.add(sig)
                    existing_failures.append(matched_fail)

        copy_item["failed_events"] = existing_failures
        copy_item["failed_count"] = len(existing_failures)
        finalized.append(copy_item)

    report = format_calendar_summary_report(finalized)
    logger.info("\n%s", report)
    return finalized, report


def extract_events_from_stored_calendars(
    instruction: str = "Popular events",
    skip_urls: Optional[set[str]] = None,
    default_region: Optional[str] = None,
    progress_callback: Optional[Callable[[str, float, Optional[Dict[str, Any]]], None]] = None,
    include_past_tabs: bool = False,
) -> Dict[str, Any]:
    """
    1. Queries the `calenders` table for stored `calender_link` URLs (skips if empty).
    2. Scrapes each calendar URL gracefully (never failing the pipeline on unreachable/empty pages).
    3. Upserts extracted events per calendar into `events` (backfilling missing `event_information`
       targets, preserving exact per-URL counts, and logging every failure/skip reason).
    """
    def emit(msg: str, pct: float, payload: Optional[Dict[str, Any]] = None) -> None:
        if progress_callback:
            progress_callback(msg, pct, payload)

    stored_calenders = list_calenders(limit=500)
    if not stored_calenders:
        logger.info("No stored URLs found in `calenders` table; skipping calendar event check.")
        return _empty_calendar_events_summary()

    skip_keys = {_canonical_event_link_key(u) for u in (skip_urls or set()) if u}
    cal_urls: List[str] = []
    seen_cal_keys: set[str] = set()
    for row in stored_calenders:
        cleaned = clean_url(str(row.get("calender_link") or ""))
        if not cleaned:
            continue
        key = _canonical_event_link_key(cleaned)
        if key in skip_keys or key in seen_cal_keys:
            continue
        seen_cal_keys.add(key)
        cal_urls.append(cleaned)

    if not cal_urls:
        return _empty_calendar_events_summary()

    emit(f"Checking {len(cal_urls)} stored calendar URL(s) for events...", 0.88)
    try:
        fetched_map = fetch_pages_batch(cal_urls, include_past_tabs=include_past_tabs)
    except Exception as exc:
        logger.warning(f"Calendar batch fetch encountered an error: {exc}")
        fetched_map = {u: (False, str(exc)) for u in cal_urls}

    cal_plan = build_unified_event_plan("Popular events")
    region_fallback = normalize_region_name(default_region) or infer_region_from_instruction(instruction)

    calendar_results: List[Dict[str, Any]] = []
    unreachable_count = 0
    empty_count = 0
    total_extracted = 0
    total_inserted = 0
    total_updated = 0
    total_duplicates = 0
    merged_inserted_ids: List[int] = []
    merged_updated_ids: List[int] = []
    merged_existing_incomplete_ids: List[int] = []
    merged_matched_ids: List[int] = []
    merged_targets: List[Dict[str, Any]] = []
    all_failed_events: List[Dict[str, str]] = []
    total_cals = len(cal_urls)

    for idx, cal_url in enumerate(cal_urls, start=1):
        ok, content_or_err = fetched_map.get(cal_url, (False, "Fetch skipped"))
        if not ok:
            unreachable_count += 1
            logger.warning("Skipping unreachable calendar URL %s: %s", cal_url, content_or_err)
            fail_entry = {
                "event_name": "(calendar fetch)",
                "registration_link": cal_url,
                "reason": "calendar_fetch_failed",
                "error": str(content_or_err),
            }
            all_failed_events.append(fail_entry)
            calendar_results.append(
                {
                    "url": cal_url,
                    "status": "unreachable",
                    "rows_found": 0,
                    "detected_on_page": 0,
                    "inserted_count": 0,
                    "updated_count": 0,
                    "duplicate_count": 0,
                    "failed_count": 1,
                    "failed_events": [fail_entry],
                    "pending_backfill_ids": [],
                    "enrichment_target_ids": [],
                    "target_url_by_id": {},
                    "error": str(content_or_err),
                }
            )
            emit(
                f"Calendar {idx}/{total_cals}: could not reach {cal_url} ({content_or_err})",
                0.88 + 0.08 * (idx / total_cals),
            )
            continue

        fetch_meta = _parse_fetch_metadata(content_or_err)
        tabs = fetch_meta.get("available_tabs") or []
        active_tab = fetch_meta.get("active_tab")
        checked_past = bool(fetch_meta.get("checked_past_tab"))
        if tabs and (active_tab or "").lower() == "upcoming" and not checked_past:
            logger.info(
                "Date filter notice for %s: page defaults to 'Upcoming' tab (available_tabs=%s).",
                cal_url,
                tabs,
            )

        try:
            cal_region = (
                resolve_event_region(source_url=cal_url, html=content_or_err, instruction=instruction)
                or region_fallback
            )
            extracted, strategy_used, diag = extract_rows_from_text(content_or_err, cal_url, cal_plan)
        except Exception as exc:
            unreachable_count += 1
            logger.warning("Error extracting events from calendar %s: %s", cal_url, exc)
            fail_entry = {
                "event_name": "(calendar parse)",
                "registration_link": cal_url,
                "reason": "calendar_parse_error",
                "error": str(exc),
            }
            all_failed_events.append(fail_entry)
            calendar_results.append(
                {
                    "url": cal_url,
                    "status": "error",
                    "rows_found": 0,
                    "detected_on_page": 0,
                    "inserted_count": 0,
                    "updated_count": 0,
                    "duplicate_count": 0,
                    "failed_count": 1,
                    "failed_events": [fail_entry],
                    "pending_backfill_ids": [],
                    "enrichment_target_ids": [],
                    "target_url_by_id": {},
                    "error": str(exc),
                }
            )
            continue

        detected_on_page = len(extracted)
        logger.info(
            "Calendar %s scraped: detected=%s, strategy=%r, tabs=%s, active_tab=%r, "
            "has_more=%s, load_more_clicks=%s, api_payloads=%s, dom_cards=%s",
            cal_url,
            detected_on_page,
            strategy_used,
            tabs,
            active_tab,
            fetch_meta.get("pagination_has_more"),
            fetch_meta.get("load_more_clicks"),
            fetch_meta.get("api_payloads"),
            fetch_meta.get("dom_cards_preserved"),
        )

        if not extracted:
            empty_count += 1
            calendar_results.append(
                {
                    "url": cal_url,
                    "status": "empty",
                    "rows_found": 0,
                    "detected_on_page": 0,
                    "inserted_count": 0,
                    "updated_count": 0,
                    "duplicate_count": 0,
                    "failed_count": 0,
                    "failed_events": [],
                    "pending_backfill_ids": [],
                    "enrichment_target_ids": [],
                    "target_url_by_id": {},
                    "strategy": strategy_used,
                    "available_tabs": tabs,
                    "active_tab": active_tab,
                    "checked_past_tab": checked_past,
                    "pagination_has_more": fetch_meta.get("pagination_has_more"),
                    "load_more_clicks": fetch_meta.get("load_more_clicks", 0),
                    "api_payloads": fetch_meta.get("api_payloads", 0),
                }
            )
            emit(
                f"Calendar {idx}/{total_cals}: 0 events on {cal_url}",
                0.88 + 0.08 * (idx / total_cals),
            )
            continue

        _normalize_extracted_rows(extracted, cal_plan)
        db_records = [
            map_row_to_db_record(r, cal_plan, default_region=cal_region)
            for r in extracted
        ]
        db_summary = insert_events_batch(db_records)

        cal_inserted = int(db_summary["inserted_count"])
        cal_updated = int(db_summary["updated_count"])
        cal_dups = int(db_summary["duplicate_count"]) + int(db_summary.get("in_batch_duplicate_count", 0))
        cal_failed = list(db_summary.get("failed_events") or [])
        cal_pending_backfill = list(db_summary.get("existing_incomplete_ids") or [])
        cal_targets = list(db_summary.get("enrichment_targets") or [])

        total_extracted += detected_on_page
        total_inserted += cal_inserted
        total_updated += cal_updated
        total_duplicates += cal_dups
        merged_inserted_ids = _merge_unique_ids(merged_inserted_ids, db_summary["inserted_ids"])
        merged_updated_ids = _merge_unique_ids(merged_updated_ids, db_summary.get("updated_ids") or [])
        merged_existing_incomplete_ids = _merge_unique_ids(merged_existing_incomplete_ids, cal_pending_backfill)
        merged_matched_ids = _merge_unique_ids(merged_matched_ids, db_summary["matched_ids"])
        merged_targets = _merge_enrichment_targets(merged_targets, cal_targets)
        all_failed_events.extend(cal_failed)

        logger.info(
            "Calendar %s DB upsert: detected=%s, inserted=%s, inline_updated=%s, "
            "duplicates=%s (pending_info_backfill=%s), failed_or_skipped=%s (in_page_dups_removed=%s)",
            cal_url,
            detected_on_page,
            cal_inserted,
            cal_updated,
            cal_dups,
            len(cal_pending_backfill),
            len(cal_failed),
            diag.get("duplicates_removed", 0) if isinstance(diag, dict) else 0,
        )

        calendar_results.append(
            {
                "url": cal_url,
                "status": "success",
                "rows_found": detected_on_page,
                "detected_on_page": detected_on_page,
                "inserted_count": cal_inserted,
                "updated_count": cal_updated,
                "duplicate_count": cal_dups,
                "failed_count": len(cal_failed),
                "failed_events": cal_failed,
                "pending_backfill_ids": cal_pending_backfill,
                "enrichment_target_ids": [int(t["id"]) for t in cal_targets],
                "target_url_by_id": {int(t["id"]): str(t["registration_link"]) for t in cal_targets},
                "strategy": strategy_used,
                "available_tabs": tabs,
                "active_tab": active_tab,
                "checked_past_tab": checked_past,
                "pagination_has_more": fetch_meta.get("pagination_has_more"),
                "load_more_clicks": fetch_meta.get("load_more_clicks", 0),
                "api_payloads": fetch_meta.get("api_payloads", 0),
                "dom_cards_preserved": fetch_meta.get("dom_cards_preserved", 0),
            }
        )
        emit(
            f"Calendar {idx}/{total_cals}: detected {detected_on_page}, "
            f"inserted {cal_inserted}, duplicates {cal_dups}, queued backfill {len(cal_pending_backfill)}",
            0.88 + 0.08 * (idx / total_cals),
        )

    summary_report = format_calendar_summary_report(calendar_results)
    logger.info(
        "Stored calendar URLs (%s checked): detected=%s, inserted=%s, updated=%s, "
        "duplicates=%s, pending_backfill=%s, unreachable=%s, empty=%s, failed=%s.",
        total_cals,
        total_extracted,
        total_inserted,
        total_updated,
        total_duplicates,
        len(merged_existing_incomplete_ids),
        unreachable_count,
        empty_count,
        len(all_failed_events),
    )

    return {
        "checked_count": total_cals,
        "unreachable_count": unreachable_count,
        "empty_count": empty_count,
        "extracted_count": total_extracted,
        "inserted_count": total_inserted,
        "updated_count": total_updated,
        "duplicate_count": total_duplicates,
        "failed_count": len(all_failed_events),
        "inserted_ids": merged_inserted_ids,
        "updated_ids": merged_updated_ids,
        "existing_incomplete_ids": merged_existing_incomplete_ids,
        "matched_ids": merged_matched_ids,
        "enrichment_targets": merged_targets,
        "failed_events": all_failed_events,
        "calendar_results": calendar_results,
        "summary_report": summary_report,
    }


def extract_and_store_events(
    raw_urls: str,
    instruction: str,
    manual_selectors: Optional[Dict[str, str]] = None,
    apply_topic_filter: bool = True,
    progress_callback: Optional[Callable[[str, float, Optional[Dict[str, Any]]], None]] = None,
) -> Dict[str, Any]:
    """
    Runs the Data-Extractor pipeline on one or more listing URLs and immediately
    batch-inserts extracted events into PostgreSQL.
    """
    def emit(msg: str, pct: float, payload: Optional[Dict[str, Any]] = None) -> None:
        if progress_callback:
            progress_callback(msg, pct, payload)

    emit("Validating input URLs...", 0.05)
    urls = process_url_input(raw_urls)
    if not urls:
        raise ValueError(explain_invalid_urls(raw_urls))

    emit("Building unified extraction plan...", 0.10)
    plan = build_unified_event_plan(instruction)

    emit(f"Fetching {len(urls)} listing website(s)...", 0.20)
    fetched_map = fetch_pages_batch(urls)

    site_results: List[Result] = []
    all_rows: List[Row] = []
    all_calendars: List[Dict[str, str]] = []
    seen_calendar_keys: set[str] = set()
    site_region_map: Dict[str, Optional[str]] = {}
    total_sites = len(urls)

    def _collect_calendar(cal_name_raw: Any, cal_link_raw: Any) -> None:
        cal_name = _clean_nullable(cal_name_raw)
        cal_link = _clean_nullable(cal_link_raw)
        if not cal_name or not cal_link:
            return
        if len(cal_link) > 10:
            cal_link = cal_link.rstrip("/")
        norm_key = _canonical_event_link_key(cal_link)
        if norm_key in seen_calendar_keys:
            return
        seen_calendar_keys.add(norm_key)
        all_calendars.append({"calender_name": cal_name, "calender_link": cal_link})

    for idx, url in enumerate(urls, start=1):
        ok, content_or_err = fetched_map.get(url, (False, "Fetch skipped"))
        if not ok:
            site_info = SiteInfo(url=url, site_type="unknown", reason=f"Fetch failed: {content_or_err}")
            res = Result(site_info=site_info, status="failed", rows=[], error_message=content_or_err)
            site_results.append(res)
            emit(
                f"Failed to fetch {url}: {content_or_err}",
                0.20 + 0.45 * (idx / total_sites),
                {"url": url, "status": "failed", "error": content_or_err},
            )
            continue

        site_region_map[url] = resolve_event_region(
            source_url=url,
            html=content_or_err,
            instruction=instruction,
        )
        for cal in extract_calendars_from_html(content_or_err, url):
            _collect_calendar(cal.get("calender_name"), cal.get("calender_link"))

        site_info = classify_site(url, content_or_err)
        extracted, strategy_used, diagnostics = extract_rows_from_text(
            content_or_err,
            url,
            plan,
            manual_selectors=manual_selectors,
        )
        if plan.target_section == "calendars":
            for cal_row in extracted:
                _collect_calendar(
                    cal_row.data.get("Calendar Name") or cal_row.data.get("Name"),
                    cal_row.data.get("Calendar Link") or cal_row.data.get("Link"),
                )
        status = "success" if (extracted or all_calendars) else "failed"
        err_msg = None if status == "success" else "No matching records found with extraction strategies."
        res = Result(
            site_info=site_info,
            status=status,
            rows=extracted,
            error_message=err_msg,
            strategy_used=strategy_used,
            diagnostics=diagnostics,
            column_sources=diagnostics.get("column_sources", {}) if isinstance(diagnostics, dict) else {},
        )
        site_results.append(res)
        if plan.target_section != "calendars":
            all_rows.extend(extracted)
        emit(
            f"Extracted {len(extracted)} event(s) from {url} ({strategy_used})",
            0.20 + 0.45 * (idx / total_sites),
            {
                "url": url,
                "status": status,
                "count": len(extracted),
                "strategy": strategy_used,
            },
        )

    cal_summary: Dict[str, Any] = {
        "found_count": 0,
        "inserted_count": 0,
        "duplicate_count": 0,
        "inserted_ids": [],
        "matched_ids": [],
        "calenders": [],
    }
    if all_calendars:
        emit(f"Found {len(all_calendars)} calendar(s); saving to `calenders` table...", 0.70)
        cal_summary = insert_calenders_batch(all_calendars)

    # Deduplicate across sites
    all_rows, dropped_duplicates = deduplicate_rows_by_link(
        all_rows, link_column=_primary_link_column(plan)
    )

    topic_filter_removed = 0
    topic_filter_applied = bool(apply_topic_filter and plan.topic and plan.topic in TOPIC_KEYWORDS)
    if topic_filter_applied:
        all_rows, topic_filter_removed = filter_rows_by_topic(all_rows, plan)

    db_summary: Dict[str, Any] = {
        "inserted_count": 0,
        "updated_count": 0,
        "duplicate_count": 0,
        "inserted_ids": [],
        "updated_ids": [],
        "existing_incomplete_ids": [],
        "matched_ids": [],
        "enrichment_targets": [],
        "skipped_no_link_count": 0,
        "skipped_no_date_count": 0,
        "failed_events": [],
    }
    if all_rows:
        _normalize_extracted_rows(all_rows, plan)
        emit(f"Inserting {len(all_rows)} extracted event(s) into PostgreSQL...", 0.80)
        db_records = [
            map_row_to_db_record(r, plan, default_region=site_region_map.get(r.source_url or ""))
            for r in all_rows
        ]
        db_summary = insert_events_batch(db_records)

    # Check stored `calenders` URLs for additional events and insert non-duplicates into `events`
    default_cal_region = next((r for r in site_region_map.values() if r), None) or infer_region_from_instruction(instruction)
    cal_events_summary = extract_events_from_stored_calendars(
        instruction=instruction,
        skip_urls=set(urls),
        default_region=default_cal_region,
        progress_callback=progress_callback,
    )

    total_extracted = len(all_rows) + cal_events_summary["extracted_count"]
    total_inserted = db_summary["inserted_count"] + cal_events_summary["inserted_count"]
    total_updated = db_summary.get("updated_count", 0) + cal_events_summary.get("updated_count", 0)
    total_duplicates = db_summary["duplicate_count"] + cal_events_summary["duplicate_count"]
    merged_inserted_ids = _merge_unique_ids(
        db_summary["inserted_ids"], cal_events_summary["inserted_ids"]
    )
    merged_matched_ids = _merge_unique_ids(
        db_summary["matched_ids"], cal_events_summary["matched_ids"]
    )
    merged_targets = _merge_enrichment_targets(
        db_summary["enrichment_targets"], cal_events_summary["enrichment_targets"]
    )

    cal_msg = (
        f" | Calendars saved: {cal_summary['inserted_count']} new, "
        f"{cal_summary['duplicate_count']} already in DB."
        if cal_summary["found_count"]
        else ""
    )
    cal_ev_msg = (
        f" | From {cal_events_summary['checked_count']} calendar URL(s): "
        f"{cal_events_summary['inserted_count']} new, "
        f"{cal_events_summary.get('updated_count', 0)} updated, "
        f"{cal_events_summary['duplicate_count']} duplicate(s)."
        if cal_events_summary["checked_count"]
        else ""
    )
    emit(
        f"Saved to PostgreSQL: {total_inserted} new, {total_updated} updated, {total_duplicates} already in DB.{cal_msg}{cal_ev_msg}",
        1.0,
    )

    return {
        "plan": plan,
        "site_results": site_results,
        "extracted_count": total_extracted,
        "in_scrape_duplicates_removed": dropped_duplicates,
        "topic_filter_applied": topic_filter_applied,
        "topic_filter_name": plan.topic,
        "topic_filter_removed": topic_filter_removed,
        "inserted_count": total_inserted,
        "updated_count": total_updated,
        "db_duplicate_count": total_duplicates,
        "inserted_ids": merged_inserted_ids,
        "matched_ids": merged_matched_ids,
        "enrichment_targets": merged_targets,
        "skipped_no_link_count": db_summary["skipped_no_link_count"],
        "skipped_no_date_count": db_summary.get("skipped_no_date_count", 0),
        "failed_events": db_summary.get("failed_events", []) + cal_events_summary.get("failed_events", []),
        "calendars_found_count": cal_summary["found_count"],
        "calendars_inserted_count": cal_summary["inserted_count"],
        "calendars_duplicate_count": cal_summary["duplicate_count"],
        "calenders": cal_summary["calenders"],
        "calendar_urls_checked": cal_events_summary["checked_count"],
        "calendar_events_extracted": cal_events_summary["extracted_count"],
        "calendar_events_inserted": cal_events_summary["inserted_count"],
        "calendar_events_updated": cal_events_summary.get("updated_count", 0),
        "calendar_events_duplicates": cal_events_summary["duplicate_count"],
        "calendar_events_failed": cal_events_summary.get("failed_count", 0),
        "calendar_results": cal_events_summary["calendar_results"],
        "calendar_summary_report": cal_events_summary.get("summary_report", ""),
    }
