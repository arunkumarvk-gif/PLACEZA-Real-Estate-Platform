# PLACEZA Testing Guide

## Automated Backend Tests (`pytest`)

Run the isolated FastAPI + SQLite test suite from the project root or `backend/`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -v
```

### Covered Scenarios (`backend/tests/test_api_endpoints.py`)

1. Health endpoint (`GET /api/health`) and SQLite connectivity.
2. User registration, bcrypt password hashing (never plaintext), login, and logout token invalidation.
3. Role-based access restrictions across Buyer, Tenant, Seller, Landlord, Broker, and Admin endpoints.
4. Property creation, editing, archiving, search, and side-by-side comparison masking restricted fields.
5. Natural-language requirement parsing, Exact vs Close match ordering, and strict mandatory criteria enforcement (never mixing `sale`/`rent` or `residential`/`commercial`).
6. Incomplete requirement clarification loop.
7. Seller acceptance (field-level disclosure), rejection (blocked disclosure), clarification request (does not approve disclosure), disclosure revocation, cross-customer isolation, multi-seller accept+reject independence, private contact protection, and audit logging.
8. Central AI Coordinator routing across all 6 specialized agents, duplicate listing detection, document upload validation, and mocked Gemini success vs error fallback behavior.

## Frontend Build Verification

```powershell
cd frontend
npm.cmd run build
```
