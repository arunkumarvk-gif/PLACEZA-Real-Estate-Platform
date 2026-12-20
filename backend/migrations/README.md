# Database migrations

The backend uses Alembic for schema changes. From `backend`, configure
`DATABASE_URL` to the intended SQLite file and run:

```powershell
alembic upgrade head
```

This migration rebuilds `property_matches` to replace requirement/property
uniqueness with revision/property uniqueness. Back up the database first and
test the migration on a consistent copy before upgrading an existing database.
The revision migration is intentionally forward-only; restore a pre-migration
backup to roll back rather than deleting historical revisions.

The notification migration adds a recipient-owned `notifications` table with
per-recipient event-key uniqueness. It does not alter existing requirements,
matches, seller responses, disclosures, or audit records. Test upgrades on an
isolated temporary database before applying them to any persistent database.

The preferred-localities migration adds `requirement_criteria.preferred_localities_json`
and backfills each existing non-empty `locality` into a one-item JSON list. It keeps
the legacy `locality` column and preserves match, response, disclosure, audit, and
notification rows. It is forward-only because downgrading could discard additional
localities. Back up the database, test the full upgrade on a consistent copy, then
run `alembic upgrade head` from `backend` only when explicitly approved. Do not
apply it to the live project database as part of this implementation.
