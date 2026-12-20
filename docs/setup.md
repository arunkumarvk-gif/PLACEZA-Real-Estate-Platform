# PLACEZA Local Setup Guide

## Prerequisites

- **Python 3.14+** (`python --version`)
- **Node.js LTS & npm** (`node --version`, `npm.cmd --version`)

## 1. Environment Variables

Copy `.env.example` to `.env` in the project root (`placeza/.env`):

```powershell
Copy-Item .env.example .env
```

Optional: add your real `GEMINI_API_KEY` and `DEMO_USER_PASSWORD` inside `.env` (never commit `.env` or place API keys/passwords in `frontend/`). If `GEMINI_API_KEY` is left unset, PLACEZA automatically uses deterministic fallback mode for matching, summaries, and Q&A.

To reset the 6 demo accounts safely at any time (or pass `--fresh` to drop and re-seed a clean database):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.db.reset_demo
```

## 2. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Start the FastAPI backend (automatically creates `backend/data/placeza.db` and seeds sample Bengaluru listings on first boot):

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## 3. Frontend Setup

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open **`http://127.0.0.1:5173`** in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.
