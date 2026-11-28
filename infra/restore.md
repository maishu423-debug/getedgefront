# Backup restore drill and disaster recovery (Phase 11 B5)

The nightly backup (`services/backup`, Railway cron `30 7 * * *` UTC) writes a `pg_dump` of the
production database to the private AWS S3 bucket `edgefront-backups` (us-east-1), keeping 14 daily
and 8 weekly copies. A backup only counts once it has been restored, so this drill is a launch
gate (A6) and is repeated every quarter.

## The easiest way: GitHub Actions (no Docker, nothing installed on your PC)

The drill runs in GitHub's own machine: a throwaway Postgres 18 is created, the newest backup is
downloaded and restored into it, checked, and everything is deleted when the job ends.

### One-time setup

1. The backup service must have run at least once (Railway → **backup** → latest run → logs end
   with `backup complete`). Setup: [backup-restore.md](backup-restore.md) § Owner setup.
2. GitHub → repository → **Settings → Secrets and variables → Actions → New repository secret**,
   five times (use the **read-only** IAM key):
   `BACKUP_S3_ENDPOINT` = `https://s3.us-east-1.amazonaws.com`, `BACKUP_S3_BUCKET` =
   `edgefront-backups`, `BACKUP_S3_REGION` = `us-east-1`, `BACKUP_S3_ACCESS_KEY_ID`,
   `BACKUP_S3_SECRET_ACCESS_KEY`.

### Run it

1. GitHub → **Actions → Restore drill → Run workflow** → source **bucket** → **Run workflow**.
   (Source **synthetic** proves the procedure without the bucket; useful as a first try.)
2. When it finishes (green), open the run → **Summary**. It shows: the backup file, download time,
   restore time, the `alembic_version`, the row count of **every table**, and the spot checks:
   users with a sign-in method, subscription mirror rows (and that none lacks its customer row),
   the latest METAR and the latest 5-minute reading. No email address or other personal data is
   printed.

### Compare with production

Railway → **Postgres** → **Data** tab → **Query**, paste and run:

```sql
SELECT version_num FROM alembic_version;
SELECT format('SELECT %L AS t, count(*) FROM %I.%I', schemaname || '.' || tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname IN ('public','auth','billing') ORDER BY 1;
```

The second query prints one `SELECT` line per table: copy them all into the query box and run
them to get production's counts. (Or send me both outputs and I'll compare.)

**Pass when:**
- `alembic_version` is the same;
- every table has a count within what one day explains (the backup ran at 07:30 UTC): steady
  tables (stations, station_venues, users) equal or a few more in production; growing tables
  (`metar_reports` +~700/day, `hf_observations` +~7,500/day, `model_values`, sessions, rate
  limits) higher in production by about a day's growth; retention-pruned tables may be lower;
- the latest METAR and 5-minute reading in the backup are from shortly before 07:30 UTC that day.

Record the result in the table below and tick A6 in [launch/CHECKLIST.md](launch/CHECKLIST.md).

| Date (UTC) | Source | Backup object | Download | Restore + checks | alembic_version | Counts vs production | Result |
|---|---|---|---|---|---|---|---|
| *pending* | bucket | — | — | — | — | — | waiting for the first production backup |

## A real disaster: restoring production (start to finish)

When the production database is lost or corrupted:

| Step | What | Typical time |
|---|---|---|
| 1 | Notice (UptimeRobot "data freshness" / web health alert, or the API 503s) | 5–10 min |
| 2 | Railway → **web**, **api**, **worker**: **Settings → Pause** (or set replicas to 0) so nothing writes to a half-restored database; the site shows "data unavailable" | 2 min |
| 3 | Create a new Postgres 18 service in the same Railway project (**+ New → Database → PostgreSQL**), or wipe and reuse the old one | 5 min |
| 4 | Download the newest dump: AWS console → S3 → `edgefront-backups` → `edgefront/daily/` → newest → **Download** | 1–3 min |
| 5 | Restore from your PC: `pg_restore` needs the Postgres 18 client tools (no server). Or, without installing anything: ask me to run the restore from GitHub Actions against the new database's public URL (Railway → Postgres → **Connect** → public URL, put it in a temporary GitHub secret) | 5–15 min |
| 6 | Point `DATABASE_URL` of api, worker, web and backup at the new database (`${{Postgres.DATABASE_URL}}` references update automatically if you reused the name) | 5 min |
| 7 | Resume the services. The api's pre-deploy step runs migrations (no-op if the dump is current) | 3 min |
| 8 | Check: `/status` all OK within 10 min (the worker refills METARs for 36 h, 5-minute data for 6 h, forecasts and models on their own) | 10–15 min |

**Total: about 45–60 minutes**, and up to **one day of data written since the last backup is
lost**: new accounts and sign-ins since 07:30 UTC, and subscription changes (those are re-sent
from Stripe: in Stripe → Developers → Webhooks → the endpoint, **resend** the events since the
backup time, and the mirror catches up). Weather data refills itself from the sources.
