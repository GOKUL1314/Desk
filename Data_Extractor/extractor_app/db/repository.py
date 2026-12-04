"""Shared PostgreSQL repository for the single `events` table."""

from __future__ import annotations

import datetime
import logging
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from psycopg2 import Error as PsycopgError
from psycopg2 import sql
from psycopg2.extras import RealDictCursor, execute_values

from extractor_app.data_extractor.date_utils import format_time_24h, parse_date_label
from extractor_app.db.connection import get_connection, get_cursor

logger = logging.getLogger("unified_event_app")

EVENT_COLUMNS = (
    "id",
    "event_date",
    "event_time",
    "event_name",
    "host_name",
    "host_link",
    "registration_status",
    "location",
    "region",
    "registration_link",
    "source_website",
    "event_information",
)


def _clean_field(val: Any) -> str | None:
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
_INTERNAL_LUMA_PATH_RE = re.compile(r"/(?:calev|evt)-[A-Za-z0-9_-]+$", re.IGNORECASE)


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


def _canonical_link_key(link: str) -> str:
    cleaned = _strip_tracking_params(link)
    if len(cleaned) > 10:
        cleaned = cleaned.rstrip("/")
    cleaned = re.sub(r"^http://", "https://", cleaned, flags=re.IGNORECASE)
    return re.sub(
        r"^https://(?:www\.)?lu\.ma/",
        "https://luma.com/",
        cleaned.lower(),
    )


def _expand_link_aliases(links: list[str]) -> list[str]:
    """Expands `lu.ma` / `luma.com` and tracking-stripped variants so duplicate checks catch existing rows."""
    expanded: list[str] = []
    seen: set[str] = set()

    def _add(val: str) -> None:
        if val and val not in seen:
            seen.add(val)
            expanded.append(val)

    for link in links:
        _add(link)
        clean_ver = _strip_tracking_params(link)
        _add(clean_ver)
        for base in (link, clean_ver):
            lower = base.lower()
            if lower.startswith(("https://lu.ma/", "http://lu.ma/")):
                _add(re.sub(r"^https?://lu\.ma/", "https://luma.com/", base, flags=re.IGNORECASE))
            elif lower.startswith(("https://www.lu.ma/", "http://www.lu.ma/")):
                _add(re.sub(r"^https?://www\.lu\.ma/", "https://luma.com/", base, flags=re.IGNORECASE))
            elif lower.startswith(("https://luma.com/", "http://luma.com/")):
                _add(re.sub(r"^https?://luma\.com/", "https://lu.ma/", base, flags=re.IGNORECASE))
            elif lower.startswith(("https://www.luma.com/", "http://www.luma.com/")):
                _add(re.sub(r"^https?://www\.luma\.com/", "https://lu.ma/", base, flags=re.IGNORECASE))
    return expanded


def _to_db_date(val: Any) -> datetime.date | None:
    """Parses common date representations into a Python date for PostgreSQL DATE storage."""
    if isinstance(val, datetime.datetime):
        return val.date()
    if isinstance(val, datetime.date):
        return val
    text = _clean_field(val)
    if not text:
        return None
    normalized = parse_date_label(text)
    for candidate in (normalized, text):
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def _to_db_time(val: Any) -> datetime.time | None:
    """Parses 12h/24h time strings into a Python time for PostgreSQL TIME storage."""
    if isinstance(val, datetime.datetime):
        return val.time().replace(microsecond=0)
    if isinstance(val, datetime.time):
        return val
    text = _clean_field(val)
    if not text:
        return None
    normalized = format_time_24h(text)
    for candidate in (normalized, text):
        for fmt in ("%H:%M", "%H:%M:%S"):
            try:
                return datetime.datetime.strptime(candidate, fmt).time()
            except ValueError:
                continue
    return None


