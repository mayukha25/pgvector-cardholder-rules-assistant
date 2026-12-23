#!/usr/bin/env bash
# Integration tests for db/migrations and the compose migrate service.
#
#   scripts/test_migrations.sh
#
# 1 Fresh      empty database + roles bootstrap, then migrate: exit 0 and 8 rows in schema_migrations
# 2 Repeat     migrate again: nothing applied, identical schema dump
# 3 Old DB     built the old way from commit fced887 (sql/01 to 09) with seeded rulebook rows, then migrate:
#              same schema (minus schema_migrations) and role settings as scenario 1, no rows lost or changed
# 4 Rollback   a deliberately broken ninth file: non-zero exit and none of its changes visible
# 5 Compose    docker compose --profile app up -d in its own project: migrate exits 0, the orchestrator starts,
#              one chat question is answered
# 6 Baseline   old database from fced887, db/migrate.sh baseline --through 08, then up: only 09 is applied, a second
#              up applies nothing, the schema equals the fresh database's; a bad number or an empty database is refused
#
# Everything runs in throwaway containers, volumes, networks and a throwaway compose project, with test passwords.
# The running stack and its data are never used or changed. Cleanup happens on exit, also after a failure.
# Scenario 5 needs a model server on the host's port 11434 with nomic-embed-text and the chat model
# (CHAT_MODEL, default rulebook-clerk-v3, the project's fine-tuned model; the base llama3.2:3b escalates instead of answering); it is only read from, and it builds the orchestrator and worker images.
# Prints PASS or FAIL per scenario; the exit code is non-zero if any failed.
# SKIP_COMPOSE_SMOKE=1 skips scenario 5 (printed as SKIP, not counted as a failure), for machines with no model server.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

RUN="t06_$$"
NET="${RUN}_net"
PW="t06testpw"
PGIMG="pgvector/pgvector:pg18"
DBMATE_IMAGE="$(awk '/^  migrate:/{f=1} f && /image:/{print $2; exit}' docker-compose.yml)"
OLD_COMMIT="fced887"
CHAT_MODEL="${CHAT_MODEL:-rulebook-clerk-v3}"
SMOKE_PROJECT="${RUN}_smoke"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/t06.XXXXXX")"
CONTAINERS=""; VOLUMES=""; SMOKE_UP=0; FAILED=0; SKIPPED=0; REASON=""

dc() { docker compose -p "$SMOKE_PROJECT" --env-file "$TMP/smoke.env" -f "$ROOT/docker-compose.yml" -f "$TMP/smoke.override.yml" --profile app "$@"; }

cleanup() {
  [ "$SMOKE_UP" = 1 ] && dc down -v --remove-orphans >/dev/null 2>&1
  [ -n "$CONTAINERS" ] && docker rm -f -v $CONTAINERS >/dev/null 2>&1
  [ -n "$VOLUMES" ] && docker volume rm -f $VOLUMES >/dev/null 2>&1
  docker network rm "$NET" >/dev/null 2>&1
  rm -rf "$TMP"
}
trap cleanup EXIT

# ---------------------------------------------------------------- helpers
start_pg() {  # start_pg NAME [extra docker run args]: a throwaway database with its own volume, waits until it accepts connections
  local name="$1"; shift
  docker volume create "${RUN}_$name" >/dev/null && VOLUMES="$VOLUMES ${RUN}_$name"
  docker run -d --name "${RUN}_$name" --network "$NET" -v "${RUN}_$name:/var/lib/postgresql" \
    -e POSTGRES_DB=bank_aidb -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD="$PW" \
    -e LOADER_DB_PASSWORD="l$PW" -e WORKER_DB_PASSWORD="w$PW" -e APP_DB_PASSWORD="a$PW" "$@" "$PGIMG" >/dev/null || return 1
  CONTAINERS="$CONTAINERS ${RUN}_$name"
  for _ in $(seq 1 60); do
    docker exec "${RUN}_$name" pg_isready -h 127.0.0.1 -U postgres -d bank_aidb >/dev/null 2>&1 && return 0
    sleep 2
  done
  return 1
}
ROLES_MOUNT="$ROOT/sql/01_roles.sh:/docker-entrypoint-initdb.d/01_roles.sh:ro"

