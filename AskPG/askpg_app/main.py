"""FastAPI application entry point for the conversational PostgreSQL Q&A app."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google.genai import errors as genai_errors
from pydantic import BaseModel, Field, field_validator

from askpg_app.config import BASE_DIR, load_settings
from askpg_app.db import introspect_schema
from askpg_app.events import (
    BrowseEventsRequest,
    Event,
    EventSearch,
    browse_events_with_meta,
    count_upcoming_events,
    get_discover_hub,
    list_region_counts,
)
from askpg_app.gemini_service import ChatAnswer, GeminiChatService
from askpg_app.region_enrichment import backfill_missing_event_fields

STATIC_DIR: Path = BASE_DIR / "static"


class ChatRequest(BaseModel):
    """Incoming chat message payload."""

    session_id: str = Field(..., min_length=1, max_length=128)
    message: str = Field(..., min_length=1, max_length=4000)
    event_search: EventSearch | None = None

    @field_validator("session_id", "message")
    @classmethod
    def _strip_and_validate(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class ChatResponse(ChatAnswer):
    """Outgoing assistant reply payload."""

    session_id: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load settings, introspect the local PostgreSQL schema, and initialize Gemini."""
    settings = load_settings()
    app.state.settings = settings
    app.state.event_timezone = settings.event_timezone
    schema_summary, table_count = await asyncio.to_thread(introspect_schema, settings)
    print(
        f"[STARTUP] Connected to PostgreSQL '{settings.pg_database}' at "
        f"{settings.pg_host}:{settings.pg_port} ({table_count} table(s)/view(s) introspected).",
        flush=True,
    )
    print(f"[STARTUP] Gemini model: {settings.gemini_model}", flush=True)

    app.state.chat_service = GeminiChatService(
        settings=settings,
        schema_summary=schema_summary,
    )
    if app.state.chat_service.has_events:
        try:
            quick_stats = await asyncio.to_thread(
                backfill_missing_event_fields, settings, fetch_remote=False
            )
            if quick_stats.get("updated"):
                print(
                    f"[STARTUP] Enriched {quick_stats['updated']} event row(s) "
                    f"(region={quick_stats['region_updated']}, date={quick_stats['date_updated']}, "
                    f"time={quick_stats['time_updated']}).",
                    flush=True,
                )
            if quick_stats.get("unresolved"):
                async def _remote_event_sync() -> None:
                    try:
                        remote_stats = await asyncio.to_thread(
                            backfill_missing_event_fields, settings, fetch_remote=True
                        )
                        if remote_stats.get("updated"):
                            print(
                                f"[EVENT ENRICH] Updated {remote_stats['updated']} more row(s) from live source links "
                                f"(region={remote_stats['region_updated']}, date={remote_stats['date_updated']}, "
                                f"time={remote_stats['time_updated']}).",
                                flush=True,
                            )
                    except Exception as exc:
                        print(f"[EVENT ENRICH ERROR] {exc}", flush=True)

                asyncio.create_task(_remote_event_sync())
        except Exception as exc:
            print(f"[STARTUP] Event enrichment skipped: {exc}", flush=True)
    yield


