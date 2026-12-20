# PLACEZA – Project Completion Report

## 1. Executive Summary

**PLACEZA – A Multi-Agent AI System for Real Estate** is an academic EDP modular monolithic web application built for property discovery and consent-driven disclosure in **Bengaluru, India**. It combines a **React 19 + Vite 6** frontend (17 pages), a **Python 3.14.11 + FastAPI + SQLAlchemy** backend (14 API groups), a **12-table SQLite database**, a **Central AI Coordinator**, and **six specialized AI agents** supporting Google Gemini (`google-genai`) with deterministic fallback.

## 2. Problem Statement & Objectives

- **Problem:** Online real estate portals frequently expose owner/tenant contact details prematurely, mix incompatible sale/rent or residential/commercial results, and lack structured auditability for disclosure consent.
- **Proposed System:** Customers describe requirements in plain English; PLACEZA extracts structured criteria, enforces mandatory constraints, ranks **Exact Matches** before **Close Matches**, routes opportunities to authorized sellers/landlords/brokers, and unlocks restricted property fields in the backend **only** after explicit seller acceptance.

## 3. Architecture & Technology Stack

- **Frontend:** React 19, Vite 6, React Router 7, responsive CSS dark theme (`frontend/`).
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.1, PyJWT, bcrypt, `google-genai`, `pypdf` (`backend/`).
- **Database:** SQLite (`backend/data/placeza.db`) with `PRAGMA foreign_keys=ON`.
- **AI Layer:** `CentralAICoordinator` routing across 6 dedicated agent modules inside the backend.

## 4. Security Mechanisms Implemented

- `bcrypt` password hashing (never plaintext).
- JWT session tokens with `token_version` invalidation on `/api/auth/logout`.
- Server-side RBAC for all 6 roles (`buyer`, `seller`, `tenant`, `landlord`, `broker`, `admin`).
- Backend-enforced `DisclosureRecord` gate filtering restricted fields on `/properties`, `/search`, `/compare`, and `/matches`.
- Private document upload storage (`backend/private_uploads/`) outside public frontend paths with extension and 5 MB size checks.
- Immutable `audit_logs` and `ai_activity_logs` tracking security and AI events.

## 5. Limitations & Future Enhancements

- **Live Gemini Execution:** Requires a user-supplied `GEMINI_API_KEY` in `.env`. Without it, PLACEZA operates cleanly via deterministic backend logic.
- **Sample Data:** Seeded Bengaluru listings are fictional academic data; production deployment would require authoritative RERA/Khata verification APIs.
- **Future Enhancements:** Real-time WebSocket notifications, map-based geospatial radius filtering, and PostgreSQL migration for multi-user cloud hosting.