q() { docker exec "${RUN}_$1" psql -U postgres -d bank_aidb -At -v ON_ERROR_STOP=1 -c "$2"; }

migrate() {  # migrate NAME MIGRATIONS_DIR: dbmate up as the postgres role, as the compose migrate service does
  docker run --rm --network "$NET" \
    -e DATABASE_URL="postgres://postgres:$PW@${RUN}_$1:5432/bank_aidb?sslmode=disable" \
    -e DBMATE_MIGRATIONS_DIR=/migrations -e DBMATE_NO_DUMP_SCHEMA=true \
    -v "$2:/migrations:ro" "$DBMATE_IMAGE" up
}

dump() {  # dump NAME keep|drop: schema-only dump without comments or session noise; drop removes dbmate's own table
  docker exec "${RUN}_$1" pg_dump -U postgres -d bank_aidb --schema-only | python3 -c '
import re, sys
t = sys.stdin.read()
t = "\n".join(l for l in t.splitlines() if not re.match(r"(--|SET |SELECT pg_catalog.set_config|\\(un)?restrict)", l))
if sys.argv[1] == "drop":
    t = re.sub(r"CREATE TABLE public\.schema_migrations \(.*?\);\n", "", t, flags=re.S)
    t = re.sub(r"ALTER TABLE public\.schema_migrations OWNER TO postgres;\n", "", t)
    t = re.sub(r"ALTER TABLE ONLY public\.schema_migrations\n    ADD CONSTRAINT schema_migrations_pkey PRIMARY KEY \(version\);\n", "", t)
print(re.sub(r"\n{2,}", "\n\n", t).strip())' "$2"
}

role_settings() {  # settings stored per role or database, which pg_dump --schema-only does not include
  q "$1" "select coalesce(r.rolname, '*') || ' ' || array_to_string(s.setconfig, ',')
          from pg_db_role_setting s left join pg_roles r on r.oid = s.setrole
          where s.setdatabase in (0, (select oid from pg_database where datname = 'bank_aidb')) order by 1"
}

# ---------------------------------------------------------------- scenarios (set REASON and return 1 on failure)
s1_fresh() {
  start_pg fresh -v "$ROLES_MOUNT" || { REASON="the database did not start"; return 1; }
  migrate fresh "$ROOT/db/migrations" || { REASON="migrate exited non-zero"; return 1; }
  local n; n="$(q fresh "select count(*) from schema_migrations")"
  [ "$n" = 8 ] || { REASON="schema_migrations has $n rows, expected 8"; return 1; }
  dump fresh keep > "$TMP/fresh_full.sql"
  dump fresh drop > "$TMP/fresh_schema.sql"
  role_settings fresh > "$TMP/fresh_roles.txt"
}

s2_repeat() {
  [ -s "$TMP/fresh_full.sql" ] || { REASON="scenario 1 did not complete"; return 1; }
  local out rc
  out="$(migrate fresh "$ROOT/db/migrations" 2>&1)"; rc=$?
  echo "$out"
  [ "$rc" = 0 ] || { REASON="second migrate exited non-zero"; return 1; }
  echo "$out" | grep -q "Applying" && { REASON="a migration was applied again"; return 1; }
  [ "$(q fresh "select count(*) from schema_migrations")" = 8 ] || { REASON="schema_migrations changed"; return 1; }
  dump fresh keep > "$TMP/repeat_full.sql"
  diff "$TMP/fresh_full.sql" "$TMP/repeat_full.sql" || { REASON="the schema dump changed"; return 1; }
}

