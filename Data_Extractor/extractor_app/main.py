"""Unified FastAPI application entry point serving backend routes and unified frontend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR
from app.db.connection import close_pool
from app.db.migrations import apply_migrations
from app.routes import events, export, pipeline
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _app.state.migration_error = None
    try:
        applied = apply_migrations()
        logger.info(
            "PostgreSQL ready (applied migrations: %s)",
            applied or "up-to-date",
        )
    except Exception as exc:
        _app.state.migration_error = str(exc)
        logger.error("PostgreSQL startup check failed: %s", exc)
    try:
        yield
    finally:
        close_pool()


class _NoCacheStaticFiles(StaticFiles):
    """Forces browsers to revalidate local CSS/JS assets so HTML and JS never get out of sync."""

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response


app = FastAPI(title="Unified Event Extractor & Enricher", lifespan=lifespan)

app.include_router(pipeline.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(export.router, prefix="/api")

app.mount("/static", _NoCacheStaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "index.html",
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )
