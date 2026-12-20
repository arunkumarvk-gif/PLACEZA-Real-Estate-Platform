# PLACEZA REST API Reference

Base URL (local): `http://127.0.0.1:8000/api`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`

| Group | Key Endpoints | Access / Notes |
| :--- | :--- | :--- |
| **Health** | `GET /api/health` | Public; reports service, SQLite, and Gemini configuration status |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | JWT Bearer auth with `token_version` invalidation on logout |
| **Users** | `GET /api/users/me`, `PUT /api/users/me` | Authenticated user profile updates |
| **Properties** | `GET /api/properties`, `GET /api/properties/mine`, `POST /api/properties`, `GET/PUT/DELETE /api/properties/{id}` | Creation restricted to `seller`, `landlord`, `broker`, `admin`; restricted fields masked unless approved |
| **Search** | `GET /api/search` | Filters by `q`, `property_category`, `property_type`, `transaction_type`, `locality`, `min_price`, `max_price`, `bedrooms`, `furnishing` |
| **Compare** | `POST /api/compare` | Side-by-side comparison of 2–4 properties (disclosure rules enforced) |
| **Requirements** | `POST /api/requirements`, `GET /api/requirements`, `GET /api/requirements/{id}`, `POST /api/requirements/{id}/clarify` | Extracts structured criteria via Agent 1 and runs exact/close matching |
| **Matches** | `GET /api/matches`, `GET /api/matches/seller-inbox`, `GET /api/matches/{id}` | Exact matches always ordered ahead of close matches |
| **Seller Responses** | `POST /api/seller-responses/matches/{match_id}`, `GET /api/seller-responses/history` | Only owning seller, assigned broker, or admin can accept/reject/request clarification |
| **Disclosures** | `GET /api/disclosures`, `GET /api/disclosures/match/{match_id}`, `POST /api/disclosures/match/{match_id}/revoke` | Tracks and revokes field-level disclosure permissions |
| **Enquiries** | `GET /api/enquiries`, `POST /api/enquiries`, `POST /api/enquiries/{id}/reply` | Protects private user email/phone across enquiry views |
| **Documents** | `GET /api/documents`, `POST /api/documents/upload`, `GET /api/documents/{id}` | Accepts `.txt`, `.md`, `.csv`, `.json`, `.pdf` (max 5 MB) in private backend storage |
| **AI Coordinator** | `GET /api/ai/status`, `POST /api/ai/coordinate`, `GET /api/ai/logs` | Routes tasks to all 6 specialized AI agents |
| **Admin** | `GET /api/admin/stats`, `GET/PATCH /api/admin/users`, `GET/PATCH /api/admin/properties`, `GET /api/admin/matches`, `GET /api/admin/audit-logs`, `GET /api/admin/ai-logs` | Restricted strictly to `admin` role |