s3_old_database() {
  [ -s "$TMP/fresh_schema.sql" ] || { REASON="scenario 1 did not complete"; return 1; }
  git cat-file -e "$OLD_COMMIT^{commit}" 2>/dev/null || { REASON="commit $OLD_COMMIT is not in this clone"; return 1; }
  mkdir -p "$TMP/old" && git archive "$OLD_COMMIT" sql | tar -x -C "$TMP/old" || { REASON="cannot extract sql/ from $OLD_COMMIT"; return 1; }
  [ "$(ls "$TMP"/old/sql/[0-9][0-9]_* | wc -l | tr -d ' ')" = 9 ] || { REASON="expected files 01 to 09 in $OLD_COMMIT"; return 1; }
  start_pg old -v "$TMP/old/sql:/docker-entrypoint-initdb.d:ro" || { REASON="the old-style database did not start"; return 1; }
  q old "insert into core.bank_rulebook (rule_id, bian_domain, card_tier, vendor_id, rule_title, clause_text) values
    ('T06-001','Card Case','standard_credit','TESTBANK','Late payment fee','A late payment fee of \$30 applies when the minimum payment is not received by the due date.'),
    ('T06-002','Reward Points Account','standard_credit','TESTBANK','Reward points expiry','Reward points expire after 24 months of account inactivity.'),
    ('T06-003','Fraud Evaluation','preferred_rewards','TESTBANK','Zero fraud liability','You are not liable for unauthorised transactions reported within 60 days.')" >/dev/null \
    || { REASON="could not seed rulebook rows"; return 1; }
  local rows="select count(*) || ':' || md5(string_agg(t::text, '|' order by rule_id)) from core.bank_rulebook t"
  local jobs="select count(*) from core.embedding_job"
  local before_rows after_rows before_jobs after_jobs
  before_rows="$(q old "$rows")"; before_jobs="$(q old "$jobs")"
  migrate old "$ROOT/db/migrations" || { REASON="migrate exited non-zero on the old database"; return 1; }
  after_rows="$(q old "$rows")"; after_jobs="$(q old "$jobs")"
  [ "$before_rows" = "$after_rows" ] || { REASON="rulebook rows changed or were lost ($before_rows -> $after_rows)"; return 1; }
  [ "$before_jobs" = "$after_jobs" ] || { REASON="embedding_job rows changed ($before_jobs -> $after_jobs)"; return 1; }
  dump old drop > "$TMP/old_schema.sql"
  diff "$TMP/fresh_schema.sql" "$TMP/old_schema.sql" || { REASON="schema differs from the fresh database"; return 1; }
  role_settings old > "$TMP/old_roles.txt"
  diff "$TMP/fresh_roles.txt" "$TMP/old_roles.txt" || { REASON="role settings differ from the fresh database"; return 1; }
  grep -q "mcp_assistant .*hnsw.iterative_scan=strict_order" "$TMP/old_roles.txt" || { REASON="hnsw.iterative_scan is missing on mcp_assistant"; return 1; }
}

s4_failure_rolls_back() {
  cp -R "$ROOT/db/migrations" "$TMP/broken" || return 1
  cat > "$TMP/broken/20261216000010_t06_broken.sql" <<'SQL'
-- migrate:up
CREATE TABLE core.t06_broken_should_not_exist (id integer);
INSERT INTO core.bank_rulebook (rule_id) VALUES ('t06-broken');
-- migrate:down
SQL
  start_pg broken -v "$ROLES_MOUNT" || { REASON="the database did not start"; return 1; }
  migrate broken "$TMP/broken" && { REASON="migrate exited 0 although the ninth file is broken"; return 1; }
  [ "$(q broken "select to_regclass('core.t06_broken_should_not_exist') is null")" = t ] || { REASON="the broken file's table is visible"; return 1; }
  [ "$(q broken "select count(*) from schema_migrations")" = 8 ] || { REASON="expected exactly the 8 good migrations recorded"; return 1; }
}