def _serialize_event_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalizes PostgreSQL DATE/TIME values into standard display strings."""
    ev_date = row.get("event_date")
    if isinstance(ev_date, datetime.datetime):
        row["event_date"] = ev_date.date().strftime("%d-%m-%Y")
    elif isinstance(ev_date, datetime.date):
        row["event_date"] = ev_date.strftime("%d-%m-%Y")

    ev_time = row.get("event_time")
    if isinstance(ev_time, datetime.time):
        row["event_time"] = ev_time.strftime("%H:%M")

    return row


def _sync_table_id_sequence(cursor: Any, table_name: str, id_column: str = "id") -> int:
    """
    Aligns a table's SERIAL sequence to `COALESCE(MAX(id), 0)` so the next inserted
    row gets `1` when the table is empty or `MAX(id) + 1` when rows already exist.
    """
    cursor.execute(
        sql.SQL(
            """
            SELECT pg_get_serial_sequence(%s, %s) AS seq_name,
                   COALESCE(MAX({col}), 0) AS max_id
            FROM {tbl}
            """
        ).format(col=sql.Identifier(id_column), tbl=sql.Identifier(table_name)),
        (table_name, id_column),
    )
    row = cursor.fetchone()
    if isinstance(row, dict):
        seq_name = row["seq_name"]
        max_id = int(row["max_id"] or 0)
    else:
        seq_name = row[0]
        max_id = int(row[1] or 0)

    if seq_name:
        if max_id <= 0:
            cursor.execute("SELECT setval(%s, 1, false)", (seq_name,))
        else:
            cursor.execute("SELECT setval(%s, %s, true)", (seq_name, max_id))
    return max_id


def sync_events_id_sequence(cur: Any | None = None) -> int:
    """
    Aligns `events_id_seq` to `COALESCE(MAX(id), 0)` so the next inserted row
    gets `1` when `events` is empty or `MAX(id) + 1` when rows already exist.
    """
    if cur is not None:
        return _sync_table_id_sequence(cur, "events")
    with get_cursor() as own_cur:
        return _sync_table_id_sequence(own_cur, "events")


def sync_calenders_id_sequence(cur: Any | None = None) -> int:
    """
    Aligns `calenders_id_seq` to `COALESCE(MAX(id), 0)` so the next inserted row
    gets `1` when `calenders` is empty or `MAX(id) + 1` when rows already exist.
    """
    if cur is not None:
        return _sync_table_id_sequence(cur, "calenders")
    with get_cursor() as own_cur:
        return _sync_table_id_sequence(own_cur, "calenders")


def ensure_calenders_table(cur: Any | None = None) -> None:
    """Creates the `calenders` table and unique link index if they do not exist yet."""
    ddl = """
        CREATE TABLE IF NOT EXISTS calenders (
            id            SERIAL PRIMARY KEY,
            calender_name TEXT   NOT NULL,
            calender_link TEXT   NOT NULL UNIQUE
        );

        CREATE UNIQUE INDEX IF NOT EXISTS uq_calenders_calender_link
            ON calenders (calender_link)
            WHERE calender_link IS NOT NULL AND calender_link <> '';
    """
    if cur is not None:
        cur.execute(ddl)
        return
    with get_cursor() as own_cur:
        own_cur.execute(ddl)


def resequence_event_ids() -> int:
    """
    Renumbers existing `events.id` values consecutively starting at 1 (preserving ID order)
    and resets `events_id_seq` to the resulting row count.
    """
    with get_cursor() as cur:
        cur.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
        cur.execute("SELECT COUNT(*), COALESCE(MIN(id), 0), COALESCE(MAX(id), 0) FROM events")
        total, min_id, max_id = (int(x) for x in cur.fetchone())
        if total > 0 and not (min_id == 1 and max_id == total):
            cur.execute(
                """
                WITH ranked AS (
                    SELECT id, ROW_NUMBER() OVER (ORDER BY id ASC) AS new_id
                    FROM events
                )
                UPDATE events e
                SET id = -r.new_id
                FROM ranked r
                WHERE e.id = r.id
                """
            )
            cur.execute("UPDATE events SET id = -id WHERE id < 0")
        return sync_events_id_sequence(cur)


_INCOMPLETE_EVENT_INFO_SQL = (
    "(event_information IS NULL "
    "OR BTRIM(event_information) = '' "
    "OR STRPOS(LOWER(event_information), 'no additional sections extracted.') > 0 "
    "OR POSITION('## ' IN event_information) = 0)"
)

_UPSERT_EVENT_CONFLICT_SQL = """
    ON CONFLICT (registration_link)
    WHERE registration_link IS NOT NULL AND registration_link <> ''
    DO UPDATE SET
        event_date = COALESCE(events.event_date, EXCLUDED.event_date),
        event_time = COALESCE(events.event_time, EXCLUDED.event_time),
        event_name = COALESCE(NULLIF(BTRIM(events.event_name), ''), EXCLUDED.event_name),
        host_name = COALESCE(NULLIF(BTRIM(events.host_name), ''), EXCLUDED.host_name),
        host_link = COALESCE(NULLIF(BTRIM(events.host_link), ''), EXCLUDED.host_link),
        registration_status = COALESCE(NULLIF(BTRIM(events.registration_status), ''), EXCLUDED.registration_status),
        location = COALESCE(NULLIF(BTRIM(events.location), ''), EXCLUDED.location),
        region = COALESCE(NULLIF(BTRIM(events.region), ''), EXCLUDED.region),
        source_website = COALESCE(NULLIF(BTRIM(events.source_website), ''), EXCLUDED.source_website),
        event_information = CASE
            WHEN events.event_information IS NULL
              OR BTRIM(events.event_information) = ''
              OR STRPOS(LOWER(events.event_information), 'no additional sections extracted.') > 0
              OR POSITION('## ' IN events.event_information) = 0
            THEN COALESCE(NULLIF(BTRIM(EXCLUDED.event_information), ''), events.event_information)
            ELSE events.event_information
        END
