# Render deployment plan (API-only)

## Scope

Deploy Scoutkick's public REST API and FTC data refresh pipeline on Render.
The first release does not include a frontend, GCS site snapshots, a Python
client package, or video-analysis services.

## Target shape

- Render Web Service: FastAPI read API and health endpoint.
- Render PostgreSQL: isolated Scoutkick database, using the service's internal
  connection string.
- Render Cron Job: refresh the current FTC season and recompute EPA.
- One-off operator command: initialize an empty database and backfill supported
  seasons.

## Commit-sized tasks

1. [x] **This plan** — record scope, decisions, risks, and acceptance criteria.
2. [x] **PostgreSQL adapter** — remove the Cockroach-specific transaction wrapper,
   consume `DATABASE_URL`, and add tests for URL/config handling.
3. [x] **Safe database bootstrap** — add idempotent schema creation and a health
   check; keep destructive full rebuilds out of web-service startup.
4. [x] **Maintenance security** — require a dedicated secret for data-maintenance
   HTTP routes; keep public read endpoints public.
5. [x] **Render blueprint and refresh command** — declare the API, database, and
   scheduled refresh; document the one-time historical backfill and deployment.
6. [x] **CI and verification** — run tests, formatting/lint checks, and validate
   the Render blueprint before final deployment.

Each task should land as its own commit. Provisioning resources in a Render
account is a separate operator action and cannot be performed from this repo.

## Risks to resolve during implementation

- Existing Cloud Build files point to the Statbotics CockroachDB host. They
  must not be used by the Render deployment.
- The current data router exposes reset/update operations without authentication;
  `reset_all_years` drops and recreates every table.
- The existing schema has no migration framework. Initial schema creation must
  be safe and separate from the destructive historical rebuild.
- FTCScout does not provide ETags to this loader. The refresh schedule must be
  conservative and failures observable.

## Acceptance criteria

- A fresh Render Postgres database can be initialized without dropping data.
- The API starts with Render's `DATABASE_URL` and answers `/health`.
- Public entity reads work without exposing database/maintenance credentials.
- Data-maintenance routes reject requests without the configured secret.
- The cron command updates the current year without an HTTP request to the API.
- A documented one-time backfill populates seasons 2022 through the current
  season.
- Tests and the Render blueprint pass local validation.
