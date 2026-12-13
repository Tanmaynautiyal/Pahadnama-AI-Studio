# Wandering Uttarakhand AI Studio & Pahadnama

Semi-automated AI content creation studio and public-facing Himalayan journal for **Wandering Uttarakhand**.

## Stack

| Layer    | Tech                                          |
|----------|-----------------------------------------------|
| Studio   | React 19 + Vite + TypeScript (`frontend/`)    |
| Public   | React 19 + Vite + TypeScript (`website/`)     |
| Backend  | FastAPI (Python 3.12), SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 17                                 |

## Project Structure

```
backend/
  alembic/        # Database migrations (0001_initial .. 0006_journal)
  app/
    api/routes/   # HTTP route modules (thin controllers)
    core/         # config, database, security, logging, rate limiting
    models/       # SQLAlchemy ORM models
    schemas/      # Pydantic request/response schemas
    services/     # business logic (AI providers, stock, TTS, render, analytics, journal)
  tests/          # pytest suite
frontend/         # Wandering Uttarakhand AI Studio (port 5173)
website/          # Public Pahadnama Journal website (port 5174)
```

## Prerequisites

- Python 3.12+
- Node.js 20+ (with npm)
- PostgreSQL 17
- FFmpeg (bundled via `imageio-ffmpeg` or set `FFMPEG_PATH`)

## Setup

### 1. Environment

Copy `.env.example` to `backend/.env` and configure `DATABASE_URL`, `SECRET_KEY`, and `AI_ENCRYPTION_KEY`. Never commit `backend/.env`.

### 2. Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python run.py
```

- API docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/v1/health

### 3. Frontends

```powershell
cd frontend
npm ci
npm run dev         # AI Studio on http://localhost:5173
npm run dev:public  # Public Pahadnama website on http://localhost:5174
```

## Testing & Linting

```powershell
# Backend (requires a dedicated PostgreSQL database named tests...)
cd backend
.\venv\Scripts\python.exe -m ruff check app tests
.\venv\Scripts\python.exe -m pytest

# Frontends
cd frontend
npm run lint
npm run build
npm run build:public
```
