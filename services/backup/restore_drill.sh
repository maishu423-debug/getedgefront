#!/usr/bin/env bash
# Restore drill: restore a pg_dump custom-format file into a throwaway database and check it.
#   RESTORE_URL=postgresql://user:pass@host:5432/drill bash services/backup/restore_drill.sh <dump>
# Prints one timing line per step, the exact row count of every table (to compare with production:
# infra/restore.md has the same query for Railway's Data tab) and the Phase 11 B5 spot checks.
# Nothing personal is printed (the output goes to the GitHub job summary): counts and times only.
set -euo pipefail
DUMP=$1
: "${RESTORE_URL:?set RESTORE_URL to a throwaway database}"
t0=$(date +%s)
echo "dump: $(du -h "$DUMP" | cut -f1)  $DUMP"
pg_restore --list "$DUMP" > /dev/null && echo "archive readable: ok"
t=$(date +%s)
pg_restore --no-owner --no-privileges --exit-on-error --jobs=2 --dbname="$RESTORE_URL" "$DUMP"
echo "pg_restore: $(( $(date +%s) - t )) s"

echo "== alembic version (must equal production's)"
psql "$RESTORE_URL" -v ON_ERROR_STOP=1 -At -c "SELECT version_num FROM alembic_version"

echo "== rows per table"
psql "$RESTORE_URL" -v ON_ERROR_STOP=1 -At <<'SQL'
SELECT format('SELECT %L || '' '' || count(*) FROM %I.%I', schemaname || '.' || tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname IN ('public', 'auth', 'billing') ORDER BY schemaname, tablename
\gexec
SQL

echo "== spot checks (B5)"
psql "$RESTORE_URL" -v ON_ERROR_STOP=1 -At <<'SQL'
-- a user: one that can sign in (a sign-in method row), counted, never shown
SELECT 'users with a sign-in method: ' || count(DISTINCT u.id) || ' (newest created ' || coalesce(max(u."createdAt")::text, '-') || ')'
FROM auth."user" u JOIN auth.account a ON a."userId" = u.id;
-- the billing mirror: every subscription row points at an existing customer
SELECT 'subscription mirror rows: ' || count(*) || ', newest update ' || coalesce(max(s.updated_at)::text, '-')
       || ', without a customer row: ' || count(*) FILTER (WHERE c.user_id IS NULL)
FROM billing.subscriptions s LEFT JOIN billing.customers c ON c.stripe_customer_id = s.stripe_customer_id;
SELECT 'latest METAR: ' || coalesce(max(observed_at)::text, '-') FROM metar_reports;
SELECT 'latest 5-minute reading: ' || coalesce(max(observed_at)::text, '-') FROM hf_observations;
SELECT 'db_size ' || pg_size_pretty(pg_database_size(current_database()));
SQL
echo "total: $(( $(date +%s) - t0 )) s"