"""


def _is_incomplete_event_information(val: Any) -> bool:
    """Returns True when stored `event_information` is missing, blank, or only an empty shell."""
    if val is None:
        return True
    text = str(val).strip()
    if not text:
        return True
    if "no additional sections extracted." in text.lower():
        return True
    return "## " not in text


def insert_events_batch(records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Batch-upserts extracted event dicts into the `events` table without burning
    sequence IDs on duplicate `registration_link` rows.

    - Logs and collects skipped/invalid records (missing link, internal API ID, or missing/invalid date).
    - Pre-checks canonical/alias `registration_link` matches inside a locked transaction so
      known duplicates do not advance `events_id_seq`, while backfilling missing fields (including
      incomplete `event_information` via `ON CONFLICT ... DO UPDATE`).
    - Queues both newly inserted rows and already-stored rows with incomplete `event_information`
      in `enrichment_targets` so re-running extraction backfills missing descriptions.
    """
    if not records:
        return {
            "inserted_count": 0,
            "updated_count": 0,
            "duplicate_count": 0,
            "in_batch_duplicate_count": 0,
            "inserted_ids": [],
            "updated_ids": [],
            "existing_incomplete_ids": [],
            "matched_ids": [],
            "enrichment_targets": [],
            "skipped_no_link_count": 0,
            "skipped_no_date_count": 0,
            "failed_events": [],
        }

    with_link_rows: list[tuple[Any, ...]] = []
    incoming_by_key: dict[str, tuple[Any, ...]] = {}
    seen_batch_links: set[str] = set()
    all_links: list[str] = []
    skipped_no_link_count = 0
    skipped_no_date_count = 0
    in_batch_duplicate_count = 0
    failed_events: list[dict[str, str]] = []

    for rec in records:
        raw_name = _clean_field(rec.get("event_name")) or ""
        reg_link = _clean_field(rec.get("registration_link"))
        if not reg_link or _INTERNAL_LUMA_PATH_RE.search(reg_link):
            skipped_no_link_count += 1
            reason = (
                f"Internal Luma API path skipped: {reg_link}"
                if reg_link
                else "Missing registration_link"
            )
            logger.warning("Skipping event row (%s): name=%r, link=%r", reason, raw_name, reg_link)
            failed_events.append(
                {
                    "event_name": raw_name or (reg_link or "(unknown)"),
                    "registration_link": reg_link or "",
                    "reason": "invalid_registration_link",
                    "error": reason,
                }
            )
            continue

        reg_link = _strip_tracking_params(reg_link)
        if len(reg_link) > 10:
            reg_link = reg_link.rstrip("/")
        link_key = _canonical_link_key(reg_link)
        if link_key in seen_batch_links:
            in_batch_duplicate_count += 1
            continue

        parsed_date = _to_db_date(rec.get("event_date"))
        if parsed_date is None:
            skipped_no_date_count += 1
            raw_date = rec.get("event_date")
            reason = f"Missing or unparseable event_date ({raw_date!r})"
            logger.warning(
                "Skipping event row due to missing/invalid event_date: name=%r, link=%s, raw_date=%r",
                raw_name,
                reg_link,
                raw_date,
            )
            failed_events.append(
                {
                    "event_name": raw_name or reg_link,
                    "registration_link": reg_link,
                    "reason": "missing_or_invalid_event_date",
                    "error": reason,
                }
            )
            continue

        seen_batch_links.add(link_key)
        all_links.append(reg_link)

        event_name = raw_name or reg_link
        row_tuple = (
            parsed_date,
            _to_db_time(rec.get("event_time")),
            event_name,
            _clean_field(rec.get("host_name")),
            _clean_field(rec.get("host_link")),
            _clean_field(rec.get("registration_status")),
            _clean_field(rec.get("location")),
            _clean_field(rec.get("region")),
            reg_link,
            _clean_field(rec.get("source_website")),
            _clean_field(rec.get("event_information")),
        )
        with_link_rows.append(row_tuple)
        incoming_by_key[link_key] = row_tuple

    inserted_ids: list[int] = []
    updated_ids: list[int] = []
    matched_ids: list[int] = []
    existing_incomplete_ids: list[int] = []
    enrichment_targets: list[dict[str, Any]] = []

    insert_cols = (
        "(event_date, event_time, event_name, host_name, host_link, registration_status, "
        "location, region, registration_link, source_website, event_information)"
    )
    select_cols = (
        "id, event_time, event_name, host_name, host_link, registration_status, "
        "location, region, registration_link, source_website, event_information"
    )

    if with_link_rows:
        with get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Serialize writes so duplicate filtering, sequence sync, and upsert stay gapless.
                cur.execute("LOCK TABLE events IN SHARE ROW EXCLUSIVE MODE")

                lookup_links = _expand_link_aliases(all_links)
                cur.execute(
                    f"""
                    SELECT {select_cols}
                    FROM events
                    WHERE registration_link = ANY(%s)
                       OR RTRIM(registration_link, '/') = ANY(%s)
                    ORDER BY id ASC
                    """,
                    (lookup_links, lookup_links),
                )
                existing_by_key: dict[str, dict[str, Any]] = {}
                for r in cur.fetchall():
                    row_dict = dict(r)
                    rk = _canonical_link_key(row_dict.get("registration_link") or "")
                    if rk and rk not in existing_by_key:
                        existing_by_key[rk] = row_dict

                # Backfill NULL/empty metadata (including incomplete event_information if provided)
                # on existing rows matched via canonical or lu.ma/luma.com alias keys.
                updated_existing_by_id: dict[int, dict[str, Any]] = {}
                for link_key, existing_row in existing_by_key.items():
                    inc = incoming_by_key.get(link_key)
                    if not inc:
                        continue
                    needs_info_fill = (
                        _is_incomplete_event_information(existing_row.get("event_information"))
                        and not _is_incomplete_event_information(inc[10])
                    )
                    has_meta_fill = any(
                        [
                            existing_row.get("event_time") is None and inc[1] is not None,
                            not _clean_field(existing_row.get("host_name")) and bool(inc[3]),
                            not _clean_field(existing_row.get("host_link")) and bool(inc[4]),
                            not _clean_field(existing_row.get("registration_status")) and bool(inc[5]),
                            not _clean_field(existing_row.get("location")) and bool(inc[6]),
                            not _clean_field(existing_row.get("region")) and bool(inc[7]),
                            not _clean_field(existing_row.get("source_website")) and bool(inc[9]),
                        ]
                    )
                    if not (needs_info_fill or has_meta_fill):
                        continue

                    rid = int(existing_row["id"])
                    cur.execute(
                        """
                        UPDATE events
                        SET event_time = COALESCE(event_time, %s),
                            host_name = COALESCE(NULLIF(BTRIM(host_name), ''), %s),
                            host_link = COALESCE(NULLIF(BTRIM(host_link), ''), %s),
                            registration_status = COALESCE(NULLIF(BTRIM(registration_status), ''), %s),
                            location = COALESCE(NULLIF(BTRIM(location), ''), %s),
                            region = COALESCE(NULLIF(BTRIM(region), ''), %s),
                            source_website = COALESCE(NULLIF(BTRIM(source_website), ''), %s),
                            event_information = CASE
                                WHEN event_information IS NULL
                                  OR BTRIM(event_information) = ''
                                  OR STRPOS(LOWER(event_information), 'no additional sections extracted.') > 0
                                  OR POSITION('## ' IN event_information) = 0
                                THEN COALESCE(NULLIF(BTRIM(%s), ''), event_information)
                                ELSE event_information
                            END
                        WHERE id = %s
                        RETURNING id, event_name, registration_link, event_information
                        """,
                        (inc[1], inc[3], inc[4], inc[5], inc[6], inc[7], inc[9], inc[10], rid),
                    )
                    updated_rec = cur.fetchone()
                    if updated_rec:
                        updated_existing_by_id[rid] = dict(updated_rec)
                        if needs_info_fill:
                            updated_ids.append(rid)

                existing_keys = set(existing_by_key.keys())
                new_rows = [
                    row for link, row in zip(all_links, with_link_rows)
                    if _canonical_link_key(link) not in existing_keys
                ]

                upserted_rows: list[dict[str, Any]] = []
                upsert_sql = f"""
                    INSERT INTO events {insert_cols}
                    VALUES %s
                    {_UPSERT_EVENT_CONFLICT_SQL}
                    RETURNING id, event_name, registration_link, event_information, (xmax = 0) AS was_inserted
                """
                if new_rows:
                    sync_events_id_sequence(cur)
                    cur.execute("SAVEPOINT sp_batch_insert")
                    try:
                        upserted_rows = [
                            dict(r)
                            for r in execute_values(
                                cur,
                                upsert_sql,
                                new_rows,
                                fetch=True,
                            )
                        ]
                        cur.execute("RELEASE SAVEPOINT sp_batch_insert")
                    except PsycopgError as batch_exc:
                        cur.execute("ROLLBACK TO SAVEPOINT sp_batch_insert")
                        logger.warning(
                            "Batch upsert failed (%s); retrying %s row(s) individually to isolate errors.",
                            batch_exc,
                            len(new_rows),
                        )
                        single_sql = upsert_sql.replace("VALUES %s", "VALUES %s")
                        for row_item in new_rows:
                            cur.execute("SAVEPOINT sp_single_row")
                            try:
                                sync_events_id_sequence(cur)
                                res = execute_values(cur, single_sql, [row_item], fetch=True)
                                for rec_out in res:
                                    upserted_rows.append(dict(rec_out))
                                cur.execute("RELEASE SAVEPOINT sp_single_row")
                            except PsycopgError as row_exc:
                                cur.execute("ROLLBACK TO SAVEPOINT sp_single_row")
                                err_msg = str(row_exc).strip().splitlines()[0]
                                logger.error(
                                    "DB upsert failed for event %r (%s): %s",
                                    row_item[2],
                                    row_item[8],
                                    err_msg,
                                )
                                failed_events.append(
                                    {
                                        "event_name": str(row_item[2] or row_item[8]),
                                        "registration_link": str(row_item[8] or ""),
                                        "reason": "db_upsert_error",
                                        "error": err_msg,
                                    }
                                )

                    for r in upserted_rows:
                        rid = int(r["id"])
                        if r.get("was_inserted"):
                            inserted_ids.append(rid)
                        elif rid not in updated_ids:
                            updated_ids.append(rid)

                merged_by_id: dict[int, dict[str, Any]] = {}
                for r in existing_by_key.values():
                    merged_by_id[int(r["id"])] = r
                for rid, r in updated_existing_by_id.items():
                    merged_by_id[rid] = r
                for r in upserted_rows:
                    merged_by_id[int(r["id"])] = r

                inserted_id_set = set(inserted_ids)
                matched_rows = [merged_by_id[k] for k in sorted(merged_by_id)]
                for row in matched_rows:
                    rid = int(row["id"])
                    matched_ids.append(rid)
                    if _is_incomplete_event_information(row.get("event_information")) and row.get("registration_link"):
                        if rid not in inserted_id_set:
                            existing_incomplete_ids.append(rid)
                        enrichment_targets.append(
                            {
                                "id": rid,
                                "event_name": row["event_name"] or "",
                                "registration_link": row["registration_link"],
                                "is_new": rid in inserted_id_set,
                            }
                        )

    inserted_count = len(inserted_ids)
    db_failed_count = sum(1 for item in failed_events if item.get("reason") == "db_upsert_error")
    duplicate_count = max(0, len(with_link_rows) - inserted_count - db_failed_count)

    return {
        "inserted_count": inserted_count,
        "updated_count": len(updated_ids),
        "duplicate_count": duplicate_count,
        "in_batch_duplicate_count": in_batch_duplicate_count,
        "inserted_ids": inserted_ids,
        "updated_ids": updated_ids,
        "existing_incomplete_ids": existing_incomplete_ids,
        "matched_ids": matched_ids,
        "enrichment_targets": enrichment_targets,
        "skipped_no_link_count": skipped_no_link_count,
        "skipped_no_date_count": skipped_no_date_count,
        "failed_events": failed_events,
    }


