# PLACEZA User Manual

## 1. Introduction & Objectives

PLACEZA is a multi-agent AI real estate prototype tailored for **Bengaluru, India**, supporting residential and commercial properties for **sale** and **rent**. Its core objective is balancing intelligent property discovery with strict owner-consent privacy controls.

## 2. User Roles & Workflows

### Buyers & Tenants
1. **Register / Log In:** Create an account at `/register` or log in at `/login`.
2. **Search & Compare:** Browse listings at `/search`, filter by Bengaluru locality, budget, category, and BHK, or compare 2–4 properties side by side at `/compare`.
3. **Submit Natural-Language Requirement:** Visit `/requirements/new` and describe your needs in plain English. Mark `locality`, `max_budget`, or `bedrooms` as mandatory if strict filtering is required.
4. **Review Ranked Matches:** Open `/matches`. **Exact Matches** are shown before **Close Matches**. Restricted addresses and contact notes remain locked until seller approval.
5. **Enquiries & AI Assistant:** Send property enquiries from `/properties/:id`, track replies at `/enquiries`, and ask platform/market questions at `/assistant`.

### Sellers, Landlords & Brokers
1. **Manage Listings:** Visit `/listings` to create, edit, or archive residential and commercial listings. Approximate `landmark` is public; `full_address`, `owner_contact_note`, and `viewing_instructions` are protected.
2. **Seller Approval Inbox:** Open `/seller/dashboard` to view matching opportunities routed to your listings (customer emails and phones remain protected behind a customer alias).
3. **Decide & Control Disclosure:** Open `/seller/matches/:id` to:
   - **Accept & Approve Disclosure:** Select which restricted fields to unlock (`full_address`, `owner_contact_note`, `viewing_instructions`).
   - **Request Clarification:** Ask a question without unlocking restricted details.
   - **Reject:** Block disclosure permanently for that match.
   - **Revoke Disclosure:** Withdraw previously granted disclosure anytime.
4. **AI Quality & Price Tools:** Run the **Listing Verification Agent** and **Price Analysis Agent** from `/properties/:id`, and upload property documents (`.txt`, `.md`, `.csv`, `.json`, `.pdf`) at `/documents`.

### Administrators
1. Open `/admin` to inspect system counts, activate/deactivate users, review and update property listing statuses, monitor matching/disclosure states, and audit security and AI telemetry logs.

## 3. Important Disclaimers

- **Sample Data:** Seeded listings are fictional Bengaluru demonstration entries.
- **No Legal Verification:** Neither AI verification/document summaries nor seller approvals prove legal ownership, RERA status, or document authenticity.
- **Indicative Pricing Only:** Price analysis compares available listings inside PLACEZA and is not a certified property valuation.
