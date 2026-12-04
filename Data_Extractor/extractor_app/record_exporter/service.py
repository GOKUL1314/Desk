"""Record-Exporter enrichment service: scrapes detail URLs and updates `events.event_information` by ID."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from extractor_app.db.repository import get_events_pending_enrichment, update_event_information
from extractor_app.record_exporter.page_scraper import fetch_many_page_details, format_event_information
from extractor_app.schemas import PageDetails


async def enrich_events_by_ids(
    event_ids: list[int] | None = None,
    on_progress: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    """
    Queries PostgreSQL for events needing enrichment, scrapes each event's
    `registration_link` concurrently, and strictly UPDATEs only `event_information`
    on the original row by `id`. Never inserts duplicate rows.
    """
    pending = await asyncio.to_thread(get_events_pending_enrichment, event_ids)
    total = len(pending)
    if total == 0:
        return {
            "total": 0,
            "enriched_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "failures": [],
        }

    name_by_id = {int(row["id"]): (row.get("event_name") or "") for row in pending}
    items = [(int(row["id"]), (row.get("registration_link") or "").strip()) for row in pending]

    stats = {"enriched": 0, "failed": 0, "skipped": 0}
    failures: list[dict[str, Any]] = []
    db_lock = asyncio.Lock()

    async def handle_item_done(
        completed: int,
        total_items: int,
        event_id: int,
        details: PageDetails,
    ) -> None:
        status = "skipped"
        err_msg: str | None = None
        info_text: str | None = None

        if details.fetch_status == "skipped":
            stats["skipped"] += 1
            status = "skipped"
        elif details.fetch_status.startswith("Could not fetch:"):
            stats["failed"] += 1
            status = "failed"
            err_msg = details.fetch_status
            failures.append(
                {
                    "id": event_id,
                    "name": name_by_id.get(event_id, ""),
                    "url": details.url,
                    "error": err_msg,
                }
            )
        else:
            info_text = format_event_information(details)
            async with db_lock:
                updated = await asyncio.to_thread(update_event_information, event_id, info_text)
            if updated:
                stats["enriched"] += 1
                status = "enriched"
            else:
                stats["failed"] += 1
                status = "failed"
                err_msg = f"Event id={event_id} not found for update."

        if on_progress is not None:
            await on_progress(
                {
                    "completed": completed,
                    "total": total_items,
                    "event_id": event_id,
                    "name": name_by_id.get(event_id, ""),
                    "url": details.url,
                    "status": status,
                    "error": err_msg,
                    "enriched_count": stats["enriched"],
                    "failed_count": stats["failed"],
                    "skipped_count": stats["skipped"],
                    "event_information": info_text,
                }
            )

    await fetch_many_page_details(items, on_item_done=handle_item_done)

    return {
        "total": total,
        "enriched_count": stats["enriched"],
        "failed_count": stats["failed"],
        "skipped_count": stats["skipped"],
        "failures": failures,
    }