def get_events_pending_enrichment(event_ids: list[int] | None = None) -> list[dict[str, Any]]:
    """Queries PostgreSQL for events needing enrichment (valid registration_link, NULL or incomplete event_information)."""
    with get_cursor(dict_cursor=True) as cur:
        if event_ids is not None:
            if not event_ids:
                return []
            cur.execute(
                f"""
                SELECT id, event_name, registration_link
                FROM events
                WHERE id = ANY(%s)
                  AND registration_link IS NOT NULL
                  AND registration_link <> ''
                  AND {_INCOMPLETE_EVENT_INFO_SQL}
                ORDER BY id ASC
                """,
                (event_ids,),
            )
        else:
            cur.execute(
                f"""
                SELECT id, event_name, registration_link
                FROM events
                WHERE registration_link IS NOT NULL
                  AND registration_link <> ''
                  AND {_INCOMPLETE_EVENT_INFO_SQL}
                ORDER BY id ASC
                """
            )
        return [dict(r) for r in cur.fetchall()]


def update_event_information(event_id: int, event_information: str) -> bool:
    """
    Updates ONLY the `event_information` column for the specified event `id`.
    Never creates a duplicate row or modifies basic event columns.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            UPDATE events
            SET event_information = %s
            WHERE id = %s
            """,
            (event_information, event_id),
        )
        return cur.rowcount > 0


