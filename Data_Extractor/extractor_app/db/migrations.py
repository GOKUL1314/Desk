"""Versioned SQL schema migration runner for PostgreSQL."""

from __future__ import annotations

from pathlib import Path

from app import config
from app.db.connection import ensure_database_exists, get_connection


def _record_applied(cur, version: str) -> None:
    cur.execute(
        "INSERT INTO schema_migrations (version) VALUES (%s) ON CONFLICT (version) DO NOTHING",
        (version,),
    )


def _reconcile_legacy_migrations(cur) -> None:
    """Backfills `schema_migrations` when tables and post-003 indexes already exist."""
    cur.execute(
        "SELECT to_regclass('events') IS NOT NULL AND to_regclass('calenders') IS NOT NULL"
    )
    if not cur.fetchone()[0]:
        return

    cur.execute("SELECT to_regclass('uq_events_registration_link_source') IS NOT NULL")
    if not cur.fetchone()[0]:
        return

    # 003 replaced `uq_events_registration_link`, so re-running 001 would fail on multi-source rows.
    _record_applied(cur, "001_create_events_table.sql")
    _record_applied(cur, "003_registration_link_source_uniqueness.sql")

    cur.execute(
        """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'events'
        """
    )
    cols = {name: (dtype, nullable) for name, dtype, nullable in cur.fetchall()}

    if all(cols.get(c, ("", ""))[1] == "YES" for c in ("event_date", "event_name", "registration_link")):
        _record_applied(cur, "002_allow_incomplete_events.sql")

    text_cols = (
        "host_name",
        "host_link",
        "registration_status",
        "location",
        "registration_link",
        "source_website",
    )
    if all(cols.get(c, ("", ""))[0] == "text" for c in text_cols):
        _record_applied(cur, "004_widen_event_text_columns.sql")


def apply_migrations(migrations_dir: Path | None = None) -> list[str]:
    """
    Ensures the target database exists and applies any pending SQL files in `migrations/`.
    Returns a list of migration filenames newly applied during this call.
    """
    ensure_database_exists()
    target_dir = migrations_dir or config.MIGRATIONS_DIR
    if not target_dir.exists():
        return []

    sql_files = sorted(target_dir.glob("*.sql"))
    newly_applied: list[str] = []

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(255) PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            _reconcile_legacy_migrations(cur)
            cur.execute("SELECT version FROM schema_migrations")
            applied_versions = {row[0] for row in cur.fetchall()}

            for sql_file in sql_files:
                version = sql_file.name
                if version in applied_versions:
                    continue
                sql_script = sql_file.read_text(encoding="utf-8")
                cur.execute(sql_script)
                _record_applied(cur, version)
                newly_applied.append(version)

            # Ensure `region` column and index exist even if `001` was applied earlier
            cur.execute(
                """
                DO $$
                BEGIN
                    IF to_regclass('events') IS NOT NULL THEN
                        ALTER TABLE events ADD COLUMN IF NOT EXISTS region TEXT;
                        CREATE INDEX IF NOT EXISTS idx_events_region ON events (region);
                    END IF;
                END
                $$;
                """
            )

    return newly_applied


if __name__ == "__main__":
    from app.db.connection import check_connection, close_pool

    applied = apply_migrations()
    info = check_connection()
    print(f"Database '{info['database']}' ready. Applied migrations: {applied or 'up-to-date'}")
    close_pool()
