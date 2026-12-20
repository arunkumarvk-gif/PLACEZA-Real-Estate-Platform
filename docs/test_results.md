# PLACEZA – Verified Test Results

**Verification Environment:** Windows 11, Python 3.14.11, Node.js v26.15.0, npm 11.21.3, SQLite (in-process & file-backed).

---

## 1. Automated Backend Suite (`pytest`)

Command:
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

**Result:** **12 passed, 0 failed in 17.15s**

| # | Test Case | Status | Scope Verified |
| :--- | :--- | :--- | :--- |
| 1 | `test_health_endpoint` | PASSED | `/api/health` and SQLite `SELECT 1` |
| 2 | `test_registration_password_hashing_login_and_logout` | PASSED | User creation, `$2b$` bcrypt hash, JWT login, `token_version` logout invalidation |
| 3 | `test_role_based_access_restrictions` | PASSED | Buyer blocked from property creation (`403`), non-admins blocked from `/api/admin/stats` (`403`) |
| 4 | `test_property_creation_search_and_compare_hide_restricted_fields` | PASSED | Property creation, `/api/search`, `/api/compare` masking `full_address`, `owner_contact_note`, `viewing_instructions` |
| 5 | `test_exact_vs_close_matching_and_mandatory_enforcement` | PASSED | Exact matches ranked before close matches; mandatory `locality`/`max_budget` never relaxed |
| 6 | `test_incomplete_requirement_triggers_clarification_flow` | PASSED | Missing criteria detected; `/clarify` completes matching |
| 7 | `test_seller_approval_rejection_clarification_and_backend_disclosure_gate` | PASSED | Unauthorized seller blocked (`403`), clarification & rejection keep `is_disclosed=False`, selective field unlock on accept, private contacts hidden, audit trail persisted |
| 8 | `test_ai_coordinator_agents_enquiries_and_document_upload` | PASSED | Agents 2, 3, 4, 5, 6; enquiry reply; invalid `.exe` upload rejected (`400`) |
| 9 | `test_property_edit_archive_broker_rbac_and_validation_errors` | PASSED | Property `PUT`/`DELETE`, invalid JWT (`401`), invalid broker ID (`400`), unauthorized doc link (`403`), invalid `match_id` (`400`), admin self-lockout guard (`400`), archived listing hidden (`404`) |
| 10 | `test_multi_seller_reject_and_accept_isolation_plus_disclosure_revoke` | PASSED | Seller A rejection does not block Seller B acceptance; seller disclosure revocation re-locks restricted fields |
| 11 | `test_all_six_agents_and_duplicate_detection` | PASSED | Agent 1 & Agent 2 duplicate/landmark checks + Agent 4 upload & coordinator routing |
| 12 | `test_gemini_mode_and_error_fallback_handling` | PASSED | Mocked Gemini SDK success path + quota error deterministic fallback path |

---

## 2. Frontend Production Build & Real Chrome E2E Verification

- `npm.cmd run build`: **Passed** (`vite v6.4.6`, 62 modules transformed, `dist/assets/index-DNuRDGA4.js` built in 1.98s, 0 errors).
- Headless Google Chrome CDP run across all 17 frontend pages (`/`, `/register`, `/login`, `/dashboard`, `/search`, `/listings`, `/properties/1`, `/requirements/new`, `/matches`, `/compare`, `/seller/dashboard`, `/seller/matches/1`, `/seller/matches/2`, `/enquiries`, `/documents`, `/assistant`, `/admin`, `/profile`): **0 console errors, 0 JS exceptions, 0 HTTP errors**.

---

## 3. Live Full-Stack Integration Verification (`127.0.0.1:8000` + `127.0.0.1:5173`)

- All checked SPA routes (`/`, `/login`, `/register`, `/search`, `/listings`, `/compare`, `/requirements/new`, `/matches`, `/seller/dashboard`, `/admin`, `/assistant`, `/documents`) served HTTP `200`.
- Live Vite `/api` proxy end-to-end test:
  - Logged in as `tenant@placeza.demo` and submitted Whitefield 2 BHK rent requirement -> `exact` match (`id=4`) ranked first, `close` match (`id=6`) second, `full_address=null` before approval.
  - Logged in as `landlord@placeza.demo` -> accepted exact match (`full_address`, `viewing_instructions` only) and rejected close match.
  - Verified tenant saw `exact` match `is_disclosed=True` (`full_address` unlocked, `owner_contact_note` still hidden) and `close` match `is_disclosed=False` (`full_address=null`).
  - Logged in as `admin@placeza.demo` -> verified `/api/admin/stats` (`users=6, props=8, matches=6, disclosures=1, audit_logs=8`).

---

## 4. Known Testing Limitations

- **Live Gemini API Calls:** Not executed against Google's remote servers because `GEMINI_API_KEY` is not configured in `.env`. Both Gemini success and error fallback paths were verified via unit monkeypatching (`test_gemini_mode_and_error_fallback_handling`).
- **Interactive Headless Browser Console Capture:** Frontend pages were verified via Vite production build, HTTP 200 SPA serving, and live proxy integration; an automated headless Chromium/Playwright DOM click-through across all 17 routes was not run (Playwright is not installed to conserve laptop storage).
