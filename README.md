# Desk — Unified AskPG & Data_Extractor Workspace

This project runs two **FastAPI** applications inside a single **Uvicorn** process via [`gateway.py`](gateway.py) on port `8000`, backed by a shared **PostgreSQL** database:

- **`Data_Extractor`** (`/data-extractor`) — Extracts event listings from public URLs (`httpx` + headless Playwright Chromium), stores normalized records in PostgreSQL (`events` and `calenders` tables), concurrently enriches detail pages, and exports reports in `.xlsx`, `.csv`, `.json`, `.pdf`, or per-event `.zip`.
- **`AskPG`** (`/askpg`) — Conversational PostgreSQL Q&A web app using Google Gemini (`google-genai`) function calling and read-only `pg8000` queries to answer plain-English questions about the stored database tables.

---

## Project Structure

```text
Desk/ (D:\g)
├── gateway.py                  # Unified FastAPI + Uvicorn entrypoint (0.0.0.0:8000)
├── .gitignore
├── .venv/                      # Shared Python virtual environment
├── AskPG/
│   ├── askpg_app/              # FastAPI app, config, pg8000 DB layer, Gemini service
│   ├── static/                 # Dark-mode chat UI
│   ├── .env.example            # AskPG environment template
│   ├── requirements.txt
│   └── README.md
└── Data_Extractor/
    ├── run.py                  # Standalone Uvicorn entrypoint for Data_Extractor
    ├── extractor_app/          # FastAPI app, scrapers, exporters, DB pool & migrations
    ├── migrations/             # SQL migrations (001_create_events_table.sql, 002_widen_events_columns.sql)
    ├── static/                 # Unified extraction & export UI
    ├── .env.example            # Data_Extractor environment template
    ├── requirements.txt
    └── README.md
```

---

## Prerequisites

- **Python 3.10+** (tested with Python 3.11+)
- **PostgreSQL 13+** running locally (or an accessible PostgreSQL host)
  - The configured DB user needs `CREATEDB` / access to the `postgres` database so `Data_Extractor` can automatically create the target database on first run (or create the database manually beforehand).
- **Google Gemini API key** (`GEMINI_API_KEY`) for **AskPG**
- **Internet access** for dependency/browser setup, scraping public URLs, and calling the Gemini API

---

## First-Time Setup (Windows PowerShell)

Run these commands from the workspace root (`D:\g`):

### 1. Create and Activate the Shared Virtual Environment

```powershell
cd D:\g
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` first, or call `.\.venv\Scripts\python.exe` directly.

### 2. Install Python Dependencies and Playwright Chromium

```powershell
python -m pip install --upgrade pip
python -m pip install -r AskPG\requirements.txt -r Data_Extractor\requirements.txt
python -m playwright install chromium
```

*(On Linux servers, run `python3 -m playwright install chromium --with-deps`.)*

### 3. Configure Environment Variables (`.env`)

Create `.env` files in **both** sub-projects from their `.env.example` templates and ensure both point to the **same** PostgreSQL database:

