# PLACEZA Architecture

PLACEZA uses a **modular monolithic architecture** split cleanly into `frontend/`, `backend/`, and `docs/`.

## System Overview

```text
React + Vite Frontend (127.0.0.1:5173)
        │  /api/* (Vite dev proxy + CORS)
        ▼
FastAPI Modular Monolith (127.0.0.1:8000)
 ├── api/          -> 14 REST route modules (/auth, /properties, /requirements, /matches, /seller-responses, /disclosures, ...)
 ├── core/         -> Settings (.env), bcrypt password hashing, PyJWT token generation/revocation
 ├── services/     -> RBAC guards, disclosure gatekeeper, deterministic matching engine, audit logging
 ├── agents/       -> Central AI Coordinator + 6 specialized agent modules + google-genai wrapper
 └── db/           -> SQLAlchemy 2.1 ORM models (12 tables), SQLite FK pragmas, sample Bengaluru seeder
```

## Python 3.14.11 Dependency Decisions

- **`PyJWT` + `bcrypt` instead of `python-jose` / `passlib`:** `passlib` relies on legacy stdlib `crypt` (removed in Python 3.13+) and exhibits version mismatches with modern `bcrypt>=4.1`. Using `bcrypt` directly with `PyJWT` is lightweight, actively maintained, and has prebuilt Python 3.14 wheels.
- **`google-genai` instead of deprecated `google-generativeai`:** Uses the official current Google Gen AI SDK (`from google import genai`) strictly inside the backend.
- **Graceful Deterministic Fallback:** Every AI agent pairs deterministic Python logic (matching, duplicate checks, price stats, PDF/text parsing, enquiry counts) with optional Gemini enhancement. If `GEMINI_API_KEY` is absent or unreachable, agents return `provider: "deterministic_fallback"` honestly instead of pretending Gemini succeeded.

## Security & Disclosure Enforcement

1. **Restricted Property Fields:** `full_address`, `owner_contact_note`, and `viewing_instructions` are never included in customer responses unless a `DisclosureRecord` for that `(match_id, customer_id)` has `is_disclosed=True` and `PropertyMatch.status == "accepted"`.
2. **Clarification & Rejection Safety:** Requesting clarification or rejecting a match explicitly sets `is_disclosed=False` and clears `approved_fields_json`.
3. **Private Uploads:** Documents uploaded to `/api/documents/upload` are saved with UUID filenames in `backend/private_uploads/` outside `frontend/`.
4. **Session Invalidation:** Calling `POST /api/auth/logout` increments `User.token_version`, immediately invalidating prior JWTs.
