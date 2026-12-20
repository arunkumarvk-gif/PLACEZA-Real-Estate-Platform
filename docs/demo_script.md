# PLACEZA Academic Demonstration Script

## Pre-Demo Preparation

1. Ensure your local `.env` sets `DEMO_USER_PASSWORD` (and optionally `GEMINI_API_KEY` if demonstrating live Gemini mode).
2. Reset demo accounts cleanly without storing passwords in Git:
   ```powershell
   cd C:\Users\dell\.gemini\antigravity\scratch\placeza\backend
   .\.venv\Scripts\python.exe -m app.db.reset_demo
   ```
3. Start the backend (`uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`) and frontend (`npm.cmd run dev` in `frontend/`).
4. Open `http://127.0.0.1:5173`.

---

## Live 12-Step Walkthrough

1. **Buyer / Tenant Login:** Go to `/login`, click the **Tenant** quick-fill button (`tenant@placeza.demo`), enter your configured demo password, and sign in.
2. **Natural-Language Requirement:** Navigate to `/requirements/new` and submit:
   *"I need a 2 BHK residential apartment for rent in Whitefield, Bengaluru, with a monthly budget between ₹20,000 and ₹30,000."*
3. **Exact vs. Close Results:** Open `/matches`. Point out that the ₹26,000 Whitefield apartment appears first as an **EXACT MATCH**, followed by **CLOSE MATCHES** (Whitefield ₹32,500 and adjacent Brookefield ₹24,500), and notice `full_address` is still locked (`Restricted until seller approval`).
4. **Landlord / Seller Login:** Log out (`Profile` or navbar) and sign in as `landlord@placeza.demo`.
5. **Seller Reviews Match:** On `/seller/dashboard`, observe the pending matching opportunity showing only the customer alias (`Meera (tenant)`), protecting private email/phone.
6. **Clarification Demonstration:** Click **Review & Decide** on the close match or exact match, enter a clarification question (e.g., *"Preferred move-in month?"*), and click **Request Clarification**. Show that disclosure remains locked (`is_disclosed: false`).
7. **Seller Acceptance:** Open the exact match (`/seller/matches/...`), check `Full Street Address` and `Viewing Instructions` (leave `Owner Contact Note` unchecked to demonstrate field-level granularity), and click **Accept & Approve Disclosure**.
8. **Customer Receives Approved Details:** Log back in as `tenant@placeza.demo`, open `/matches`, and show that **only** the approved `full_address` and `viewing_instructions` are now unlocked while `owner_contact_note` stays hidden.
9. **Seller Rejection Demonstration:** Log in as `landlord@placeza.demo` (or `seller@placeza.demo`) and click **Reject & Block Disclosure** on a second match; confirm restricted details remain completely unavailable to the customer.
10. **AI Agent Demonstration:** Open `/properties/1` to run **Price Analysis Agent** and **Listing Verification Agent** (highlight the non-valuation and non-ownership disclaimers), and open `/assistant` to ask **Real Estate Assistant Agent** how privacy is enforced.
11. **Document Processing Demonstration:** Open `/documents`, upload a `.txt` or `.pdf` sample agreement, and inspect the extracted summary, flags, and private backend storage notice.
12. **Admin Dashboard Overview:** Sign in as `admin@placeza.demo`, open `/admin`, and inspect platform stats, user governance, property review controls, matching/disclosure status, audit logs, and AI activity logs.
