# PLACEZA implementation update — 17 December 2026

## Changes made in this update

### Requirement search and result scoping
- Added a natural-language requirement form to the homepage for authenticated users.
- The homepage submits the text to `POST /api/requirements`.
- After submission, the app opens the results page with the returned requirement ID.
- The matching results page now loads `GET /api/requirements/{id}` when a requirement ID is supplied. This prevents old matches from previous searches from being mixed into the current search results.
- The existing all-requirements `/api/matches` view remains available when no requirement ID is supplied.

### Matching engine
- Enforces the requested city as an eligibility rule (Bengaluru/Bangalore spellings normalize to the same city).
- Keeps property category, transaction type, and property type strict. A villa requirement cannot return an apartment.
- Keeps locality and budget strict when the corresponding field is marked mandatory.
- When locality is optional, ranks known adjacent Bengaluru localities ahead of other localities using the project's curated locality adjacency graph. The result explains locality hops; it does not claim a distance in kilometres.
- When budget is optional, keeps over/under-budget properties as lower-ranked alternatives and explicitly states the budget difference instead of discarding every result outside a fixed 50%–150% band.
- Keeps minimum area strict only when marked mandatory; otherwise it contributes a score penalty.
- Uses requested amenities as soft ranking preferences.
- Keeps the minimum relevance score threshold and exact-before-close ordering.
- Existing unique constraint on `(requirement_id, property_id)` and API-level deduplication remain in place.

## Verification performed in this environment

- Python `compileall` for backend application modules: passed (from the previous implementation pass).
- Full backend pytest suite: **43 passed, 0 failed**. Test collection was unblocked by making the system-provided `bcrypt` 4.2.0 package available to the active Python environment. The repository's `backend/requirements.txt` currently specifies `bcrypt==5.1.0`, so a clean install against the exact pinned requirements still needs to be verified on a network-enabled machine. No password hashing logic was bypassed or mocked.
- Frontend Node tests: **7 passed, 0 failed**.
- Backend runtime health endpoint: **passed**; `/api/health` returned `status: ok` and `database_connected: true` against a temporary copy of the project database.
- Frontend production build: **blocked / not verified**. The archived `node_modules` contains Windows Rollup native binaries, while this test environment is Linux and lacks `@rollup/rollup-linux-x64-gnu`. Offline `npm ci` cannot fetch the missing optional platform package because this environment has no network access. This is an environment/dependency mismatch; it is not evidence that the application source builds successfully.
- Browser walkthrough: **blocked / not completed**. Chromium is installed, but browser navigation to the local app/API is blocked by the execution environment (`ERR_BLOCKED_BY_ADMINISTRATOR`). The frontend dev server also cannot start until the Linux Rollup package is installed. No end-to-end UI behavior is claimed as verified.

## Remaining verification steps

1. On a network-enabled development machine, install the backend dependencies from `backend/requirements.txt` and rerun `python -m pytest -q backend/tests`. Confirm that the pinned bcrypt version resolves and all 43 tests pass.
2. In `frontend/`, run `npm ci` (which should install the correct OS-specific optional Rollup package), then `npm run build`.
3. Start the backend and frontend locally and complete a real browser walkthrough: registration/login, homepage natural-language requirement submission, exact/close match ordering, scoped results for consecutive searches, mandatory budget/locality behavior, and seller approval/rejection with protected-field disclosure checks.
4. Keep all seeded sample listings clearly labelled as fictional demo data; this test pass does not verify real property listings or ownership.

## Safety and disclosure
- Seller approval and protected-field disclosure logic were not intentionally changed.
- This update does not claim that listing ownership or legal documents are verified.
