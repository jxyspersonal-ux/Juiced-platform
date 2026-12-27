# Staging deployment and database readiness

## Scope

This document records the safe configuration and database prerequisites for the
new FastAPI backend. It does not authorize a deploy, database mutation, live
payment, or hardware operation.

## Render Docker context

The current `juiced-stripe-staging` service has:

- Root Directory: `backend/`
- Dockerfile Path: `Dockerfile`
- Docker Context Directory: `.`

With that configuration, the Docker build context is the `backend/` directory.
The repository-root Dockerfile at `backend/Dockerfile` uses `COPY backend/...`
paths and is therefore not appropriate for this service context.

Use `backend/Dockerfile.render-root` only when retaining the staging service's
`backend/` Root Directory and `.` context. Its COPY paths are relative to
that context. Alternatively, a separately reviewed Render configuration may
use repository Root Directory `/` (empty) and Dockerfile
`backend/Dockerfile`, with repository root as the context. Do not mix these
two layouts.

The production service currently uses repository root as its Root Directory
and `./backend/Dockerfile`; do not change its configuration as part of this
staging work.

## Database findings

The Render workspace contains a PostgreSQL instance named
`juiced-postgres-5pii`. Its public schema currently has these tables:

- `batteries`
- `device_commands`
- `device_credentials`
- `device_events`
- `machines`
- `rentals`
- `stripe_events`

The staging web service does not currently list a `DATABASE_URL` environment
variable. The production service does list one. The existing PostgreSQL
instance must be treated as potentially production-owned; its name and table
set are not proof that it is safe for staging.

No migration-version table was found in the inspected public schema. The
current migration directory begins at `0002`; there is no checked-in
`0001` baseline in the integration branch. Migrations `0002` and `0003`
alter existing `rentals` and `machines` tables, while `0004`-`0006`
create additional tables. They are not a complete, safe bootstrap sequence
for an arbitrary database.

## Required migration policy

1. Never point staging at the existing database until its ownership and
   intended environment are explicitly confirmed.
2. Provision or identify a dedicated staging database first. Do not copy
   production credentials or expose connection strings in chat or logs.
3. Add a version table and a reviewed baseline migration that describes the
   exact expected schema. Do not infer a baseline merely from table names.
4. Before applying migrations to a non-empty database, compare columns,
   types, nullability, indexes, constraints, and foreign keys against the
   baseline. Stop on any mismatch.
5. Apply migrations transactionally where PostgreSQL supports it. Record a
   migration version only after the migration succeeds.
6. Do not use SQLAlchemy `Base.metadata.create_all()` as an upgrade mechanism.
   It can create missing tables but does not safely evolve existing tables.
7. Take and verify a backup before any staging schema mutation. Confirm a
   restore path before proceeding.
8. Keep hardware dispatch disabled. No serial writes, battery release, live
   Stripe calls, or production deployment are part of database readiness.

## Gate before staging deployment

- Dedicated staging database identity and ownership confirmed.
- Staging-only `DATABASE_URL` configured in Render, without displaying its
  value in logs or chat.
- Migration baseline and version tracking reviewed.
- Schema diff is clean or covered by explicit reviewed migrations.
- Backup and restore procedure verified.
- Staging Dockerfile/context pair validated in CI.
- Health check succeeds against staging only.
- Stripe test-mode account and webhook configuration independently verified.
- Hardware release remains disabled.