app = FastAPI(title="PostgreSQL Conversational Q&A", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the single-page dark-mode chat interface."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    """Simple readiness probe."""
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse, response_model_exclude_defaults=True)
async def chat_endpoint(payload: ChatRequest) -> ChatResponse:
    """Process a conversational database question and return Gemini's answer."""
    chat_service: GeminiChatService | None = getattr(app.state, "chat_service", None)
    if chat_service is None:
        raise HTTPException(status_code=503, detail="Service is still initializing.")
    if payload.event_search is not None and not chat_service.has_events:
        raise HTTPException(status_code=422, detail="This database has no compatible event calendar.")

    try:
        answer = await asyncio.to_thread(
            chat_service.answer, payload.session_id, payload.message, payload.event_search
        )
        return ChatResponse(session_id=payload.session_id, reply=answer.reply, events=answer.events)
    except genai_errors.APIError as exc:
        print(f"[GEMINI ERROR] {exc}", flush=True)
        raise HTTPException(
            status_code=502,
            detail="Gemini API request failed. Check your API key, model name, or quota.",
        ) from exc
    except Exception as exc:
        print(f"[SERVER ERROR] {exc}", flush=True)
        raise HTTPException(
            status_code=500,
            detail="An unexpected server error occurred while processing your question.",
        ) from exc


@app.get("/api/events/options")
async def event_options() -> dict:
    """Show the finder only on calendars this server can search."""
    if not app.state.chat_service.has_events:
        return {"enabled": False}
    zone = ZoneInfo(app.state.event_timezone)
    region_counts, total_upcoming = await asyncio.gather(
        asyncio.to_thread(list_region_counts, app.state.settings),
        asyncio.to_thread(count_upcoming_events, app.state.settings),
    )
    return {
        "enabled": True,
        "timezone": zone.key,
        "today": datetime.now(zone).date(),
        "regions": [item["name"] for item in region_counts],
        "region_counts": region_counts,
        "total_upcoming": total_upcoming,
    }


class BrowseEventsResponse(BaseModel):
    """Structured active event list for the Discover timeline and Filters modal."""

    events: list[Event]
    total: int
    filtered_ended: int = 0
    region_clocks: list[dict[str, str]] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)


class BackfillRegionsRequest(BaseModel):
    """Options for backfilling missing event region, date, and time from source links."""

    fetch_remote: bool = True
    limit: int = Field(default=200, ge=1, le=1000)
    dry_run: bool = False


@app.post("/api/events/enrich")
@app.post("/api/events/backfill-regions")
async def backfill_regions_endpoint(
    payload: BackfillRegionsRequest | None = None,
) -> dict:
    """Inspect rows with missing region/date/time, infer from source links, and update DB."""
    chat_service: GeminiChatService | None = getattr(app.state, "chat_service", None)
    if chat_service is None:
        raise HTTPException(status_code=503, detail="Service is still initializing.")
    if not chat_service.has_events:
        return {
            "checked": 0,
            "updated": 0,
            "region_updated": 0,
            "date_updated": 0,
            "time_updated": 0,
            "unresolved": 0,
            "updates": [],
        }

    opts = payload or BackfillRegionsRequest()
    try:
        return await asyncio.to_thread(
            backfill_missing_event_fields,
            app.state.settings,
            fetch_remote=opts.fetch_remote,
            limit=opts.limit,
            dry_run=opts.dry_run,
        )
    except Exception as exc:
        print(f"[EVENT ENRICH ERROR] {exc}", flush=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to enrich missing event fields.",
        ) from exc


@app.get("/api/events/discover")
async def discover_hub_endpoint() -> dict:
    """Return Browse by Category, Featured Calendars, and Explore Local Events data."""
    chat_service: GeminiChatService | None = getattr(app.state, "chat_service", None)
    if chat_service is None:
        raise HTTPException(status_code=503, detail="Service is still initializing.")
    if not chat_service.has_events:
        return {"categories": [], "featured_calendars": [], "local_continents": []}
    try:
        return await asyncio.to_thread(get_discover_hub, app.state.settings)
    except Exception as exc:
        print(f"[DISCOVER HUB ERROR] {exc}", flush=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to load Discover categories and local events.",
        ) from exc


@app.post("/api/events/search", response_model=BrowseEventsResponse)
async def search_events_endpoint(payload: BrowseEventsRequest) -> BrowseEventsResponse:
    """Query active PostgreSQL events evaluated against each event's own region timezone."""
    chat_service: GeminiChatService | None = getattr(app.state, "chat_service", None)
    if chat_service is None:
        raise HTTPException(status_code=503, detail="Service is still initializing.")
    if not chat_service.has_events:
        return BrowseEventsResponse(
            events=[], total=0, filtered_ended=0, region_clocks=[], category_counts={}
        )
    try:
        events, filtered_ended, region_clocks, category_counts = await asyncio.to_thread(
            browse_events_with_meta, app.state.settings, payload
        )
        return BrowseEventsResponse(
            events=events,
            total=len(events),
            filtered_ended=filtered_ended,
            region_clocks=region_clocks,
            category_counts=category_counts,
        )
    except Exception as exc:
        print(f"[EVENTS SEARCH ERROR] {exc}", flush=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to load events from PostgreSQL.",
        ) from exc