s5_compose_smoke() {
  curl -s -m 5 127.0.0.1:11434/api/tags | grep -q "nomic-embed-text" && curl -s -m 5 127.0.0.1:11434/api/tags | grep -q "\"$CHAT_MODEL" \
    || { REASON="needs a model server on 127.0.0.1:11434 with nomic-embed-text and $CHAT_MODEL"; return 1; }
  cat > "$TMP/smoke.env" <<EOF
POSTGRES_PASSWORD=p$PW
LOADER_DB_PASSWORD=l$PW
WORKER_DB_PASSWORD=w$PW
APP_DB_PASSWORD=a$PW
CONTAINER_OLLAMA_HOST=http://host.docker.internal:11434
CHAT_MODEL=$CHAT_MODEL
EOF
  cat > "$TMP/smoke.override.yml" <<EOF
services:
  postgres-ai:
    container_name: ${RUN}_s_postgres
    ports: !reset []
  ollama:
    container_name: ${RUN}_s_ollama
    ports: !reset []
  embedding-worker:
    container_name: ${RUN}_s_worker
  orchestrator:
    container_name: ${RUN}_s_orchestrator
    ports: !reset []
EOF
  SMOKE_UP=1
  dc up -d || { REASON="docker compose up -d failed (a failed migrate stops it here)"; return 1; }
  local mig orch exitcode
  mig="$(dc ps -a -q migrate)"; orch="$(dc ps -q orchestrator)"
  exitcode="$(docker inspect -f '{{.State.ExitCode}}' "$mig" 2>/dev/null)"
  [ "$exitcode" = 0 ] || { REASON="migrate exit code is '$exitcode'"; return 1; }
  [ "$(docker inspect -f '{{.State.Running}}' "$orch" 2>/dev/null)" = true ] || { REASON="the orchestrator is not running"; return 1; }
  docker exec "${RUN}_s_postgres" psql -U postgres -d bank_aidb -At -c "insert into core.bank_rulebook
    (rule_id, bian_domain, card_tier, vendor_id, rule_title, clause_text) values
    ('T06-SMOKE-1','Payment Execution','standard_credit','TESTBANK','Late payment fee',
     'Late payment fee: \$30.')" >/dev/null \
    || { REASON="could not seed the smoke rule"; return 1; }
  for _ in $(seq 1 60); do   # the worker embeds the rule through the job queue
    [ "$(docker exec "${RUN}_s_postgres" psql -U postgres -d bank_aidb -At -c "select count(*) from core.bank_rulebook where embedding is not null")" = 1 ] && break
    sleep 2
  done
  local reply
  cat > "$TMP/ask.py" <<'PY'
import json, urllib.request
req = urllib.request.Request("http://localhost:8000/api/v1/chat", headers={"Content-Type": "application/json"},
    data=json.dumps({"query": "What is the late payment fee?", "vendor_id": "TESTBANK", "customer_tier": "standard_credit"}).encode())
print(urllib.request.urlopen(req, timeout=240).read().decode())
PY
  for _ in $(seq 1 30); do   # wait for the API, then ask one question
    reply="$(docker exec -i "$orch" python - < "$TMP/ask.py" 2>&1)" && break
    sleep 2
  done
  echo "$reply"
  echo "$reply" | python3 -c 'import json,sys; d=json.loads(sys.stdin.read().strip().splitlines()[-1]); sys.exit(0 if d.get("status")=="SUCCESS" and d.get("response") else 1)' \
    || {
      docker exec "${RUN}_s_postgres" psql -U postgres -d bank_aidb -At -c \
        "select execution_status, guardrail_violations from api.chat_audit_log order by 1 desc limit 3"
      REASON="the chat question did not get an answer (status: $(echo "$reply" | tail -1 | cut -c1-120))"; return 1
    }
}

mig_sh() {  # mig_sh CONTAINER_SUFFIX ARGS...: db/migrate.sh against a throwaway database
  local name="$1"; shift
  PG_CONTAINER="${RUN}_$name" DOCKER_NETWORK="$NET" DBMATE_IMAGE="$DBMATE_IMAGE" \
    DATABASE_URL="postgres://postgres:$PW@${RUN}_$name:5432/bank_aidb?sslmode=disable" "$ROOT/db/migrate.sh" "$@"
}

