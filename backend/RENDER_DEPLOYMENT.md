# Deploy the Scoutkick API on Render

This deployment is API-only: a public FastAPI service, managed PostgreSQL, and
a scheduled current-season refresh. It does not deploy a frontend or GCS cache.

## Before syncing the Blueprint

1. Review the Render plan and storage sizes in the repository-root
   `render.yaml` against the project's budget.
2. Connect this repository to Render and sync the root `render.yaml`.
3. Keep the Cron Job paused until historical backfill completes. The selected
   service plans are intended to give the one-time backfill enough memory;
   review their cost before provisioning.
4. Open the API service's Shell and run the one-time backfill:

   ```bash
   python scripts/backfill_all_seasons.py --confirm-reset
   ```

   This drops and rebuilds the Scoutkick tables, then loads seasons 2022
   through the current season. Run it only against the new Scoutkick database.
5. Confirm `https://<service>.onrender.com/health` returns `{"status":"ok"}`.
6. Unpause the Cron Job. It refreshes the current FTC season hourly.

The API read routes are public. Data-maintenance routes require
`X-Data-API-Key`, using the generated `DATA_API_KEY` from the Render service
environment. Full reset is intentionally not exposed as an HTTP route; it is
available only through the manually confirmed backfill script. Do not copy the
existing Statbotics Cloud Build credentials or CockroachDB host into Render.

## Database behavior

`scripts/init_db.py` safely creates missing tables during deploy. It does not
drop data or migrate existing columns; use a reviewed migration for future
schema changes. The historical backfill is deliberately a separate, manually
confirmed operation and must not be used as the scheduled refresh.

The cron job runs `scripts/update_current_season.py` directly against the
database, not through an HTTP endpoint. This avoids making an internal
maintenance call public or depending on `BACKEND_URL`.

FTCScout does not provide ETags to this loader, so each scheduled refresh
re-fetches event data for the season. Start hourly and monitor job duration and
FTCScout request volume before increasing the cadence.

## Local checks

From `backend/`:

```bash
python -m unittest discover -s tests
black --check main.py src tests scripts
```

Set `DATABASE_URL` to a local PostgreSQL connection before running the API or
database scripts. Development defaults to
`postgresql+psycopg2://root@localhost:5432/scoutkick`; production fails to start
without `DATABASE_URL` and `DATA_API_KEY`.
