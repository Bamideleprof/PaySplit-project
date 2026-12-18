# PaySplit database operations

## Before a deployment

1. Confirm the production database is healthy.
2. Create a fresh PostgreSQL custom-format backup.
3. Record the current Alembic revision (`alembic current`) and the target (`alembic heads`).
4. Review the migration diff before applying it.
5. Apply migrations through the deployment release command only after the backup exists.

## Create a backup

Use a PostgreSQL client connection URL in `PG_DUMP_URL`. Prefer a direct database
connection rather than a transaction pooler. Do not put the URL in source control.

```bash
export PG_DUMP_URL='postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require'
bash scripts/backup_database.sh
```

The script writes a timestamped custom-format dump under `backups/database/`.
That directory is ignored by Git. Copy production backups to secure storage with
restricted access; a local backup on the same machine is not sufficient disaster
recovery.

## Verify a backup

Restore into a separate, empty test database—not over production:

```bash
createdb paysplit_restore_test
pg_restore --no-owner --no-acl --dbname='postgresql://USER:PASSWORD@HOST:5432/paysplit_restore_test?sslmode=require' backups/database/FILE.dump
```

Then check that Alembic reports the expected revision and verify key invariants:
balanced ledger journals, user/wallet balances, transaction counts, and webhook/job
records. Never use a production restore test that overwrites the live database.

## Migration commands

Run from `backend/` with the intended database environment configured:

```bash
alembic current
alembic heads
alembic upgrade head
```

For managed PostgreSQL services that provide both pooled and direct URLs, set
`DIRECT_DATABASE_URL` to the direct URL for Alembic. The application continues to
use `DATABASE_URL`.

## Recovery

Do not run `pg_restore --clean` against production as an ad-hoc fix. Agree on a
recovery point, restore to a separate database first, validate the data, and plan
the cutover. A database restore can discard transactions created after the backup.
