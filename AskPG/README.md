# AskPG

A local conversational Q&A web app built with Python, FastAPI, `pg8000`, and the Google Gemini (`google-genai`) SDK that lets you query a PostgreSQL database in plain English. On startup, it introspects your live database schema and uses Gemini Function Calling to translate follow-up-aware questions into validated, read-only SQL (`SELECT`/`WITH`) executed inside read-only transactions with a 5-second timeout and 50-row cap. Results are grounded strictly in live query output and rendered in a minimalist dark-mode chat interface with formatted Markdown tables, lists, and clickable links.

## Project Structure

- `app/config.py` — Environment configuration loaded from `.env`.
- `app/db.py` — Pure-Python `pg8000` schema introspection and safe read-only SQL execution.
- `app/gemini_service.py` — `google-genai` client, live-schema `system_instruction`, and per-session chat memory.
- `app/main.py` — FastAPI server (`lifespan` introspection, `/api/chat`, static frontend serving).
- `static/` — Minimalist dark-mode chat UI (`index.html`, `styles.css`, `app.js`) with `marked` + `DOMPurify`.

## Quick Start (PowerShell)

```powershell
Copy-Item .env.example .env
# Edit .env with your GEMINI_API_KEY and PostgreSQL credentials

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

## Event recommendations and ticket prices

With the San Francisco `public.events` calendar, ask “Suggest networking events in San Francisco after 6 pm” or open **Find events**. The form queries PostgreSQL directly and adds results to the current chat for follow-ups. Enter comma-separated interests to search for any of them. The inclusive date and daily time filters apply to event start times. Set `EVENT_TIMEZONE` to the calendar's IANA time zone. The default is `America/Los_Angeles`.

The search ranks title matches above description matches and favors events with a listed price within each relevance level. It matches performances by title, date, start time, region and venue or organizer information. Different registration domains appear together on one card. Prices come from the stored listings and optional seller quotes. They reflect the recorded dates and may change at checkout.

### Additional seller quotes

Run [sql/event_offers.sql](sql/event_offers.sql) once in the calendar database to enable additional quotes. The app works with the existing calendar alone. The application uses read-only transactions for both event searches and chat queries.

For each seller, your data importer can store a row in `public.event_offers` with the matching `events.id` as `event_id`, the direct `booking_url`, `ticket_type`, three-letter `currency`, per-ticket `price`, mandatory `fees`, `available`, `checked_at` and optional `valid_until`. Use zero for confirmed zero fees and NULL for undisclosed fees. Update an existing quote by its event ID, booking URL, ticket type and currency. The app reads stored quotes on each search. It has no background seller feed.

AskPG compares the same ticket category and currency across distinct sites. It shows the difference from the next lowest site, uses total prices when all fees are known and labels base-price comparisons when fees are unknown. Mixed fee information, ties and single prices do not produce a savings claim.

Run the offline tests with `python -m unittest discover -s tests -v`.
