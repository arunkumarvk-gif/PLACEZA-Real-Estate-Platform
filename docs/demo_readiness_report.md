# PLACEZA – Academic Demonstration Readiness Report

**Overall Readiness:** **Ready for Academic Demonstration (Deterministic Mode)**; ready for **Live Gemini Mode** once `GEMINI_API_KEY` is added to `.env`.

---

## 1. Demonstration Database State — Completed and Verified

- Prior database snapshot backed up safely to `backend/data/backups/placeza_backup_20261216_120423.db`.
- Clean demonstration database restored via `python -m app.db.reset_demo --fresh`:
  - **6 Active Demo Accounts:** `buyer@placeza.demo`, `tenant@placeza.demo`, `seller@placeza.demo`, `landlord@placeza.demo`, `broker@placeza.demo`, `admin@placeza.demo`.
  - **8 Fictional Bengaluru Sample Listings:** Covering residential & commercial properties for sale and rent across Whitefield, Brookefield, Indiranagar, HSR Layout, Koramangala, MG Road, and Hebbal (all flagged `is_sample_data=True`).

---

## 2. Environment Configuration — Pending User Action

Create `C:\Users\dell\.gemini\antigravity\scratch\placeza\.env` from `.env.example` and configure:

```env
GEMINI_API_KEY=YOUR_API_KEY
DEMO_USER_PASSWORD=YOUR_DEMO_PASSWORD
```

- If `GEMINI_API_KEY` is omitted, PLACEZA operates cleanly in deterministic fallback mode.
- After setting `DEMO_USER_PASSWORD` in `.env`, run:
  ```powershell
  cd C:\Users\dell\.gemini\antigravity\scratch\placeza\backend
  .\.venv\Scripts\python.exe -m app.db.reset_demo --fresh
  ```

---

## 3. Exact Commands to Launch PLACEZA

**Terminal 1 – Backend (`http://127.0.0.1:8000`, Swagger UI at `/docs`):**
```powershell
cd C:\Users\dell\.gemini\antigravity\scratch\placeza\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 – Frontend (`http://127.0.0.1:5173`):**
```powershell
cd C:\Users\dell\.gemini\antigravity\scratch\placeza\frontend
npm.cmd run dev
```

Follow the 12-step presentation flow in [docs/demo_script.md](demo_script.md).