def get_events_by_ids(event_ids: list[int]) -> list[dict[str, Any]]:
    """Fetches full event rows for a specific list of event IDs."""
    if not event_ids:
        return []
    cols = ", ".join(EVENT_COLUMNS)
    with get_cursor(dict_cursor=True) as cur:
        cur.execute(
            f"SELECT {cols} FROM events WHERE id = ANY(%s) ORDER BY id ASC",
            (event_ids,),
        )
        return [_serialize_event_row(dict(r)) for r in cur.fetchall()]


def list_events(
    limit: int = 500,
    source_website: str | None = None,
) -> list[dict[str, Any]]:
    """Fetches stored events from PostgreSQL ordered most-recent first or filtered by source."""
    cols = ", ".join(EVENT_COLUMNS)
    with get_cursor(dict_cursor=True) as cur:
        if source_website:
            cur.execute(
                f"""
                SELECT {cols}
                FROM events
                WHERE source_website = %s
                ORDER BY id ASC
                LIMIT %s
                """,
                (source_website, limit),
            )
        else:
            cur.execute(
                f"""
                SELECT {cols}
                FROM events
                ORDER BY id DESC
                LIMIT %s
                """,
                (limit,),
            )
        return [_serialize_event_row(dict(r)) for r in cur.fetchall()]