1. **`Data_Extractor\.env`**

   ```powershell
   Copy-Item Data_Extractor\.env.example Data_Extractor\.env
   ```

   Edit `Data_Extractor\.env`:

   ```dotenv
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=popular events in san francisco
   DB_USER=postgres
   DB_PASSWORD=your_postgres_password
   ```

   > `DB_HOST`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` must all be non-empty.

2. **`AskPG\.env`**

   ```powershell
   Copy-Item AskPG\.env.example AskPG\.env
   ```

   Edit `AskPG\.env`:

   ```dotenv
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash

   PGHOST=localhost
   PGPORT=5432
   PGDATABASE=popular events in san francisco
   PGUSER=postgres
   PGPASSWORD=your_postgres_password

   # Optional overrides
   # MAX_SQL_ROWS=50
   # SQL_STATEMENT_TIMEOUT_MS=5000
   ```

### 4. Verify PostgreSQL Is Running

- **Windows (PowerShell)**:
  ```powershell
  Get-Service postgresql*
  ```
- **Linux / macOS**:
  ```bash
  pg_isready -h localhost -p 5432
  ```

---

## How to Run

### Option 1: Run Both Apps Together via `gateway.py` (Recommended)

From `D:\g` with the shared `.venv` activated:

```powershell
python gateway.py
```

Or run via Uvicorn directly:

```powershell
python -m uvicorn gateway:app --host 0.0.0.0 --port 8000
```

What happens on startup:
1. `extractor_app` lifespan runs **first** — ensures the PostgreSQL database exists and applies SQL migrations in `Data_Extractor/migrations/`.
2. `askpg_app` lifespan runs **second** — introspects the live PostgreSQL schema and initializes the Gemini chat service.

Open in your browser *(on Windows use `localhost` or `127.0.0.1`, not `0.0.0.0`)*:
- **Root redirect (`307` → `/askpg/`)**: `http://localhost:8000/`
- **AskPG UI**: `http://localhost:8000/askpg/`
- **Data_Extractor UI**: `http://localhost:8000/data-extractor/`

---

### Option 2: Run Each Project Standalone

If you only need one application on port `8000`:

- **Run `Data_Extractor` only** (from `D:\g\Data_Extractor`):
  ```powershell
  cd D:\g\Data_Extractor
  ..\.venv\Scripts\Activate.ps1
  python run.py
  ```
  Open `http://localhost:8000/`.

- **Run `AskPG` only** (from `D:\g\AskPG`):
  ```powershell
  cd D:\g\AskPG
  ..\.venv\Scripts\Activate.ps1
  uvicorn askpg_app.main:app --host 127.0.0.1 --port 8000
  ```
  Open `http://127.0.0.1:8000/`. *(Requires the target PostgreSQL database to already exist.)*

---

## Key Endpoints (When Running `gateway.py`)

| App | Method | Path | Purpose |
| :--- | :--- | :--- | :--- |
| Gateway | `GET` | `/` | Redirects (`307`) to `/askpg/` |
| AskPG | `GET` | `/askpg/` | Chat UI |
| AskPG | `GET` | `/askpg/health` | Readiness probe |
| AskPG | `POST` | `/askpg/api/chat` | Conversational SQL Q&A (`{ session_id, message }`) |
| Data_Extractor | `GET` | `/data-extractor/` | Extractor & Export UI |
| Data_Extractor | `GET` | `/data-extractor/api/health` | PostgreSQL connectivity & event count |
| Data_Extractor | `GET` | `/data-extractor/api/events` | List stored events (`?limit=500`) |
| Data_Extractor | `GET` | `/data-extractor/api/calenders` | List stored calendar URLs |
| Data_Extractor | `POST` | `/data-extractor/api/pipeline/run` | Stream NDJSON extraction + enrichment progress |
| Data_Extractor | `POST` | `/data-extractor/api/export/{fmt}` | Export `xlsx`, `csv`, `json`, or `pdf` (`summary` or `individual` ZIP) |

---

## Troubleshooting

- **Missing env error (`DB_PASSWORD`, `GEMINI_API_KEY`, etc.)**: Ensure both `Data_Extractor\.env` and `AskPG\.env` exist and have non-empty credentials.
- **PostgreSQL startup failure**: Confirm PostgreSQL is running at `localhost:5432` and the credentials in both `.env` files match.
- **Playwright `Executable doesn't exist`**: Run `python -m playwright install chromium` in the active `.venv`.
- **`AskPG` doesn't see newly created tables (e.g., `calenders`)**: `AskPG` introspects the database schema once at startup; restart `gateway.py` after new tables are created.
- **Port `8000` already in use**: Run `python -m uvicorn gateway:app --host 0.0.0.0 --port 8001` and open `http://localhost:8001/`.
