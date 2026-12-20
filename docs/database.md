# PLACEZA Database Schema (`SQLite` + `SQLAlchemy`)

Database file (auto-initialized on startup): `backend/data/placeza.db`  
Foreign key enforcement: `PRAGMA foreign_keys=ON` enabled on every SQLite connection.

## 12 Core Tables

1. **`users`**: Stores registered users (`buyer`, `seller`, `tenant`, `landlord`, `broker`, `admin`), unique `email`, bcrypt `password_hash`, `is_active`, and `token_version` for logout invalidation.
2. **`properties`**: Bengaluru residential and commercial listings (`sale` or `rent`), public attributes (`locality`, `landmark`, `price`, `bedrooms`, `area_sqft`, `is_sample_data`), and restricted fields (`full_address`, `owner_contact_note`, `viewing_instructions`).
3. **`property_images`**: Images linked to `properties` (`ON DELETE CASCADE`) with `is_primary` and `is_restricted` flags.
4. **`requirements`**: Natural-language requirements submitted by buyers/tenants (`raw_text`, `status`, `clarification_questions_json`, `ai_summary`).
5. **`requirement_criteria`**: 1-to-1 structured criteria extracted from `requirements` (`property_category`, `property_type`, `transaction_type`, `locality`, `min_budget`, `max_budget`, `bedrooms`, `mandatory_fields_json`, `missing_fields_json`).
6. **`property_matches`**: Unique `(requirement_id, property_id)` match rows classifying `exact` vs `close`, numeric `score`, `explanation`, and seller decision `status` (`pending_seller`, `accepted`, `rejected`, `clarification_requested`).
7. **`seller_responses`**: Timestamped decision audit history (`decision`, `notes`, `clarification_prompt`, `approved_fields_json`).
8. **`disclosure_records`**: 1-to-1 with `property_matches`; enforces `is_disclosed` boolean, `approved_fields_json`, `approved_at`, `revoked_at`, and non-ownership legal disclaimer.
9. **`enquiries`**: Customer property enquiries and seller/broker replies (`status`, `reply_text`).
10. **`documents`**: Metadata, extracted text, AI summary, flags, and private server-side `file_path` for uploaded documents.
11. **`ai_activity_logs`**: Records every Central AI Coordinator invocation (`agent_name`, `provider`, `model_name`, `status`, `latency_ms`, `error_message`).
12. **`audit_logs`**: Records registration, login, logout, listing changes, seller approvals/rejections, disclosure revocations, and admin governance actions.
