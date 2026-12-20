# PLACEZA – A Multi-Agent AI System for Real Estate

An academic Engineering Design Project (EDP) working prototype helping buyers, sellers, tenants, landlords, brokers, and administrators find and manage residential and commercial properties in **Bengaluru, India**, featuring **six specialized AI agents**, a **Central AI Coordinator**, and **backend-enforced seller approval before property disclosure**.

## Key Capabilities

- **Six Role-Based Workspaces:** Buyer, Tenant, Seller, Landlord, Broker, and Administrator.
- **Natural-Language Requirement Matching:** Submit plain-English requirements; mandatory rules (`transaction_type`, `property_category`, plus user-selected mandatory constraints) are strictly enforced and **Exact Matches** always appear before **Close Matches**.
- **Backend-Enforced Seller Approval & Disclosure Gate:** Exact street addresses, private owner notes, and viewing instructions remain hidden across search, listing details, comparison, and match endpoints until the authorized seller/landlord/broker explicitly accepts the match and chooses which fields to disclose. Clarification requests and rejections never unlock restricted data.
- **Central AI Coordinator & Six Agents:** Uses the official `google-genai` SDK inside the backend when `GEMINI_API_KEY` is set, and falls back transparently to deterministic backend logic when Gemini is unavailable.
- **React + Vite Frontend:** Responsive real-estate UI communicating with FastAPI through the configurable API base URL.

## Technology Stack

- **Frontend:** React 19, Vite 6, React Router 7, CSS (`frontend/`)
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, PyJWT, bcrypt, `google-genai`, `pypdf` (`backend/`)
- **Local database:** SQLite (`backend/data/placeza.db`)
- **Production database:** PostgreSQL on Railway

## Project Structure

```text
PLACEZA-Real-Estate-Platform/
├── backend/       # FastAPI application, AI agents, database and tests
├── frontend/      # React + Vite web application
├── docs/          # Architecture, API, setup, testing and deployment docs
├── .env.example   # Environment-variable template (no secrets)
├── .gitignore
└── README.md
```

## Quick Start

See [docs/setup.md](docs/setup.md) for local development instructions.

### 1. Start Backend (`http://127.0.0.1:8000`)

```powershell
cd backend
.\\.venv\\Scripts\\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Start Frontend (`http://127.0.0.1:5173`)

```powershell
cd frontend
npm.cmd run dev
```

On Windows PowerShell, use `npm.cmd` if `npm.ps1` is blocked by execution policy.

## Demo Accounts

Six sample role accounts are seeded on first local database initialization (`buyer@placeza.demo`, `tenant@placeza.demo`, `seller@placeza.demo`, `landlord@placeza.demo`, `broker@placeza.demo`, `admin@placeza.demo`). Set `DEMO_USER_PASSWORD` in your local `.env` (never commit `.env`). Reset demo credentials safely from `backend/`:

```powershell
python -m app.db.reset_demo
```

> **Academic Demonstration Notice:** Seeded Bengaluru listings are fictional sample entries created for academic testing and are never presented as real or legally verified properties.

## Documentation Index

- [Architecture Overview](docs/architecture.md)
- [Database Schema](docs/database.md)
- [REST API Reference](docs/api.md)
- [Local Setup & Environment Guide](docs/setup.md)
- [Testing Guide](docs/testing.md)
- [Final Audit Report](docs/final_audit_report.md)
- [User Manual](docs/user_manual.md)
- [Academic Demo Script](docs/demo_script.md)
- [Test Results](docs/test_results.md)
- [Project Completion Report](docs/project_completion_report.md)
- [Vercel Frontend Deployment](docs/vercel-deployment.md)
- [Railway Backend and PostgreSQL Deployment](docs/railway-deployment.md)

## Latest implementation update

See [docs/implementation_update_2026-12-17.md](docs/implementation_update_2026-12-17.md) for the latest homepage requirement search, requirement-scoped results, matching-engine changes, verification results, and remaining environment/data dependencies.

## Deployment architecture

- **Vercel:** React + Vite frontend (`frontend/`)
- **Railway:** FastAPI backend (`backend/`)
- **Railway:** PostgreSQL database

Follow the Vercel and Railway deployment guides above. Production requires a unique strong `JWT_SECRET_KEY`, an explicit `FRONTEND_ORIGINS`, a PostgreSQL `DATABASE_URL`, and a persistent Railway volume for uploaded documents. Production schema changes are applied by Alembic during the backend deploy; automatic demo seeding is disabled by default.
