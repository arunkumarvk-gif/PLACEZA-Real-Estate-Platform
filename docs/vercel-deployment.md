# PLACEZA Vercel Frontend Deployment Guide

This guide deploys the React + Vite frontend to Vercel while keeping the FastAPI backend and PostgreSQL database on Railway. The production frontend uses one public origin: `https://placeza.vercel.app`.

## 1. Deployment architecture

- Vercel: React + Vite frontend (`frontend/`) and same-origin API proxy.
- Railway: FastAPI backend (`backend/`).
- Railway: PostgreSQL database.

Visitors use the Vercel domain for both the website and API requests. Vercel forwards `/api/*` requests to Railway without exposing a separate backend origin in browser requests. Do not deploy FastAPI as a Vercel static site or move the production database to Vercel.

## 2. Before you start

Confirm that the Railway backend service is deployed and has a public HTTPS domain. Test:

```text
https://placeza-real-estate-platform-production.up.railway.app/api/health
```

The response should report `"status": "ok"` and `"database_connected": true`.

The `frontend/vercel.json` configuration must contain both:
1. An external rewrite from `/api/:path*` to the Railway backend's `/api/:path*` endpoint.
2. The SPA fallback rewrite to `/index.html` after the API rewrite.

The API rewrite must appear first so API requests are not captured by the SPA fallback.

## 3. Import the GitHub repository into Vercel

1. Sign in at https://vercel.com/.
2. Choose **Add New → Project**.
3. Import `arunkumarvk-gif/PLACEZA-Real-Estate-Platform` from GitHub.
4. Set **Root Directory** to `frontend`.
5. Confirm the framework preset is **Vite**.
6. Use these build settings:

| Setting | Value |
|---|---|
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |

The repository contains `frontend/package-lock.json`; `npm ci` installs the locked dependency versions.

## 4. Configure the same-origin API proxy

In Vercel **Project → Settings → Environment Variables**, set:

| Name | Value |
|---|---|
| `VITE_API_BASE_URL` | `/api` |

Set it for Production and Preview. This is public frontend configuration, not a secret. Never put JWT secrets, database URLs, or Gemini API keys in a `VITE_` variable.

The frontend calls relative paths such as `/api/auth/login`. Vercel forwards those requests to:

```text
https://placeza-real-estate-platform-production.up.railway.app/api/...
```

The browser continues to show the Vercel origin, for example `https://placeza.vercel.app/api/health`.

## 5. Configure Railway CORS

Set Railway backend `FRONTEND_ORIGINS` to the exact public frontend origin:

```text
https://placeza.vercel.app
```

Do not include a path or trailing slash. If you later attach a custom domain, add its exact HTTPS origin too. Save and redeploy the Railway backend after changing this setting.

Keep `DATABASE_URL` pointing to Railway PostgreSQL. Never expose it in Vercel.

## 6. Verify the deployment

1. Open `https://placeza.vercel.app`; confirm the landing page loads.
2. Open `https://placeza.vercel.app/login`, refresh, and confirm it does not return a 404.
3. Open `https://placeza.vercel.app/api/health`; confirm the response reports `status: ok` and `database_connected: true`.
4. Test property search and listing details through the Vercel domain.
5. Test registration, login, and authenticated workflows only with an approved test account.
6. Check Vercel deployment logs and Railway application logs if anything fails.

A successful Vercel build proves only that the frontend compiled. It does not prove that the Railway API, database, authentication, uploads, or user journeys work.

## 7. Common problems

- **Frontend loads but API requests fail:** verify `VITE_API_BASE_URL=/api`, confirm the API rewrite appears before the SPA fallback, and inspect Railway logs.
- **Direct route refresh returns 404:** confirm Root Directory is `frontend` and `frontend/vercel.json` is included in the deployed commit.
- **Health endpoint reports database disconnected:** inspect Railway `DATABASE_URL` and PostgreSQL service status; do not create or delete tables manually.
- **Login works but later requests fail:** inspect browser Network/Console and Railway logs for authorization or application errors.

## 8. Custom domain

The current production domain is `https://placeza.vercel.app`. A custom domain can be added later in Vercel **Settings → Domains**. Follow the DNS records Vercel displays, then add the custom domain's exact HTTPS origin to Railway `FRONTEND_ORIGINS`. The API proxy continues to work on the custom domain.

## Security and data notes

- Keep database URLs, JWT secrets, and Gemini API keys only in Railway backend variables.
- Keep `SEED_DEMO_DATA=false` unless fictional sample records are deliberately required.
- Railway PostgreSQL and the backend uploaded-documents volume need independent backups.
- The existing SQLite development database is not automatically copied to Railway PostgreSQL.
- The GitHub repository is public. If source-code visibility is not intentional, change repository visibility to private.
