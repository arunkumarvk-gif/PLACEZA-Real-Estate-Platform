# PLACEZA Vercel Frontend Deployment Guide

This guide deploys only the React + Vite frontend to Vercel. The FastAPI backend and PostgreSQL database remain on Railway.

## 1. Deployment architecture

- Vercel: React + Vite frontend (`frontend/`)
- Railway: FastAPI backend (`backend/`)
- Railway: PostgreSQL database

Do not deploy the FastAPI backend as a Vercel static site. Do not move or upload the production database to Vercel.

## 2. Before you start

Confirm that the Railway backend service is deployed and has a public HTTPS domain. Test:

```text
https://<your-railway-backend-domain>/api/health
```

The response should report `"status": "ok"` and `"database_connected": true`. A reachable page alone is not enough if the database reports disconnected.

The Vercel SPA rewrite is already configured in `frontend/vercel.json` so React Router routes can be refreshed directly.

## 3. Import the GitHub repository into Vercel

1. Sign in at https://vercel.com/.
2. Choose **Add New → Project**.
3. Import `arunkumarvk-gif/PLACEZA-Real-Estate-Platform` from GitHub.
4. In project configuration, set **Root Directory** to `frontend`.
5. Confirm the framework preset is **Vite**.
6. Use these build settings:

| Setting | Value |
|---|---|
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |

The repository contains `frontend/package-lock.json`; `npm ci` installs the locked dependency versions.

## 4. Set the frontend API address

Before the first deployment, open **Environment Variables** in the Vercel project settings and add:

| Name | Value |
|---|---|
| `VITE_API_BASE_URL` | `https://<your-railway-backend-domain>/api` |

Replace the example host with the actual public Railway backend domain. Do not include a trailing slash after `api`.

Set the variable for **Production**. Also set it for Preview only if you intend to test preview deployments against the same backend. This variable is public frontend configuration, not a secret. Never put JWT secrets, database URLs, or Gemini API keys in a `VITE_` variable.

Then select **Deploy**.

## 5. Allow the Vercel origin in Railway

After Vercel assigns a production domain (for example, `https://placeza-your-team.vercel.app`):

1. Open the Railway project and select the FastAPI backend service.
2. Open **Variables**.
3. Set `FRONTEND_ORIGINS` to the exact Vercel origin, including `https://` but without a path or trailing slash.
4. If you will use a custom domain, include that exact origin too, separated by a comma.
5. Save and redeploy the Railway backend.

Keep `DATABASE_URL` pointing to the Railway PostgreSQL service. Do not expose it in Vercel.

## 6. Verify the deployment

1. Open the Vercel production URL; confirm the PLACEZA landing page loads.
2. Open the Vercel URL with `/login`, refresh the page, and confirm it does not return a 404. This checks the SPA rewrite.
3. Open the Railway `/api/health` endpoint and confirm the database is connected.
4. Test registration and login.
5. Test property search/listings and buyer requirement submission.
6. Test seller responses and the protected property-disclosure flow.
7. Check Vercel deployment logs and Railway application logs if anything fails.

A successful Vercel build proves only that the frontend compiled. It does not prove that the Railway API, database, CORS, authentication, uploads, or user journeys work.

## 7. Common problems

- **Frontend loads but API requests fail:** verify `VITE_API_BASE_URL`, redeploy Vercel after changing it, and check Railway `FRONTEND_ORIGINS`.
- **Direct route refresh returns 404:** confirm Vercel Root Directory is `frontend` and `frontend/vercel.json` is present in the deployed commit.
- **Health endpoint reports database disconnected:** inspect Railway `DATABASE_URL` and PostgreSQL service status; do not create or delete tables manually.
- **Login works but later requests fail:** inspect browser Network/Console and Railway logs for authorization, CORS, or API errors.

## 8. Custom domain

Connect a purchased domain in Vercel **Settings → Domains** and follow the DNS records Vercel displays. After the domain is verified, add its exact HTTPS origin to Railway `FRONTEND_ORIGINS` and redeploy the backend. Keep the generated Vercel domain if you still want it to work.

## Security and data notes

- Keep database URLs, JWT secrets, and Gemini API keys only in Railway backend variables.
- Keep `SEED_DEMO_DATA=false` unless fictional sample records are deliberately required.
- Railway PostgreSQL and the Railway uploaded-documents volume need independent backups.
- The existing SQLite development database is not automatically copied to Railway PostgreSQL.
- The GitHub repository is currently public. If source-code visibility is not intentional, change repository visibility to private before deployment.
