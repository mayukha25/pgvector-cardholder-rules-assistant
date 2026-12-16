#!/usr/bin/env bash
# Runs the database migrations in db/migrations with dbmate (https://github.com/amacneil/dbmate).
#
#   db/migrate.sh up                       apply every pending migration
#   db/migrate.sh status                   list applied and pending migrations
#   db/migrate.sh baseline --through NN    record migrations up to NN as already applied, without running them
#                                          (NN is the short number, for example 08, or the full version)
#
# Migrations always run as the postgres owner, the role that owns every object. The script refuses any
# other user. The three application roles are not created here: sql/01_roles.sh does that once, on the
# first start of an empty database, and the migrations assume those roles exist.
#
# Settings (all optional):
#   DATABASE_URL    postgres://postgres:<password>@<host>:5432/bank_aidb?sslmode=disable
#                   Default: built from POSTGRES_PASSWORD in .env, host = the PG_CONTAINER container.
#   PG_CONTAINER    name of the PostgreSQL container (default bank_postgres)
#   DOCKER_NETWORK  Docker network that reaches it (default: the container's first network)
#   DBMATE_IMAGE    pinned dbmate image (default below)
set -euo pipefail
cd "$(dirname "$0")/.."

DBMATE_IMAGE="${DBMATE_IMAGE:-ghcr.io/amacneil/dbmate:2.39.0}"
PG_CONTAINER="${PG_CONTAINER:-bank_postgres}"
DB_NAME="${DB_NAME:-bank_aidb}"
MIGRATIONS_DIR="$PWD/db/migrations"

die() { echo "migrate.sh: $*" >&2; exit 1; }

if [ -z "${DATABASE_URL:-}" ]; then
  [ -f .env ] || die "DATABASE_URL is not set and there is no .env to read POSTGRES_PASSWORD from"
  pw="$(grep -E '^POSTGRES_PASSWORD=' .env | head -n1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//")"
  [ -n "$pw" ] || die "POSTGRES_PASSWORD is not set in .env"
  enc="$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$pw")"
  DATABASE_URL="postgres://postgres:${enc}@${PG_CONTAINER}:5432/${DB_NAME}?sslmode=disable"
fi
case "$DATABASE_URL" in
  postgres://postgres:*|postgres://postgres@*|postgresql://postgres:*|postgresql://postgres@*) ;;
  *) die "migrations run as the postgres owner: DATABASE_URL must use the user 'postgres'" ;;
esac

network="${DOCKER_NETWORK:-$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$PG_CONTAINER" 2>/dev/null | awk '{print $1}')}"
[ -n "$network" ] || die "cannot find a Docker network for container '$PG_CONTAINER' (set DOCKER_NETWORK)"

dbmate() {
  docker run --rm --network "$network" \
    -e DATABASE_URL="$DATABASE_URL" -e DBMATE_NO_DUMP_SCHEMA=true -e DBMATE_MIGRATIONS_DIR=/migrations \
    -v "$MIGRATIONS_DIR:/migrations:ro" "$DBMATE_IMAGE" "$@"
}

psql_owner() {  # runs inside the database container, over its local socket, as postgres
  docker exec -i "$PG_CONTAINER" psql -U postgres -d "$DB_NAME" -v ON_ERROR_STOP=1 -At "$@"
}

case "${1:-}" in
  up)
    dbmate up
    ;;
  status)
    dbmate status
    ;;
  baseline)
    [ "${2:-}" = "--through" ] && [ -n "${3:-}" ] || die "usage: db/migrate.sh baseline --through NN   (for example 08)"
    # NN may be the short number (08) or the full version (20261216000008). A short number must match
    # exactly one migration, by the end of its version.
    want="$3"; through=""; hits=0
    for f in "$MIGRATIONS_DIR"/*.sql; do
      v="$(basename "$f")"; v="${v%%_*}"
      if [ "$v" = "$want" ] || { [ "${#want}" -lt "${#v}" ] && [ "${v%"$want"}" != "$v" ]; }; then
        through="$v"; hits=$((hits + 1))
      fi
    done
    [ "$hits" -ge 1 ] || die "no migration with version '$want' in db/migrations"
    [ "$hits" -eq 1 ] || die "'$want' matches $hits migrations: give the full version"
    [ "$(psql_owner -c "SELECT to_regclass('core.bank_rulebook') IS NOT NULL")" = "t" ] \
      || die "core.bank_rulebook does not exist: this database is empty, so run 'db/migrate.sh up' instead of baselining"
    versions=()
    for f in "$MIGRATIONS_DIR"/*.sql; do
      v="$(basename "$f")"; v="${v%%_*}"
      if [[ ! "$v" > "$through" ]]; then versions+=("$v"); fi
    done
    {
      echo "CREATE TABLE IF NOT EXISTS public.schema_migrations (version varchar(255) PRIMARY KEY);"
      for v in "${versions[@]}"; do
        echo "INSERT INTO public.schema_migrations (version) VALUES ('$v') ON CONFLICT DO NOTHING;"
      done
    } | psql_owner >/dev/null
    echo "baselined through $through: ${versions[*]}"
    dbmate status
    ;;
  *)
    sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
