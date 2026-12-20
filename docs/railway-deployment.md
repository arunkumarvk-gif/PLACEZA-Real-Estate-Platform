# PLACEZA Railway Deployment Guide

This guide deploys the frontend, FastAPI backend, and PostgreSQL as separate Railway services.

## 1. Before deploying

- Confirm that this GitHub repository contains the version of PLACEZA you intend to publish. The local Windows folder is separate from GitHub.
- Create a Railway project and connect this repository.
- Add a Railway PostgreSQL database service.
- Do not upload a local SQLite database to GitHub or use SQLite as the production database.

## 2. PostgreSQL service

Add a PostgreSQL service in the Railway project. In the backend service variables, reference its connection string:

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
```

If the PostgreSQL service has a different Railway service name, replace `Postgres` with that exact service name.

## 3. Backend service

Create a service from the same repository and set its root directory to `/backend`.

- Build command: `pip install -r requirements.txt`
- Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Healthcheck path: `/api/health`

Set these backend variables:

```env
APP_NAME=PLACEZA
APP_ENV=production
DATABASE_URL=${{Postgres.DATABASE_URL}}
JWT_SECRET_KEY=<unique-random-secret-at-least-32-characters>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=720
FRONTEND_ORIGINS=https://<your-frontend-domain>
UPLOAD_DIR=/app/data/private_uploads
SEED_DEMO_DATA=false
GEMINI_API_KEY=<your-gemini-key-if-used>
GEMINI_MODEL=gemini-2.5-flash
```

Generate a unique secret for `JWT_SECRET_KEY`; do not use the example/default development value. Keep Gemini credentials only in the backend service. Do not prefix secrets with `VITE_`.

### Persistent uploaded documents

Add a Railway Volume to the backend service and mount it at:

```text
/app/data
```

The `UPLOAD_DIR` variable above stores private uploaded documents inside that volume. Without a persistent volume, files stored on the container filesystem can be lost when the service is redeployed or replaced.

## 4. Frontend service

Create another service from the same repository and set its root directory to `/frontend`.

- Build command: `npm ci && npm run build`
- Output directory: `dist`
- Set the frontend service variable below before building:

```env
VITE_API_BASE_URL=https://<your-backend-domain>/api
```

Publish the frontend using Railway's static website deployment option if available for the selected service, with SPA fallback/rewrite to `index.html`. If you use a Node-based static server instead, configure it to serve the `dist` directory and fall back to `index.html` for client-side routes.

After the frontend domain is generated, update the backend's `FRONTEND_ORIGINS` to the exact HTTPS frontend origin (scheme + hostname, no path), then redeploy the backend.

## 5. Database migration notes

The PostgreSQL baseline migration creates the current ORM schema on a new PostgreSQL database. The historical SQLite-specific migration steps are marked as no-ops on PostgreSQL; they remain active for the legacy SQLite upgrade path.

The backend start command runs `alembic upgrade head` before starting Uvicorn. If migration fails, the service should fail to start rather than serve requests against an incomplete schema.

Important limitations:
- The PostgreSQL baseline is for a fresh PostgreSQL database. Do not point it at a populated database or stamp migration history manually without reviewing its schema and backup.
- This does not copy existing SQLite users, listings, requirements, matches, notifications, or documents into PostgreSQL.
- Uploaded document files are not moved by database migrations.
- Do not enable `SEED_DEMO_DATA` in production unless you deliberately want the fictional sample accounts and listings. The default is false.

## 6. Deployment verification

After all services deploy:

1. Open `https://<your-backend-domain>/api/health` and confirm the health response.
2. Open `https://<your-backend-domain>/docs` and confirm FastAPI documentation loads (disable publicly in a later hardening step if needed).
3. Open the frontend domain and test registration and login for each intended role.
4. Test a buyer requirement submission, exact/close results, seller response, and protected disclosure.
5. Upload a small permitted document, redeploy the backend, and confirm the document record and file remain available.
6. Check Railway logs for database, migration, CORS, and startup errors.

Do not regard a successful build as proof that the production workflow is correct. Test the deployed API and user journeys.

## 7. Security reminders

- Keep the GitHub repository private if public source visibility is not intentional.
- Never commit `.env`, database files, uploaded documents, or API keys.
- Use a unique production JWT secret and rotate it if exposed.
- Restrict CORS to the real frontend domain.
- Keep `SEED_DEMO_DATA=false` unless sample records are intentionally needed.
- Back up PostgreSQL and the uploaded-documents volume independently.