s6_baseline() {
  [ -s "$TMP/fresh_schema.sql" ] || { REASON="scenario 1 did not complete"; return 1; }
  git cat-file -e "$OLD_COMMIT^{commit}" 2>/dev/null || { REASON="commit $OLD_COMMIT is not in this clone"; return 1; }
  mkdir -p "$TMP/old6" && git archive "$OLD_COMMIT" sql | tar -x -C "$TMP/old6" || { REASON="cannot extract sql/ from $OLD_COMMIT"; return 1; }
  start_pg baseline -v "$TMP/old6/sql:/docker-entrypoint-initdb.d:ro" || { REASON="the old-style database did not start"; return 1; }
  start_pg emptydb -v "$ROLES_MOUNT" || { REASON="the empty database did not start"; return 1; }

  # refusals first: they must change nothing
  mig_sh baseline baseline --through 99 && { REASON="baseline accepted a number that matches no migration"; return 1; }
  [ "$(q baseline "select to_regclass('public.schema_migrations') is null")" = t ] || { REASON="a refused baseline still created schema_migrations"; return 1; }
  mig_sh emptydb baseline --through 08 && { REASON="baseline accepted an empty database"; return 1; }
  [ "$(q emptydb "select to_regclass('public.schema_migrations') is null")" = t ] || { REASON="baselining an empty database still created schema_migrations"; return 1; }

  mig_sh baseline baseline --through 08 || { REASON="baseline --through 08 failed"; return 1; }
  [ "$(q baseline "select count(*) from schema_migrations")" = 7 ] || { REASON="baseline did not record exactly 7 versions"; return 1; }
  local out; out="$(migrate baseline "$ROOT/db/migrations" 2>&1)" || { echo "$out"; REASON="up after baseline failed"; return 1; }
  echo "$out"
  [ "$(echo "$out" | grep -c '^Applying')" = 1 ] && echo "$out" | grep -q '^Applying: 20261216000009_' \
    || { REASON="up after baseline must apply only 09"; return 1; }
  out="$(migrate baseline "$ROOT/db/migrations" 2>&1)" || { echo "$out"; REASON="second up failed"; return 1; }
  echo "$out"
  echo "$out" | grep -q '^Applying' && { REASON="the second up applied a migration again"; return 1; }
  [ "$(q baseline "select count(*) from schema_migrations")" = 8 ] || { REASON="schema_migrations does not have 8 rows"; return 1; }
  dump baseline drop > "$TMP/baseline_schema.sql"
  diff "$TMP/fresh_schema.sql" "$TMP/baseline_schema.sql" || { REASON="schema differs from the fresh database"; return 1; }
}

# ---------------------------------------------------------------- runner
run() {  # run N TITLE FUNCTION
  local n="$1" title="$2" fn="$3" log="$TMP/scenario_$1.log"
  REASON=""
  if "$fn" >"$log" 2>&1; then
    echo "PASS  $n  $title"
  else
    echo "FAIL  $n  $title${REASON:+: $REASON}"
    tail -8 "$log" | sed 's/^/        /'
    FAILED=$((FAILED + 1))
  fi
}

[ -n "$DBMATE_IMAGE" ] || { echo "FAIL  cannot read the migrate service's image from docker-compose.yml"; exit 1; }
docker info >/dev/null 2>&1 || { echo "FAIL  Docker is not running"; exit 1; }
docker network create "$NET" >/dev/null || exit 1
echo "migrations tested with $DBMATE_IMAGE on $PGIMG (run $RUN)"

run 1 "Fresh: bootstrap then migrate, 8 rows in schema_migrations" s1_fresh
run 2 "Repeat: nothing applied, identical schema dump" s2_repeat
run 3 "Old database ($OLD_COMMIT) migrated: same schema, role settings and rows" s3_old_database
run 4 "Failure rolls back: broken ninth file leaves no trace" s4_failure_rolls_back
if [ "${SKIP_COMPOSE_SMOKE:-}" = 1 ]; then   # for machines without a model server, such as CI runners
  echo "SKIP  5  Compose smoke test (SKIP_COMPOSE_SMOKE=1: it needs a model server)"; SKIPPED=$((SKIPPED + 1))
else
  run 5 "Compose smoke test: migrate exits 0, orchestrator starts, a question is answered" s5_compose_smoke
fi
run 6 "Baseline: old database, baseline --through 08, up applies only 09, bad input refused" s6_baseline

echo
note=""; [ "$SKIPPED" -gt 0 ] && note=" ($SKIPPED skipped)"
if [ "$FAILED" = 0 ]; then echo "ALL $((6 - SKIPPED)) SCENARIOS RUN PASSED$note"; else echo "$FAILED of $((6 - SKIPPED)) scenarios FAILED$note"; fi
[ "$FAILED" = 0 ]
