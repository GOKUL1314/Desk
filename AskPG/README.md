# AskPG

A local conversational Q&A web app built with Python, FastAPI, `pg8000`, and the Google Gemini (`google-genai`) SDK that lets you query a PostgreSQL database in plain English. On startup, it introspects your live database schema and uses Gemini Function Calling to translate follow-up-aware questions into validated, read-only SQL (`SELECT`/`WITH`) executed inside read-only transactions with a 5-second timeout and 50-row cap. Results are grounded strictly in live query output and rendered in the Ask AI chat with formatted Markdown tables, lists, and clickable links.

## Project Structure

- `askpg_app/config.py` — Environment configuration loaded from `.env`.
- `askpg_app/db.py` — Pure-Python `pg8000` schema introspection and safe read-only SQL execution.
- `askpg_app/gemini_service.py` — `google-genai` client, live-schema `system_instruction`, and per-session chat memory.
- `askpg_app/main.py` — FastAPI server (`lifespan` introspection, `/api/chat`, static frontend serving).
- `static/` — Discover, Ask AI, and Saved views with `marked` and `DOMPurify`.

## City backgrounds

[`locations.json`](static/cities/locations.json) sets the permanent picker order and each location's IANA time zone. These options stay visible even when no events are scheduled. AskPG also includes other popular regions from the calendar. Both the picker and the server read this file, so restart FastAPI after changing it.

Discover uses local WebP photographs from `static/cities/`. The camera button opens the current photo's source, photographer, and license. The individual photos retain the licenses listed in [photos.json](static/cities/photos.json). The app loads the selected photo on demand and restores the city from browser storage.

To add a city, use a licensed landscape photo and match its filename to the normalized region name, for example `new-york.webp`. Add a `new-york` entry to the catalog with the original title, author, source URL, license, license URL, and CSS `position` for cropping. Check the crop on both a narrow phone and a desktop. Spelling aliases live in `cityPhotoKey()` in `static/app.js`. Unmapped locations use `default.webp`, and the glass background still works if an image is missing.

## Quick Start (PowerShell)

```powershell
Copy-Item .env.example .env
# Edit .env with your GEMINI_API_KEY and PostgreSQL credentials

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

uvicorn askpg_app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.


when the file location changes
deactivate
Remove-Item -Recurse -Force .venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