def count_events() -> int:
    """Returns total number of rows currently stored in `events`."""
    with get_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM events")
        return int(cur.fetchone()[0])


def insert_calenders_batch(records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Ensures the `calenders` table exists when calendars are found and batch-inserts
    unique `(calender_name, calender_link)` rows without burning sequence IDs on duplicates.
    """
    if not records:
        return {
            "found_count": 0,
            "inserted_count": 0,
            "duplicate_count": 0,
            "inserted_ids": [],
            "matched_ids": [],
            "calenders": [],
        }

    with_link_rows: list[tuple[str, str]] = []
    seen_keys: set[str] = set()
    all_links: list[str] = []

    for rec in records:
        cal_link = _clean_field(rec.get("calender_link") or rec.get("link"))
        cal_name = _clean_field(rec.get("calender_name") or rec.get("name"))
        if not cal_link or not cal_name:
            continue
        cal_link = _strip_tracking_params(cal_link)
        if len(cal_link) > 10:
            cal_link = cal_link.rstrip("/")
        canon_key = _canonical_link_key(cal_link)
        if canon_key in seen_keys:
            continue
        seen_keys.add(canon_key)
        all_links.append(cal_link)
        with_link_rows.append((cal_name, cal_link))

    if not with_link_rows:
        return {
            "found_count": 0,
            "inserted_count": 0,
            "duplicate_count": 0,
            "inserted_ids": [],
            "matched_ids": [],
            "calenders": [],
        }

    inserted_ids: list[int] = []
    matched_rows: list[dict[str, Any]] = []

    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            ensure_calenders_table(cur)
            cur.execute("LOCK TABLE calenders IN SHARE ROW EXCLUSIVE MODE")

            lookup_links = _expand_link_aliases(all_links)
            cur.execute(
                """
                SELECT id, calender_name, calender_link
                FROM calenders
                WHERE calender_link = ANY(%s)
                   OR RTRIM(calender_link, '/') = ANY(%s)
                ORDER BY id ASC
                """,
                (lookup_links, lookup_links),
            )
            existing_rows = [dict(r) for r in cur.fetchall()]
            existing_keys = {
                _canonical_link_key(r["calender_link"])
                for r in existing_rows
                if r.get("calender_link")
            }

            new_rows = [
                row for link, row in zip(all_links, with_link_rows)
                if _canonical_link_key(link) not in existing_keys
            ]

            inserted_rows: list[dict[str, Any]] = []
            if new_rows:
                sync_calenders_id_sequence(cur)
                inserted_rows = [
                    dict(r)
                    for r in execute_values(
                        cur,
                        """
                        INSERT INTO calenders (calender_name, calender_link)
                        VALUES %s
                        ON CONFLICT (calender_link)
                        WHERE calender_link IS NOT NULL AND calender_link <> ''
                        DO NOTHING
                        RETURNING id, calender_name, calender_link
                        """,
                        new_rows,
                        fetch=True,
                    )
                ]
                inserted_ids.extend(int(r["id"]) for r in inserted_rows)

            matched_rows = sorted(
                existing_rows + inserted_rows,
                key=lambda r: int(r["id"]),
            )

    inserted_count = len(inserted_ids)
    duplicate_count = max(0, len(with_link_rows) - inserted_count)

    return {
        "found_count": len(with_link_rows),
        "inserted_count": inserted_count,
        "duplicate_count": duplicate_count,
        "inserted_ids": inserted_ids,
        "matched_ids": [int(r["id"]) for r in matched_rows],
        "calenders": matched_rows,
    }


def list_calenders(limit: int = 500) -> list[dict[str, Any]]:
    """Returns stored rows from `calenders` (or [] if the table does not exist yet)."""
    with get_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT to_regclass('calenders') AS tbl")
        row = cur.fetchone()
        if not row or not row.get("tbl"):
            return []
        cur.execute(
            """
            SELECT id, calender_name, calender_link
            FROM calenders
            ORDER BY id ASC
            LIMIT %s
            """,
            (limit,),
        )
        return [dict(r) for r in cur.fetchall()]
