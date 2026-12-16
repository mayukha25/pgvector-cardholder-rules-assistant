# Database migrations (T0.6)

The schema is changed by ordered migration files, applied by [dbmate](https://github.com/amacneil/dbmate)
(v2.39.0, run as a Docker image, so nothing is installed). dbmate was chosen because the existing SQL is plain
SQL: a migration is the file as it is, plus two marker comments. It records what has run in a
`schema_migrations` table and runs each migration in a transaction.

```
db/migrations/02_schema.sql … 09_bian_labels.sql   one migration per sql/NN file, same name
db/migrate.sh                                      up | status | baseline --through NN
sql/                                               unchanged (see below)
```

## What was converted, and what was not

| Source | Migration | Notes |
|---|---|---|
| `sql/01_roles.sh` | none | Creates the three application roles with passwords from the environment, once, on the first start of an empty volume. Unchanged. The migrations assume the roles exist. |
| `sql/02` to `sql/08` | `02` to `08` | Task scope. Every statement is the same as in the original. |
| `sql/09_bian_labels.sql` | `09` | Not in the task's range, but it is in the folder and a fresh volume runs it, so leaving it out would make a migrated database differ from a freshly initialised one. |

Each migration file is `-- migrate:up`, the original file verbatim, then a `-- migrate:down` marker with a
comment: the migrations are not reversible (restore a backup instead).
`tests/test_migrations.py` fails if a migration stops matching its `sql/` original.

The `sql/` files stay as they are because `docker-compose.yml` mounts that folder as PostgreSQL's first-start
folder. **Do not put migration files in `sql/`**: a fresh volume would run them automatically.

## Who runs them

The postgres owner, the role that owns every object. `db/migrate.sh` builds the connection from
`POSTGRES_PASSWORD` in `.env` (or take `DATABASE_URL`) and refuses any other user. No migration role was added.

## Commands

```zsh
db/migrate.sh status                    # applied and pending
db/migrate.sh up                        # apply what is pending
db/migrate.sh baseline --through 08     # record 02..08 as applied without running them
```

## Which command for which database

| Database | Do this |
|---|---|
| **Empty**: the roles exist (`sql/01_roles.sh` ran) and nothing else | `db/migrate.sh up` |
| **Current database** (built by the old scripts, up to `08`) | `db/migrate.sh baseline --through 08`, then `db/migrate.sh up` (this applies `09`, which re-queues renamed rules for embedding) |
| **Fresh volume** built by the compose file (initdb ran `sql/` up to `09`) | `db/migrate.sh baseline --through 09` |
| **Non-empty, state unknown** | `db/migrate.sh up` is safe: every migration is idempotent, so it re-runs without harm. It does empty `api.query_embedding_cache` again (migration `05`), which only costs a few cache misses. |

`baseline` refuses an empty database and a version that does not exist.

## Adding a migration

Use a timestamp version so it sorts after `09`: for example
`docker run --rm -v "$PWD/db/migrations:/migrations" -e DBMATE_MIGRATIONS_DIR=/migrations ghcr.io/amacneil/dbmate:2.39.0 new add_something`,
then write the statements between `-- migrate:up` and `-- migrate:down`. Never edit a migration that has been
applied; add a new one. Write new migrations to be idempotent (`IF NOT EXISTS`, `CREATE OR REPLACE`), as the
existing ones are.

## What was checked

On throwaway PostgreSQL 18 + pgvector containers (no volumes), with the roles created by the unchanged
`sql/01_roles.sh`:

- **Empty database:** `up` applied 02 to 09; a second `up` applied nothing. After removing dbmate's own
  `schema_migrations` table from the comparison, the schema is identical to the one the old initdb path builds.
  The `mcp_assistant` role keeps its two settings.
- **Copy of the current database** (a schema-only `pg_dump` of the running one): `baseline --through 08` recorded
  seven versions, `up` applied only `09`, a further `up` applied nothing.
- **Non-empty, not baselined:** `up` ran all migrations without error and ended in the same schema.
- **Guards:** baselining an empty database, baselining an unknown version, and any user other than `postgres` are
  all refused.

The running `bank_postgres` was only read (the dump). Nothing was applied to it.

## Not done

- **CI.** The task's done-criterion says "CI runs them", but the repository has no CI yet (no `.github/`), so
  nothing runs these on every change. `tests/test_migrations.py` is the only automatic check.
- **The live database has not been baselined.** Do it when you choose, with the commands above.
- **Image digest.** The dbmate image is pinned by version tag; pinning its digest belongs to T0.5.
