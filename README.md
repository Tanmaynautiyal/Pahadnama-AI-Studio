# Pahadnama AI Studio

AI-powered studio for the Wandering Uttarakhand project.

## Stack

| Layer    | Tech                                          |
|----------|-----------------------------------------------|
| Frontend | React 19 + Vite + TypeScript                  |
| Backend  | FastAPI (Python 3.12), SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 17                                 |

## Project structure

```
backend/
  app/
    api/routes/   # HTTP route modules (thin controllers)
    core/         # config, database, logging
    models/       # SQLAlchemy ORM models
    schemas/      # Pydantic request/response schemas
    services/     # business logic (no HTTP concerns)
    main.py       # FastAPI app factory
  tests/          # pytest suite
  venv/           # Python virtual environment (not committed)
frontend/         # React + Vite + TypeScript app
```

## Prerequisites

- Python 3.12+
- Node.js 20+ (with npm)
- PostgreSQL 17
- FFmpeg (for media processing features)

## Setup

### Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example .env   # then edit values
uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

- App: http://localhost:5173

### Environment

Copy `.env.example` to `backend/.env` and fill in values. Never commit `.env`.
