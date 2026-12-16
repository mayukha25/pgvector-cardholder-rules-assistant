# Database migrations

The schema is changed by ordered migration files, applied by [dbmate](https://github.com/amacneil/dbmate)
(v2.39.0, run as a Docker image, so nothing is installed). dbmate records what has run in a `schema_migrations`
table and runs each migration in its own transaction.

```
db/migrations/20261216000002_schema.sql … 20261216000009_bian_labels.sql   the migrations, applied in name order
db/migrate.sh                                                              up | status | baseline --through NN
sql/01_roles.sh                                                            the only file in sql/ that PostgreSQL runs itself
```

## The files

- **Names are timestamps.** A file is `<version>_<name>.sql`, and dbmate orders them by version. The eight
  existing files are `20261216000002` to `20261216000009`; the last two digits match the old `sql/02` to `sql/09`
  numbers, which is why `baseline --through 08` works as a short form (below).
- **Each file** starts with `-- migrate:up`, holds the SQL, and ends with an empty `-- migrate:down`. The
  migrations are not reversible: restore a backup instead.
- **Every migration is idempotent**, so running one again does no harm.
- **Never edit a migration that has been applied.** Add a new one with a later timestamp. Create it with
  `docker run --rm -v "$PWD/db/migrations:/migrations" -e DBMATE_MIGRATIONS_DIR=/migrations ghcr.io/amacneil/dbmate:2.39.0 new add_something`
  and write the statements between the two markers.

## What `sql/` holds

Only `01_roles.sh` (and the `Test_client_api` folder, which is not a migration). It creates the three application
roles (`rule_loader`, `embed_worker`, `mcp_assistant`) with passwords from the environment. PostgreSQL runs it
by itself, once, on the first start of an empty volume. `docker-compose.yml` mounts that one file into
`/docker-entrypoint-initdb.d/`, not the whole folder. The migrations assume the roles exist.
**Do not put migration files in `sql/`.**

## The compose `migrate` service

`docker-compose.yml` has a `migrate` service (the dbmate image, pinned to a version tag). It waits for
`postgres-ai` to be healthy, applies `db/migrations` once as the `postgres` role, and exits. `orchestrator` and
`embedding-worker` start only after it has exited successfully, so a failed migration stops the app from
starting. It runs on every `docker compose up`; when nothing is pending it does nothing. The password goes into a
URL there, so `POSTGRES_PASSWORD` must not contain `@ / : # ?`.

## Who runs migrations

The `postgres` owner, the role that owns every object. `db/migrate.sh` builds the connection from
`POSTGRES_PASSWORD` in `.env` (or takes `DATABASE_URL`) and refuses any other user.

## Commands

```zsh
db/migrate.sh status                    # applied and pending
db/migrate.sh up                        # apply what is pending
db/migrate.sh baseline --through 08     # record every migration up to 08 as applied, without running them
```

`baseline --through` accepts the short number (`08`) or the full version (`20261216000008`). A short number must
match exactly one migration, by the end of its version; if it matches several, the script asks for the full
version. It refuses an empty database and a number that matches no migration.

## Which command for which database

| Database | Do this |
|---|---|
| **Fresh compose volume** (nothing there yet) | `docker compose up -d`. `sql/01_roles.sh` creates the roles, then the `migrate` service applies all eight migrations. Nothing else to run. |
| **Empty database**: the roles exist (`01_roles.sh` ran) and nothing else | `db/migrate.sh up` |
| **Old database** built by the old scripts, up to `08` (this is the running `bank_postgres`) | `db/migrate.sh baseline --through 08`, then `db/migrate.sh up`. The second command applies `09`, which re-queues renamed rules for embedding. |
| **Old database** that already has `09` (an old fresh volume) | `db/migrate.sh baseline --through 09` |
| **Non-empty, state unknown** | `db/migrate.sh up` is safe, because every migration is idempotent. It empties `api.query_embedding_cache` again (migration `05`), which only costs a few cache misses. |

The running `bank_postgres` has no `schema_migrations` table yet. Until it is baselined, the `migrate` service
runs all eight migrations against it on the next `docker compose up`. That is safe, but migration `09` then
re-queues renamed rules for embedding and migration `05` empties the query cache. Baseline first to avoid that.

## Checks

- `pytest tests/test_migration_files.py` needs no database. It checks the markers, the file names and order,
  that no statement a transaction cannot hold is present, the compose wiring, and that `sql/` holds only
  `01_roles.sh` and `Test_client_api`.
- `scripts/test_migrations.sh` runs five scenarios in throwaway containers and volumes: a fresh database, a
  repeat run, an old database built from commit `fced887` with seeded rules, a broken ninth file that must roll
  back, and a compose smoke test. The last one needs a model server on `127.0.0.1:11434` with
  `nomic-embed-text` and the chat model (`CHAT_MODEL`, default `rulebook-clerk-v3`).

## Not done

- **CI.** The repository has no CI (no `.github/`), so nothing runs these checks on every change.
- **The running database has not been baselined.** Do it when you choose, with the commands above.
- **Image digest.** The dbmate image is pinned by version tag; pinning its digest belongs to T0.5.
