"""Developer task briefs: one entry per task in eng_tasks.WORK_PACKAGES, written in batches.

Each brief answers: what is the task, what is the goal (with notes a developer needs), which files change and what to do in
each (with a paste-ready prompt in words, never code), the unit tests, whether an integration test is required, and when it
is done. `build_task_briefs.py` turns this into one PDF per work package and one markdown file per task.

Brief fields
  conf   "Firm": files and lines checked against the code on main.  "Provisional": depends on a decision or on code that
         does not exist yet; re-check against the real code when the task's wave starts.
  why    one line saying why a brief is Provisional (only then)
  built  as-built note for a task that is already built or partly built
  goal   plain-language goal
  notes  developer notes: facts found in the code, traps, decisions to take first
  files  list of F(path, change, prompt); prompt None means the file is already built and only needs review
  unit   unit test steps
  integ  ("no", reason) or ("yes", [steps]); integration tests run once per work package through the checkpoint script,
         the steps here feed that script and are not run after every task
Batch 1 covers WP0 and WP1.
"""


def F(path, change, prompt=None):
    return (path, change, prompt)


NO_CODE = ("Words only: no application code is written in this brief. The coding agent writes the code from the prompts; "
           "Claude reviews the diff.")

BRIEFS = {}

# ------------------------------------------------------------------------------------------------------ WP0
BRIEFS["T0.1"] = dict(
    conf="Firm",
    goal="Keep the repository small and readable, so a new person can clone it, see only real changes in git status, and build "
         "without noise.",
    notes=[
        "`.gitignore` has 5,729 lines, almost all of them single files inside `venv/`. Nothing under `venv/` is tracked (0 files), "
        "so replacing the list with the pattern `venv/` changes no tracked file.",
        "Three tracked files do not belong in a shared repository: `.DS_Store`, `.claude/settings.json` and "
        "`.vscode/settings.json` (personal editor settings; the first is yours and is modified locally). `git rm --cached` stops "
        "tracking them and keeps the copies on disk. Decide first whether `.vscode/settings.json` holds anything the team needs.",
        "Keep `.env` ignored: it holds the database passwords. Add `.claude/settings.local.json` to the ignore list.",
        "Do NOT ignore `training/logs/`, `training/data*/` or `training/reports/`. The training report generator "
        "(`docs/tools/build_training_report.py`) reads the recorded logs and exam reports, and they are the evidence for the "
        "model's results. Ignore only what can be rebuilt: `training/adapters/`, `training/fused/`, `training/.venv/`.",
    ],
    files=[
        F(".gitignore",
          "Replace the 5,729 lines with grouped directory patterns, under 40 lines, one comment per group: Python environments "
          "(`venv/`, `.venv/`, `training/.venv/`), Python caches (`__pycache__/`, `*.pyc`, `.pytest_cache/`), secrets (`.env`), "
          "operating-system and editor files (`.DS_Store`, `.vscode/`, `.claude/settings.local.json`), rebuildable training "
          "output (`training/adapters/`, `training/fused/`).",
          "Rewrite .gitignore as grouped directory patterns in under 40 lines, with one comment per group. Keep .env ignored. Do not "
          "ignore training/logs, training/data*, or training/reports, because the report generator reads them. Before saving, run "
          "git status --short and git ls-files -i -c --exclude-standard, and show me both outputs. The second command must list "
          "no tracked file that the new rules would ignore, except the three personal files I am about to untrack."),
        F("(git index) .DS_Store, .vscode/settings.json, .claude/settings.json",
          "Stop tracking the three personal files without deleting them from disk, in a separate commit.",
          "In a separate commit named 'Stop tracking personal files', run git rm --cached on .DS_Store and .vscode/settings.json. "
          "Ask me before doing the same to .claude/settings.json. Confirm the files are still on disk afterwards."),
        F("tests/test_repo_hygiene.py (new)",
          "Guard so the mess cannot return.",
          "Create tests/test_repo_hygiene.py with plain pytest checks that call git: .gitignore has fewer than 40 lines; "
          "git ls-files lists no .DS_Store, nothing under venv/, no __pycache__; git check-ignore confirms .env, "
          "venv/bin/python and __pycache__/x.pyc are ignored; and training/logs, training/reports and training/data-3000 "
          "are NOT ignored."),
    ],
    unit=["`.gitignore` is under 40 lines.",
          "No tracked `.DS_Store`, no tracked path under `venv/` or `__pycache__/`.",
          "`.env` is ignored; `training/logs/`, `training/reports/` and `training/data-3000/` are not."],
    integ=("no", "Git-only change. The work package checkpoint proves it with a fresh clone and build."),
)

BRIEFS["T0.2"] = dict(
    conf="Firm",
    built="The generator was rebuilt on 12 Dec 2026 (`docs/tools/build_training_report.py`, commit e193a94), so the plan's status "
          "'generator lost' is out of date and should read Partly built. The open part is the per-release evidence folder.",
    goal="Anyone can regenerate the model training report from recorded files, and every released model keeps its exam evidence "
         "together in one place.",
    notes=[
        "Evidence today is spread over `training/reports/frozen/` (exam JSON, failures, rescored), `training/reports/release-3000/` "
        "and `training/logs/*.log`; the generator reads the logs and the exam reports.",
        "Define one release record per model version: `training/reports/releases/<model>/` holding the exam JSON files, the "
        "failures file, the training log, the dataset manifest, and a `manifest.json` with the sha256 and size of each file. "
        "T0.3's registry manifest points at this folder.",
        "Change the generator's input paths in the same commit that moves files, so the report never stops building.",
        "T0.1 must keep `training/logs/` and `training/reports/` tracked until this task has moved what is needed.",
    ],
    files=[
        F("training/release_record.py (new)",
          "Two commands: `build <model>` writes the folder's manifest.json; `verify <model>` recomputes every hash and fails "
          "on any difference or missing file. T0.3 reuses it.",
          "Create training/release_record.py with a build command that lists every file in a release folder with its sha256, size "
          "and a one-line description, and a verify command that recomputes them and exits non-zero on any mismatch or missing "
          "file. Use only the standard library."),
        F("training/reports/releases/rulebook-clerk-v3/ (new folder)",
          "Copy (use git mv for tracked files) the v3 exam JSON files, the failures files, the v3 training log and "
          "`training/data-3000/manifest.json` into the release folder, then run the build command.",
          "Create training/reports/releases/rulebook-clerk-v3 and move into it the frozen v3 exam reports, their failures files, "
          "the v3 training log and the data-3000 manifest, using git mv. Run release_record build for it and commit the manifest."),
        F("docs/tools/build_training_report.py",
          "Read inputs from the release folders. Add a `--check` mode that rebuilds into a temporary file and fails when a number "
          "in the report's tables differs from the committed one.",
          "Update build_training_report.py to read from training/reports/releases/*. Add a --check option that regenerates into a "
          "temporary file, compares the numeric tables with docs/Model-Training-Report.pdf's source data, and exits non-zero on any "
          "difference. Do not change the report's wording or layout."),
        F("training/README.md",
          "Document the release record: what goes in, how to build and verify the manifest, and that frozen files are never edited.",
          "Add a section 'Release record' to training/README.md: the folder layout, the two commands, and the rule that a frozen "
          "file is never edited, only superseded by a new release folder."),
    ],
    unit=["`tests/test_release_record.py`: build then verify passes on a temporary folder; changing one byte makes verify fail; "
          "deleting a file makes verify fail.",
          "`tests/test_training_report_inputs.py`: every frozen exam JSON parses and has the keys the generator reads."],
    integ=("no", "File-level work with no running service. The WP0 checkpoint regenerates the report and runs `--check`."),
)

BRIEFS["T0.3"] = dict(
    conf="Provisional",
    why="The object-storage product is not chosen (decision in T0.7), and the fused model files exist only on the training Mac.",
    goal="The fine-tuned model stops living on one workstation: any clean machine can restore a named version and prove it "
         "is the same bytes.",
    notes=[
        "Today `training/export_to_ollama.sh` fuses `training/adapters/adapters.safetensors` into `training/fused/$NAME` and "
        "registers it with Ollama as int4. `adapters/` and `fused/` exist only on the training Mac.",
        "T0.5 writes `deploy/models.lock` (Ollama digests, through `scripts/pins.py models`). That pins what Ollama holds; the "
        "registry stores the files themselves. Keep both and link them by sha256.",
        "Write against a tiny storage interface (put, get, exists by key) with two backends: a local folder for tests and an "
        "S3-compatible one (MinIO for the pilot). T11.19 later turns this into the bank-neutral object-storage adapter.",
        "For v0 the 'signer' is the publisher's name plus a sha256 over the manifest. Real signing comes with the model "
        "assurance work (WP9).",
        "The real artefact is about 2 GB. Unit tests use a few kilobytes of stand-in files; the full size is tried once by hand.",
    ],
    files=[
        F("training/registry.py (new)",
          "Three functions and a small command line: publish a version, fetch it into a folder, verify a folder. The manifest "
          "holds base model, adapter file, quantisation, sha256 of every file, the release record reference (T0.2), signer, date.",
          "Create training/registry.py. publish(version) uploads the fused model and adapter plus a manifest.json (base model, "
          "quantisation, sha256 and size of each file, a pointer to the T0.2 release record, signer, date). fetch(version, folder) "
          "downloads and verifies every hash before moving files into place and leaves nothing half-written on failure. "
          "verify(folder) re-checks. Storage is behind put/get/exists with a local-folder backend and an S3-compatible backend; "
          "choose the backend from REGISTRY_URL."),
        F("training/export_to_ollama.sh",
          "After a successful fuse and `ollama create`, publish to the registry when REGISTRY_URL is set; otherwise print a clear "
          "'not published' line and carry on.",
          "At the end of training/export_to_ollama.sh, call the registry publish for $NAME when REGISTRY_URL is set, and print a "
          "visible 'not published to the registry' warning when it is not. Do not change the fuse or Ollama steps."),
        F("docs/runbook-restore-model.md (new)",
          "Step-by-step: fetch a version, verify, `ollama create`, run the smoke exam.",
          "Write a short runbook: how to restore a model version on a clean machine from the registry, verify it, register it "
          "with Ollama, and run the coverage exam smoke test. Plain steps, one command each."),
        F("tests/test_registry.py (new)",
          "Unit tests on the local-folder backend.",
          "Create tests/test_registry.py using a temporary folder as the backend, with the cases listed under Unit tests."),
    ],
    unit=["Publish then fetch round-trips and verify passes.",
          "Flip one byte in the stored file: fetch refuses and leaves the destination folder empty.",
          "A manifest missing a required field (base model, quantisation, signer, release record) is rejected.",
          "Publishing the same version twice is refused unless forced."],
    integ=("yes", ["Start a MinIO container with a test bucket (on the internal network, no published port).",
                   "Publish a stand-in model in CI; publish the real rulebook-clerk-v3 once by hand.",
                   "On an empty directory (or a fresh container) run fetch and verify: the hash check passes.",
                   "Run `ollama create` from the restored files and the coverage exam smoke test; it answers."]),
)

BRIEFS["T0.4"] = dict(
    conf="Firm",
    goal="One approved page that says what an AI agent in this system may and may not do, so the platform core (WP5) is built to "
         "a written rule.",
    notes=[
        "The eight sections come from the task: agent identity, tool allowlists, sandbox, approvals, budgets, trace, kill "
        "switch, autonomy levels. Read the plan's section on agents first and reuse the autonomy levels it already names.",
        "This is a drafting task. The agent drafts the structure and the rules the design already implies; the owners decide the "
        "numbers. Every number or choice the design does not fix is written as DECISION with the role that decides.",
        "Reviewers: the Responsible AI lead and the platform owner (named in T0.7). Sign-off is a table at the end, not an email.",
    ],
    files=[
        F("docs/harness-policy.md (new)",
          "One page, eight sections in the order above. Each section: the rule, who can change it, how it is checked. A sign-off "
          "table with role, name, date at the end.",
          "Draft docs/harness-policy.md in the eight sections listed in the brief. For each: one rule, who can change it, how it "
          "is checked. Where a number or choice is not fixed by the existing design documents, write 'DECISION: <role>' instead "
          "of inventing it. End with a sign-off table (role, name, date). Keep it to one printed page of text."),
        F("tests/test_docs_structure.py (new, shared by the document tasks)",
          "Checks required headings exist in each policy document.",
          "Create tests/test_docs_structure.py with a small helper that asserts a markdown file contains a list of required "
          "headings, and use it for docs/harness-policy.md (the eight sections plus Sign-off)."),
    ],
    unit=["All eight section headings and the sign-off table exist.",
          "Every `DECISION:` line names a role."],
    integ=("no", "A document; nothing runs."),
)

BRIEFS["T0.5"] = dict(
    conf="Firm",
    built="Built by Claude on 15 Dec before the vibe-coding rule, in the cloud workspace only. The 11 files sit uncommitted on "
          "your Mac and are not on main. They need your review and commit. Not done: image and model digests, and a real Docker "
          "build.",
    goal="A rebuild next month uses exactly the same inputs: the same base images, the same Python packages, the same model files.",
    notes=[
        "The done-when says 'identical digests'. A Docker image is not byte-identical between builds (timestamps), so the real "
        "test is identical inputs: base images by digest, packages by hash (`--require-hashes`), models by digest.",
        "Built: `requirements.lock`, `orchestrator/requirements.lock`, `workers/requirements.lock` (made with `uv pip compile "
        "--universal --python-version 3.11 --generate-hashes`); both Dockerfiles install with `--require-hashes`; "
        "`scripts/pins.py` (check, images, lock, models) refuses `:latest`; `tests/test_pins.py`; the README install section.",
        "To do on a machine that can reach Docker Hub and ghcr.io: run `scripts/pins.py images --set ollama/ollama=<version>` and "
        "pin the other floating images: `pgvector/pgvector:pg18`, `python:3.11-slim`, and the new `ghcr.io/amacneil/dbmate:2.39.0` "
        "of the `migrate` service (added by T0.6; check that `pins.py` handles a `ghcr.io/` reference). Then `pins.py models "
        "write`, then a real Docker build.",
        "When T1.5 is wired (T1.6), the orchestrator Dockerfile line `COPY app.py answer_contract.py ./` must also copy `pii.py`; "
        "T1.3 adds a JWT library, so the lock files must be regenerated then.",
        "Last test run: 151 passed; 3 failures in `tests/test_rescore.py` that also fail on main because training files are missing.",
    ],
    files=[
        F("requirements.lock, orchestrator/requirements.lock, workers/requirements.lock",
          "Generated with hashes. Regenerate whenever a requirements file changes.", None),
        F("orchestrator/Dockerfile, workers/Dockerfile",
          "Install with `--require-hashes` from the lock file.", None),
        F("scripts/pins.py, tests/test_pins.py",
          "Pinning checker and digest tool. Review, then extend to cover the `migrate` service's `ghcr.io` image.",
          "Review scripts/pins.py. Make sure the images command also covers the migrate service's ghcr.io/amacneil/dbmate image "
          "and any other image named in docker-compose.yml or a Dockerfile FROM line. Add a test for a ghcr.io reference."),
        F("docker-compose.yml, Dockerfile FROM lines",
          "Replace each floating tag with name:tag@sha256:digest, using the images command on a machine with registry access.",
          "On a machine with Docker Hub and ghcr.io access, run scripts/pins.py images with an explicit version for ollama/ollama "
          "(never latest), then scripts/pins.py check --strict. Commit the pinned docker-compose.yml and Dockerfile FROM lines."),
        F("deploy/models.lock",
          "Model digests written from the local Ollama.",
          "Run scripts/pins.py models write against the running Ollama, then models verify, and commit deploy/models.lock."),
    ],
    unit=["`tests/test_pins.py`: refuses `latest`; parses lock files; models verify fails on a changed digest; ghcr.io reference accepted."],
    integ=("yes", ["`pins.py check --strict` passes on main.",
                   "`docker compose build --no-cache` twice; compare installed package lists (`pip freeze`) and base image digests: identical.",
                   "`pins.py models verify` against a local Ollama passes."]),
)

BRIEFS["T0.6"] = dict(
    conf="Firm",
    built="Done and merged: PRs #11, #12 and #13 (main 231c99d). Reported results: 7 static tests pass and all 6 scenarios of "
          "`scripts/test_migrations.sh` pass. Open: baseline the live `bank_postgres`, pin the dbmate image digest (T0.5), CI (T11.4).",
    goal="Database changes arrive as numbered files that are applied automatically, on new and old databases alike.",
    notes=[
        "Tool: dbmate 2.39.0, run by a `migrate` service in compose. Migrations are `db/migrations/20261216000002_*.sql` to "
        "`…000009_*.sql`: the original SQL, plus the two dbmate markers. Rollbacks are not supported by design: restore a backup.",
        "`sql/01_roles.sh` remains a one-time bootstrap because creating roles with passwords cannot safely be repeated.",
        "`db/migrate.sh` runs `up`, `status` and `baseline --through NN`. Baseline records existing migrations as applied, for "
        "databases built the old way.",
        "Open step for you: baseline the live database (steps in `db/README.md`). Until then every `migrate` run re-queues "
        "renamed rules for embedding and empties the query cache.",
        "The done-when says 'CI runs them'. There is no CI yet; T11.4 closes that.",
    ],
    files=[
        F("db/migrations/20261216000002 … 20261216000009 (8 files)", "Original SQL with up and down markers.", None),
        F("docker-compose.yml", "`migrate` service (pinned tag), `01_roles.sh` as the only first-start script, app services wait for it.", None),
        F("db/migrate.sh, db/README.md", "Up, status, baseline. Documentation.", None),
        F("scripts/test_migrations.sh", "Six scenarios: fresh, repeat, old database, failed migration rolls back, compose smoke test, baseline.", None),
        F("tests/test_migration_files.py", "Seven static checks.", None),
        F("README.md, training/README.md, ingestion/parse_disclosure.py (comment)", "Updated to the migration workflow.", None),
    ],
    unit=["`tests/test_migration_files.py`: 7 passed."],
    integ=("yes", ["`scripts/test_migrations.sh`: six scenarios, all PASS as reported on 16 Dec 2026."]),
)

BRIEFS["T0.7"] = dict(
    conf="Firm",
    goal="The week-1 choices are written down with a named owner and a date, so later tasks can cite them.",
    notes=[
        "Decisions to record: environments (dev, staging, production); object-storage product; secrets-manager product; GPU "
        "hosts; the named platform owner, knowledge base owner and approver roles; and the owner of D-05.",
        "Several belong to the bank. Where unanswered, the row says OPEN with the question and the tasks it blocks: object "
        "storage blocks T0.3 and T11.19; secrets manager blocks T1.2; GPU hosts block T1.13; environments block T1.12.",
        "Dev, staging and production are not defined anywhere in the repo today: only one compose file exists. T1.1 adds a "
        "dev override on top of it.",
    ],
    files=[
        F("docs/decisions/week-1.md (new)",
          "A table: decision, options considered, choice, owner, date, tasks it blocks. OPEN rows list the question to ask.",
          "Create docs/decisions/week-1.md with one table row per decision named in the brief. Columns: decision, options, "
          "choice, owner, date, blocks tasks. Where nothing is decided write OPEN, the question to ask the bank, and the task IDs "
          "it blocks. Do not invent choices."),
        F("tests/test_decision_log.py (new)",
          "Checks every row is complete or marked OPEN, and that referenced task IDs exist.",
          "Create tests/test_decision_log.py: every row has an owner and date, or the word OPEN with at least one blocked task; "
          "every task ID mentioned exists in docs/tools/eng_tasks.py."),
    ],
    unit=["Every row is complete or OPEN.", "Every task ID in the log exists in `eng_tasks.py`."],
    integ=("no", "A document; nothing runs."),
)

BRIEFS["T0.8"] = dict(
    conf="Firm",
    goal="Departures from the architecture are decided in the open and written down, not drifted into.",
    notes=[
        "Light TOGAF: principles, an architecture board, a compliance review at each phase exit, and a dispensation form for "
        "any departure. The decision register (D-) and the building blocks already exist as the architecture repository: "
        "`docs/Architecture-Decision-Records.pdf` and the ArchiMate model in `docs/archimate/`.",
        "Keep it short. Four small documents, each one page.",
    ],
    files=[
        F("docs/governance/principles.md (new)",
          "The architecture principles, each with a reason and a test question for a reviewer.",
          "Draft docs/governance/principles.md from the principles already stated across the Solution Architecture and decision "
          "records. For each principle: one line, the reason, and a yes/no question a reviewer can ask. Mark anything you "
          "had to infer as PROPOSED."),
        F("docs/governance/board-and-reviews.md (new)",
          "Who sits on the architecture board, how often it meets, and the compliance review checklist used at each phase exit.",
          "Draft docs/governance/board-and-reviews.md: board roles (names left as DECISION), meeting rhythm, and a compliance "
          "review checklist for each phase exit."),
        F("docs/governance/dispensation-form.md (new)",
          "A form: decision ID, what departs, why, risk, expiry date, approver.",
          "Create the dispensation form with the six fields listed in the brief, plus a status field (requested, approved, "
          "expired)."),
    ],
    unit=["Required headings exist in the three documents.", "The dispensation form has all six fields."],
    integ=("no", "Documents; nothing runs. The done-when (first review held) is a meeting."),
)

# ------------------------------------------------------------------------------------------------------ WP1
BRIEFS["T1.1"] = dict(
    conf="Firm",
    goal="The database and the model server cannot be reached from outside the internal network.",
    notes=[
        "Today `docker-compose.yml` publishes `5432` (PostgreSQL) and `11434` (Ollama) on the host. Remove both.",
        "Removing them breaks daily work, which the plan did not mention: `ingestion/parse_disclosure.py` runs on your Mac and "
        "connects to `localhost:5432` (`DB_HOST`/`DB_PORT`); `ollama-mode.sh` and `training/coverage_exam.py` use "
        "`localhost:11434`.",
        "DECISION: keep a local-only convenience file `docker-compose.dev.yml` that publishes both ports on `127.0.0.1` only. "
        "The base file has no database or model port. Put `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml` in your "
        "local `.env` and your daily commands do not change. Production never uses the dev file.",
        "Port `8000` (the chat API) stays published: it is the gateway-facing API. In production the bank gateway sits in front "
        "of it; T1.3 adds authentication.",
        "Containers keep working: they reach each other by service name (`postgres-ai`, `ollama`) and native-Ollama mode uses "
        "`host.docker.internal`, which is unaffected.",
    ],
    files=[
        F("docker-compose.yml",
          "Delete the `ports` entries of `postgres-ai` and `ollama`. Leave `orchestrator`'s 8000.",
          "In docker-compose.yml remove the ports entries for postgres-ai (5432) and ollama (11434) and nothing else. Do not "
          "touch the orchestrator's 8000."),
        F("docker-compose.dev.yml (new)",
          "Local-only override publishing PostgreSQL and Ollama on 127.0.0.1.",
          "Create docker-compose.dev.yml that adds ports for postgres-ai and ollama bound to 127.0.0.1 only (never 0.0.0.0), "
          "with a header comment saying it is for local work and must not be used in staging or production."),
        F("README.md",
          "Step 3 and 4: explain the dev file, the COMPOSE_FILE line for .env, and that the ingestion script needs the dev file.",
          "Update README.md where it starts the stack and runs ingestion: explain docker-compose.dev.yml and the COMPOSE_FILE "
          "setting in .env, and say that production does not publish database or model ports."),
        F("ollama-mode.sh",
          "Comment only: the `DOCKER_FROM_MAC` address works only with the dev file.",
          "In ollama-mode.sh, add a comment next to DOCKER_FROM_MAC saying it needs the dev compose file. Change nothing else."),
        F("tests/test_compose_network.py (new)",
          "Static checks on both compose files, reusing the parsing helpers in `tests/test_migration_files.py`.",
          "Create tests/test_compose_network.py. Reuse the compose-reading helpers from tests/test_migration_files.py (move them "
          "to a shared tests/compose_utils.py). Assert the base file publishes no port for postgres-ai or ollama, and that every "
          "port in the dev file starts with 127.0.0.1."),
    ],
    unit=["Base compose: `postgres-ai` and `ollama` have no `ports`.",
          "Dev compose: every published port starts with `127.0.0.1`."],
    integ=("yes", ["Start with the base file only.",
                   "From a container on a different Docker network, try ports 5432 and 11434 on the host: both refused.",
                   "The orchestrator answers a chat question: services still talk on the internal network.",
                   "With the dev file added, `psql` and the Ollama API work from the Mac on 127.0.0.1 only."]),
)

BRIEFS["T1.2"] = dict(
    conf="Provisional",
    why="Needs the bank's secrets manager and certificate process (decisions in T0.7); the certificate and rotation mechanics "
        "change with the product chosen.",
    goal="Traffic between the services is encrypted and authenticated, and no secret sits in the repository or in an environment "
         "file in production.",
    notes=[
        "Today `docker-compose.yml` builds `DB_URI` strings with the passwords from `.env`, and `app.py` reads settings with "
        "`os.getenv` (lines 18 to 38). There is no `env()` function in `app.py`, despite the plan text.",
        "Add one small `secret(name)` helper used by the orchestrator and the worker: read the file named by `<NAME>_FILE` first "
        "(Docker or Kubernetes secrets), then fall back to the plain environment variable in dev only.",
        "`sql/01_roles.sh` sets role passwords from the environment once. Rotation is a separate step: "
        "`ALTER ROLE ... PASSWORD` followed by restarting the services; script and rehearse it.",
        "Ollama has no authentication of its own. Put it behind a gateway that checks a credential (or an mTLS sidecar); the "
        "orchestrator and worker then send that credential.",
        "TLS to PostgreSQL needs a server certificate, `ssl=on` and a `hostssl`-only access rule; clients then use "
        "`sslmode=verify-full` with the bank's CA file.",
    ],
    files=[
        F("docker-compose.yml",
          "Secrets as files (not environment), PostgreSQL started with TLS, Ollama behind the credential gateway.",
          "Change docker-compose.yml so database, model-gateway and application secrets are provided as mounted secret files "
          "and the services read them through *_FILE variables. Start PostgreSQL with ssl enabled using a certificate mounted "
          "from a secret. Keep a dev profile that still works from .env."),
        F("orchestrator/secrets.py (new) and workers/secrets.py (new)",
          "The `secret(name)` helper, with the file-first rule. Refuses plain environment secrets when `ENVIRONMENT` is not dev.",
          "Create a small secret(name) helper: read NAME_FILE if set, otherwise the plain NAME variable only when ENVIRONMENT "
          "is dev, otherwise raise an error that names the missing variable but never prints a value."),
        F("orchestrator/app.py, workers/embedding_worker.py",
          "Build `DB_URI` and the model credential through the helper; add `sslmode=verify-full` and the CA path.",
          "In orchestrator/app.py and workers/embedding_worker.py, obtain the database password and model credential through "
          "the secret helper and connect with sslmode=verify-full and the CA path. Do not change any query."),
        F("scripts/rotate_secrets.sh (new)",
          "Rotates one role's password and restarts the dependent services; prints no password.",
          "Create scripts/rotate_secrets.sh: generate a new password, run ALTER ROLE for the named role, update the secret "
          "source, restart the services that use it, and confirm they reconnect. It must never print the password."),
        F("tests/test_secrets.py (new)",
          "Unit tests for the helper.",
          "Create tests/test_secrets.py for the secret helper: the value in the file named by NAME_FILE wins over the plain NAME "
          "variable; with ENVIRONMENT set to production, a secret supplied only as a plain variable is refused; and the error "
          "message names the variable but never contains a secret value."),
    ],
    unit=["File value wins over the environment.",
          "With `ENVIRONMENT=production`, a secret supplied only as a plain environment variable is refused.",
          "The error message names the variable and contains no secret value."],
    integ=("yes", ["Connect with `sslmode=verify-full`: works. A plain, non-TLS connection is refused.",
                   "Rotation drill: rotate `mcp_assistant`'s password, restart the orchestrator, the chat still answers.",
                   "Secret scan of the repository (for example gitleaks) finds nothing."]),
)

BRIEFS["T1.3"] = dict(
    conf="Firm",
    why="The token check is firm. The mTLS variant stays provisional until the bank states whether its gateway uses mTLS or OAuth.",
    goal="Nobody reaches the chat endpoint without a valid token from the bank's gateway, and one customer cannot flood the system.",
    notes=[
        "Today `POST /api/v1/chat` (`handle_chat`, `app.py` line 146) accepts anyone. This is blocker B-01.",
        "Add a FastAPI dependency `require_identity` on that route. It reads `Authorization: Bearer`, verifies the signature "
        "against the gateway's published keys (JWKS), and checks `iss`, `aud`, `exp` and `nbf`. Accept only asymmetric "
        "algorithms (RS256 or ES256): reject `none` and every HS* algorithm.",
        "New settings: `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_FILE` or `AUTH_JWKS_URL`. A failed check returns 401 with a "
        "generic body and never says which check failed.",
        "Rate limit per customer (`sub`) and per `session_id`: an in-memory token bucket is enough for the pilot. With several "
        "orchestrator copies each one limits separately; the bank gateway is the real shared limit.",
        "A local bypass `AUTH_DISABLED=true` is allowed only when `ENVIRONMENT=dev`; the app refuses to start if it is set "
        "anywhere else.",
        "Add an unauthenticated `GET /healthz` for the compose health check (none exists today).",
        "A new library is needed (PyJWT with cryptography). Add it to `orchestrator/requirements.txt`, regenerate "
        "`orchestrator/requirements.lock` (T0.5), and add `auth.py` to the Dockerfile `COPY` line.",
    ],
    files=[
        F("orchestrator/auth.py (new)",
          "Token verification, the `Identity` object (subject and claims), the rate limiter, the startup safety check.",
          "Create orchestrator/auth.py with: a function that verifies a bearer token against the configured keys and returns an "
          "Identity (subject, claims); the checks listed in the brief; a per-subject and per-session token-bucket limiter "
          "returning 429; and a startup check that refuses AUTH_DISABLED outside dev. Never log tokens."),
        F("orchestrator/app.py",
          "Add the dependency to `handle_chat`, add `/healthz`, call the startup check in `lifespan`. No change to the answer logic.",
          "In orchestrator/app.py add require_identity as a dependency on the chat route, add an unauthenticated /healthz, and "
          "call the startup safety check from lifespan. Leave retrieval, generation and audit untouched."),
        F("orchestrator/requirements.txt, orchestrator/requirements.lock, orchestrator/Dockerfile",
          "Add the JWT library, regenerate the lock with hashes, copy `auth.py` into the image.",
          "Add PyJWT with cryptography support to orchestrator/requirements.txt, regenerate orchestrator/requirements.lock with "
          "hashes as scripts/pins.py describes, and add auth.py to the Dockerfile COPY line."),
        F("docker-compose.yml", "New `AUTH_*` and `ENVIRONMENT` settings and a health check on `/healthz`.",
          "Add AUTH_ISSUER, AUTH_AUDIENCE, AUTH_JWKS_FILE and ENVIRONMENT to the orchestrator service, and a health check that "
          "calls /healthz."),
        F("tests/test_auth.py (new)",
          "Unit tests with keys generated inside the test.",
          "Create tests/test_auth.py. Generate an RSA key pair in the test, serve it as a JWKS from memory, and cover the cases "
          "under Unit tests. Do not call a real identity provider."),
    ],
    unit=["Valid token: allowed.", "Expired, wrong audience, wrong issuer, not-yet-valid: 401.",
          "Token signed with another key, tampered payload, algorithm `none`, an HS256 token signed with the public key: 401.",
          "No header or a malformed header: 401; the body is identical for every failure.",
          "Rate limit: the Nth request in a minute is 429; another customer is unaffected.",
          "`AUTH_DISABLED=true` with `ENVIRONMENT=production`: the app refuses to start."],
    integ=("yes", ["Start the stack with a test token issuer (a small script that makes keys and tokens).",
                   "Over HTTP: no token, expired token and wrong-audience token each get 401; a good token gets an answer.",
                   "`/healthz` works without a token."]),
)

BRIEFS["T1.4"] = dict(
    conf="Firm",
    why="The code change is firm. The claim names that carry bank and card product are a decision with the bank (or a lookup in "
        "the card-account system).",
    goal="A customer can only ever read the rules of their own bank and card product, because both come from a verified "
         "identity, never from the request body.",
    notes=[
        "`ChatRequest` (`app.py` lines 88 to 92) lets the caller send `customer_tier` (default `standard_credit`) and `vendor_id` "
        "(default `CHASE`). Both are used by `retrieve_rules` (line 111) and the audit insert. A request that omits them silently "
        "searches Chase rules: that is risk m-04.",
        "Replace them with a `Scope(vendor_id, card_tier)` taken from the verified identity (T1.3): configurable claim names "
        "`AUTH_CLAIM_VENDOR` and `AUTH_CLAIM_TIER`, or a lookup in the card-account system later. A missing or unknown claim "
        "is a 403, never a default.",
        "Reject a body that still sends the old fields: `ChatRequest` forbids extra fields, so the caller gets a 422.",
        "Function signatures change: `retrieve_rules(scope, query)` and `generate_answer(rows, scope, query, t0)`.",
        "Documentation that must change: the README table of `ChatRequest` fields (lines 330 and 577 to 578), the HDFC example "
        "at line 571, and the `ask` examples (lines 717 and 756). Add a dev-only `scripts/make_test_token.py` so the examples keep working.",
        "Until this is live, the staff-assist pilot uses T1.16 (staff pick the product). This task replaces that path before any "
        "customer use.",
    ],
    files=[
        F("orchestrator/auth.py",
          "Add `scope_from_identity(identity)` returning vendor and card tier from the configured claims; 403 on a missing or unknown value.",
          "In orchestrator/auth.py add scope_from_identity that reads the claim names from AUTH_CLAIM_VENDOR and AUTH_CLAIM_TIER "
          "and returns a Scope. A missing or empty claim raises a 403. There must be no default value."),
        F("orchestrator/app.py",
          "Remove `customer_tier` and `vendor_id` from `ChatRequest`; forbid extra fields; pass the Scope to `retrieve_rules`, "
          "`generate_answer` and the audit insert.",
          "In orchestrator/app.py remove customer_tier and vendor_id from ChatRequest and set it to reject unknown fields. Take "
          "the scope from the verified identity and pass it to retrieve_rules, generate_answer and the audit insert. The audit "
          "log still records the tier."),
        F("scripts/make_test_token.py (new, dev only)",
          "Issues a signed test token for a given bank and tier, for local checks.",
          "Create scripts/make_test_token.py that signs a short-lived test token with a local dev key, taking vendor and tier as "
          "arguments. It must refuse to run when ENVIRONMENT is not dev."),
        F("README.md", "Replace the `ChatRequest` table and the curl examples that send `vendor_id` or `customer_tier`.",
          "Update README.md wherever ChatRequest, customer_tier or vendor_id are described or used in examples, to the token-based "
          "flow using scripts/make_test_token.py."),
        F("tests/test_identity_scope.py (new)", "Unit tests for the mapping and the rejection.",
          "Create tests/test_identity_scope.py: a request body that contains vendor_id or customer_tier is rejected with 422; "
          "claims map to the right vendor and tier; a missing or empty claim gives 403 and never a default value; and the audit "
          "insert uses the scope's tier, not anything from the body."),
    ],
    unit=["A body containing `vendor_id` or `customer_tier` returns 422.",
          "Claims map to the right scope; a missing or empty claim returns 403, never a default.",
          "The audit insert records the scope's tier, not anything from the body."],
    integ=("yes", ["Load rules for two banks into a test database.",
                   "Token for bank A: the answer cites only bank A rules, even when the question names bank B.",
                   "Token for bank B: the opposite. Neither token can ever retrieve the other's rules."]),
)

BRIEFS["T1.5"] = dict(
    conf="Firm",
    built="Built by Claude on 15 Dec before the vibe-coding rule. Files are uncommitted on your Mac (`orchestrator/pii.py`, "
          "`tests/pii_synth.py`, `tests/test_pii.py`); not on main and not yet wired into the app (that is T1.6). Needs your review and commit.",
    goal="One trusted function that masks personal data in a question, with measured recall and precision.",
    notes=[
        "`mask(text)` returns the masked text and counts per kind, never the values. It is idempotent.",
        "Masks: card numbers (Luhn check), long number strings, account numbers after a cue word, phone numbers, e-mail addresses, "
        "UPI handles, Aadhaar (checksum or cue), PAN, passport, voter ID and driving licence after a cue, OTP, CVV, PIN, "
        "dates of birth after a cue, and names after a cue (including lowercase after 'my name is').",
        "Measured on 1,000 synthetic questions (seed 20261215): all 131 card numbers masked; overall recall 98.6% (1,052 of "
        "1,067); names 89.7%; every other kind 100%; precision 100% (no false masks in 400 clean questions); 100,000-character "
        "hostile input takes at most 0.05 s. 37 tests pass.",
        "Known limits: names with no cue word, spelled-out digits, and street addresses. The weekly scan (T1.8) and real pilot "
        "data must tell us whether that is enough.",
    ],
    files=[
        F("orchestrator/pii.py", "The masking function.", None),
        F("tests/pii_synth.py", "Generates the 1,000 synthetic questions with known answers.", None),
        F("tests/test_pii.py", "37 tests, including the recall, precision and speed checks.", None),
    ],
    unit=["`tests/test_pii.py`: 37 passed (card numbers, idempotence, no value leaks, recall and precision thresholds, speed)."],
    integ=("no", "A pure function. The integration check belongs to T1.6, which wires it into the database writes."),
)

BRIEFS["T1.6"] = dict(
    conf="Firm",
    goal="No personal data is ever stored: both the audit log and the question cache hold only masked text.",
    notes=[
        "Two places write the customer's words: the cache insert in `get_query_vector` (`app.py` line 105, column `raw_query`) and "
        "the audit insert in `handle_chat` (lines 184 to 191, column `user_query`).",
        "Mask once, early: `masked = mask(req.query).text` at the top of `handle_chat`, then use it for the cache key, the "
        "embedding, the prompt and the audit insert, so the raw text never travels further. Also mask the stored answer text "
        "(`generated_response`) in case it echoes the question.",
        "Existing rows: a SQL migration cannot run the Python masker. Do both: a migration that clears the cache (it is a "
        "24-hour cache), and a one-off script that masks `api.chat_audit_log.user_query` in place, run as the table owner "
        "(`mcp_assistant` cannot update). The script logs counts only, never values.",
        "The orchestrator Dockerfile line `COPY app.py answer_contract.py ./` must also copy `pii.py` (and `auth.py` from T1.3).",
    ],
    files=[
        F("orchestrator/app.py",
          "Mask at the top of `handle_chat`; use the masked text everywhere downstream, including both inserts.",
          "In orchestrator/app.py, mask the incoming question once at the top of handle_chat with pii.mask, and use only the masked "
          "text for the cache key, the embedding, the prompt and the audit insert. Mask the stored answer text too. Do not change "
          "answer behaviour."),
        F("orchestrator/Dockerfile", "Copy `pii.py` into the image.",
          "Add pii.py to the COPY line in orchestrator/Dockerfile, next to app.py and answer_contract.py, so the image contains "
          "the masking module. Do not change anything else in the file."),
        F("db/migrations/<timestamp>_clear_query_cache.sql (new, via dbmate new)",
          "Delete the cache rows made before masking existed.",
          "Create a dbmate migration that deletes all rows of api.query_embedding_cache, with the marker comments and a note "
          "saying why. Do not change other tables."),
        F("scripts/redact_audit_log.py (new)",
          "One-off script, run as the owner: masks `user_query` in existing audit rows in batches; prints counts only; safe to re-run.",
          "Create scripts/redact_audit_log.py. It connects as the table owner, masks api.chat_audit_log.user_query in batches with "
          "pii.mask, and prints only counts. Running it twice must change nothing the second time."),
        F("tests/test_masked_storage.py (new)", "Unit tests with the database layer replaced by a recorder.",
          "Create tests/test_masked_storage.py: call handle_chat with a fake database cursor and a fake model and record every "
          "SQL parameter; assert no raw card number, e-mail or phone appears in any of them."),
    ],
    unit=["With a card number, phone and e-mail in the question, none appears in any recorded SQL parameter.",
          "The cache key is built from the masked text, so two questions that differ only in a card number share one cache row.",
          "The redaction script run twice changes nothing the second time."],
    integ=("yes", ["Through the real stack, ask a question that contains a fake card number, a phone and an e-mail.",
                   "Scan both tables for the patterns: zero matches.",
                   "Run the redaction script on a copy holding old rows: zero matches afterwards."]),
)

BRIEFS["T1.7"] = dict(
    conf="Provisional",
    why="Retention periods are the bank's and the DPO's decision; the role that may drop partitions is undecided; erasure needs a "
        "customer reference that does not exist yet.",
    goal="Data is deleted when it should be: expired cache rows disappear, old audit partitions are dropped, and a customer's "
         "data can be erased on request.",
    notes=[
        "`api.query_embedding_cache.expires_at` exists (24 hours) but nothing deletes expired rows today.",
        "After T1.6 the audit log holds masked text and a `session_id`; nothing in it identifies a customer, so an erasure "
        "request has nothing to match. DECISION: add `customer_ref`, a keyed hash (HMAC) of the token subject from T1.3, so rows "
        "can be found and erased without storing the identity. The key lives in the secrets manager (T1.2).",
        "Dropping a partition is a DDL statement for the table owner. `mcp_assistant` must not own tables, so the job needs its "
        "own role or runs as the owner. DECISION for Security.",
        "Needs T1.11 (partitions) before partition dropping makes sense.",
    ],
    files=[
        F("db/migrations/<timestamp>_audit_customer_ref.sql (new)",
          "Add `customer_ref` to the audit log (nullable, indexed); a role or grants for the retention job.",
          "Create a dbmate migration adding a nullable, indexed customer_ref column to the audit log and the minimum grants the "
          "retention job needs. Follow the role decision in the brief."),
        F("workers/retention_job.py (new)",
          "Three actions: delete expired cache rows; drop audit partitions older than the retention setting; erase rows by `customer_ref`. Prints counts only.",
          "Create workers/retention_job.py with three commands: purge-cache, drop-old-partitions (retention in days from a "
          "setting, refusing to drop anything newer), and erase --customer-ref. Each prints counts only and records its own "
          "run in a small log table."),
        F("docker-compose.yml", "A one-shot service run on a schedule (a profile `ops`, started by cron or the platform scheduler).",
          "Add a retention-job service under a profile named ops, with the same secrets pattern as the worker."),
        F("tests/test_retention_job.py (new)", "Unit tests on a temporary database.",
          "Create tests/test_retention_job.py on a temporary database: only expired cache rows are deleted; a partition inside "
          "the retention window is never dropped; and erase by customer reference removes that customer's rows and no others, "
          "reporting the count."),
    ],
    unit=["Only expired cache rows are deleted.",
          "A partition inside the retention window is never dropped.",
          "Erase by `customer_ref` removes that customer's rows and no others; the count is reported."],
    integ=("yes", ["Insert expired and fresh cache rows and old and new audit partitions; run the job; check what is left.",
                   "Erasure drill: erase a test customer and verify nothing is found by `customer_ref`."]),
)

BRIEFS["T1.8"] = dict(
    conf="Provisional",
    why="Logging human reads of the audit log depends on a database choice (audit extension or a controlled access function) not yet made.",
    goal="We find out if personal data leaks into logs or caches, and we know who looked at the audit log.",
    notes=[
        "The scan reuses `pii.mask` counts (T1.5): any non-zero count in a stored text field is a finding.",
        "Logging every human read: PostgreSQL has no per-row read log. Options: the pgaudit extension (not in the pgvector "
        "image, so a custom image) or an access function `api.read_audit(...)` that humans must use and that writes "
        "`api.audit_access_log`. DECISION; the function is cheaper and needs no new image.",
        "Scan targets: `api.chat_audit_log`, `api.query_embedding_cache`, and container log files. The report prints counts and "
        "locations, never the matched text.",
    ],
    files=[
        F("workers/pii_scan.py (new)", "Weekly scan of the tables and log files; writes a report of counts per place.",
          "Create workers/pii_scan.py that reads stored text in batches, counts matches with pii.mask without keeping them, "
          "and writes a report with counts per table and per kind. Exit non-zero on any finding."),
        F("db/migrations/<timestamp>_audit_access_log.sql (new)",
          "`api.audit_access_log` table and `api.read_audit(...)` function; revoke direct SELECT for humans.",
          "Create a dbmate migration for an access log table and a read function that records who read what and when, and "
          "revoke direct SELECT on the audit log from human roles."),
        F("tests/test_pii_scan.py (new)", "Unit tests.",
          "Create tests/test_pii_scan.py: a planted card number in a test table gives one finding and prints no value; clean "
          "data gives zero findings and exit code 0; and a read through the access function writes exactly one access-log row."),
    ],
    unit=["Planted card number in a test table: scan reports one finding and prints no value.",
          "Clean data: zero findings, exit 0.", "Reading through `read_audit` writes one access row."],
    integ=("yes", ["On the migrated test database, plant a finding and confirm the weekly report lists it.",
                   "Read the audit log as a human role: direct SELECT fails, the function works and is logged."]),
)

BRIEFS["T1.9"] = dict(
    conf="Provisional",
    why="Depends on T1.6 being built and on what the DPO needs for the DPDP Act assessment.",
    goal="The privacy assessment has the facts it needs, and they cannot drift away from the real database.",
    notes=[
        "Four inputs: data-flow diagram (start from `docs/diagrams/11-security.mmd`), data inventory, retention table, masking "
        "evidence (the T1.5 results: recall 98.6%, names 89.7%, precision 100%).",
        "Make the inventory un-driftable: a tag file lists every column and its class (personal, masked, none); a test fails if "
        "any column in the migrated database is missing from the tag file.",
        "Written with the DPO; the agent drafts the inputs, the DPO owns the assessment.",
    ],
    files=[
        F("docs/dpia/data-flow.md (new)", "The data-flow description with the diagram source.",
          "Write docs/dpia/data-flow.md describing each place a customer's words travel, starting from the security diagram, "
          "and mark which steps hold masked and which hold raw data."),
        F("docs/dpia/column_tags.yaml (new)", "Every column of every table with its data class.",
          "Create docs/dpia/column_tags.yaml listing every column in the core and api schemas with its class."),
        F("scripts/data_inventory.py (new)", "Compares the database's columns with the tag file and prints the inventory table.",
          "Create scripts/data_inventory.py that reads information_schema from a migrated database, compares it with "
          "column_tags.yaml, prints the inventory as a table, and exits non-zero on any untagged column."),
        F("docs/dpia/retention.md and docs/dpia/masking-evidence.md (new)", "Retention table from T1.7 and the T1.5 figures.",
          "Write the two documents from the figures in the brief and the retention settings, with each number's source."),
    ],
    unit=["The tag file has no entry for a column that does not exist, and no column is missing.",
          "The inventory script exits non-zero when a new untagged column is added."],
    integ=("yes", ["Run `scripts/data_inventory.py` against the database built by `scripts/test_migrations.sh`: exit 0."]),
)

BRIEFS["T1.10"] = dict(
    conf="Firm",
    goal="Many simultaneous chats share a small, fixed number of database connections.",
    notes=[
        "`app.py` keeps its own pool (`DB_POOL_MAX`, default 10, lines 25 to 26). Several copies of the orchestrator multiply "
        "that against PostgreSQL's `max_connections`. PgBouncer in transaction mode sits in between.",
        "Chat path only: the orchestrator connects to PgBouncer. The embedding worker and later agent workers keep direct "
        "connections to `postgres-ai`, because `LISTEN rulebook_events` needs a long-lived session.",
        "Settings are role-level (`statement_timeout = 2s` in `sql/01_roles.sh`; `hnsw.iterative_scan` in migration 07) so they "
        "apply when a server connection opens. The code runs no session-level `SET` today. Check the PgBouncer version's "
        "notes on prepared statements; psycopg2 does not use server-side ones by default.",
        "Pool sizing: PgBouncer's server pool (for example 20) must be below PostgreSQL's limit with room for the worker, "
        "`migrate` and humans.",
        "T8.9 (embed before borrowing a connection) is what makes a small pool enough; do them close together.",
    ],
    files=[
        F("docker-compose.yml", "A `pgbouncer` service (pinned image, T0.5); the orchestrator's `DB_URI` points at it; the worker keeps `postgres-ai`.",
          "Add a pgbouncer service to docker-compose.yml with a pinned image and its config mounted, and change only the "
          "orchestrator's DB_URI host and port to the pooler. The embedding worker and migrate stay on postgres-ai."),
        F("deploy/pgbouncer/pgbouncer.ini (new)",
          "Transaction pool mode; client limit 200 or more; small server pool; scram authentication.",
          "Create deploy/pgbouncer/pgbouncer.ini with pool_mode transaction, a client connection limit of at least 200, a small "
          "default server pool, and scram-sha-256 authentication. Credentials come from the secrets mechanism, never the file."),
        F("orchestrator/app.py", "Comment only near `DB_POOL_MAX`: how it relates to the pooler.",
          "Add a comment next to DB_POOL_MAX explaining its relation to the PgBouncer server pool. No behaviour change."),
        F("tests/test_compose_network.py", "Static: orchestrator points at the pooler; the worker points at PostgreSQL.",
          "Extend the compose checks: the orchestrator's DB_URI host is pgbouncer and the embedding worker's is postgres-ai."),
    ],
    unit=["Orchestrator `DB_URI` host is `pgbouncer`.", "Embedding worker `DB_URI` host is `postgres-ai`."],
    integ=("yes", ["Run 200 concurrent chat clients (a small load script).",
                   "`pg_stat_activity` shows no more server connections than the pool setting.",
                   "Insert a rule row: the embedding worker still wakes on NOTIFY and embeds it.",
                   "The role's `statement_timeout` still applies: a deliberately slow query is cancelled at 2 s."]),
)

BRIEFS["T1.11"] = dict(
    conf="Firm",
    goal="The audit log can grow for years without slowing queries, and old months can be dropped cheaply.",
    notes=[
        "`api.chat_audit_log` is one ordinary table with `log_id BIGSERIAL PRIMARY KEY` (migration 03), widened by migration 08. "
        "`api.kpi_daily` is a view over it.",
        "A table cannot be converted in place. One migration, in one transaction (dbmate runs each in one): rename the old "
        "table, create the partitioned table with the same columns (read the real column list after migration 08), create "
        "monthly partitions covering existing data plus 12 months ahead plus a DEFAULT partition, copy the rows, recreate "
        "`api.kpi_daily`, restore the grants, and drop the old table only after the row counts match.",
        "A partitioned table's primary key must include the partition column: `(log_id, created_at)`. Keep the sequence.",
        "Grants to restore: `INSERT` and `SELECT` for `mcp_assistant`, `USAGE` on the sequence.",
        "Automatic creation: a SQL function `api.ensure_audit_partitions(months_ahead)`; T1.7's job calls it. The DEFAULT "
        "partition means an insert never fails if the job is late.",
        "The copy locks the table. Fine at pilot volume; plan a quiet window for larger data.",
    ],
    files=[
        F("db/migrations/<timestamp>_partition_audit_log.sql (new, via dbmate new)",
          "The conversion described in the notes, plus `api.ensure_audit_partitions`.",
          "Create a dbmate migration that converts api.chat_audit_log into a table partitioned by month on created_at, as the brief "
          "describes. Read the actual column list from the migrated schema rather than assuming it. Keep the primary key "
          "(log_id, created_at), the sequence, the grants and api.kpi_daily. Add api.ensure_audit_partitions(months_ahead). Do "
          "not edit any earlier migration."),
        F("scripts/test_migrations.sh", "Add a scenario: partition migration on a database holding seeded audit rows.",
          "Add a scenario to scripts/test_migrations.sh: seed audit rows across several months, run the migration, and check "
          "the row count, kpi_daily results and grants are unchanged."),
        F("tests/test_migration_files.py", "No change expected; the new file must pass the existing static checks.",
          "Run tests/test_migration_files.py against the new migration without editing the test file. If a check fails, fix the "
          "migration, not the test, and show me the passing output."),
    ],
    unit=["The new migration has both markers and none of the forbidden statements (the existing static tests)."],
    integ=("yes", ["Seed audit rows over several months; migrate.",
                   "Row count and `api.kpi_daily` results are identical before and after.",
                   "`EXPLAIN` on a one-month query touches only that month's partition.",
                   "An insert dated outside any monthly partition lands in the DEFAULT partition and does not fail.",
                   "`mcp_assistant` can still insert and select."]),
)

BRIEFS["T1.12"] = dict(
    conf="Provisional",
    why="Depends on the bank's backup storage and on the environments decided in T0.7.",
    goal="We can restore the database to a chosen moment, and we know how long that takes.",
    notes=[
        "The `pgvector/pgvector:pg18` image has no backup tool. Options: pgBackRest or WAL-G in a sidecar or a custom image. "
        "DECISION. Either way: a base backup plus WAL archiving to the bank's storage.",
        "A backup that was never restored is not a backup: the task is done only by a rehearsal in a scratch environment, with "
        "recovery point and recovery time written down.",
        "WAL archiving needs `archive_mode` and an archive command in PostgreSQL's start-up settings (compose `command`).",
    ],
    files=[
        F("docker-compose.yml and deploy/backup/ (new)", "Archiving settings; the backup tool; its configuration and schedule.",
          "Add WAL archiving and the chosen backup tool to the compose setup under deploy/backup, with its configuration taken "
          "from secrets. Back up to the storage named in the T0.7 decisions."),
        F("scripts/restore_drill.sh (new)", "Restores the latest backup into a scratch database, replays WAL to a target time, runs checks, prints the timings.",
          "Create scripts/restore_drill.sh that restores into a throwaway container, recovers to a stated time, compares row counts "
          "of key tables with the source, and prints how long each step took."),
        F("docs/runbook-restore.md (new)", "Plain restore steps and the measured recovery point and time.",
          "Write the restore runbook from the drill: the steps, the measured recovery point and time, and who to call."),
    ],
    unit=["No unit tests: infrastructure scripts. The script's argument handling is checked with a dry-run mode."],
    integ=("yes", ["Seed data; take a base backup; add more rows; note the time; add a bad change.",
                   "Run the drill to the noted time: the later rows are present and the bad change is not.",
                   "Record recovery point and recovery time."]),
)

BRIEFS["T1.13"] = dict(
    conf="Provisional",
    why="Depends on the GPU hosts being provided and chosen (decision in T0.7).",
    goal="A Linux GPU host serves the current 3B model to the orchestrator on the private network.",
    notes=[
        "vLLM speaks an OpenAI-style API, not Ollama's. `app.py` uses the Ollama client (`client.embeddings` and the chat call), "
        "so this task only stands vLLM up and proves it answers. Switching the orchestrator over is T8.1.",
        "Host needs the NVIDIA driver and container toolkit. The model files come from the registry (T0.3).",
        "No published port (T1.1): the orchestrator reaches it by name on the internal network.",
    ],
    files=[
        F("docker-compose.gpu.yml (new)", "A vLLM service with the GPU reserved, the model mounted, internal network only.",
          "Create docker-compose.gpu.yml with a pinned vLLM image, GPU access, the model restored from the registry mounted "
          "read-only, and no published port."),
        F("scripts/smoke_vllm.sh (new)", "Sends one test request from a container on the internal network and prints the answer and timing.",
          "Create scripts/smoke_vllm.sh that sends one short request to the vLLM service from the orchestrator's network and prints "
          "the reply and the time to first token."),
        F("docs/runbook-gpu-host.md (new)", "Host set-up steps.", "Write the GPU host set-up runbook from what the smoke test needed."),
    ],
    unit=["No unit tests: infrastructure. The smoke script checks its own arguments."],
    integ=("yes", ["From the orchestrator's container, call vLLM by service name: a valid reply.",
                   "From outside the network: refused."]),
)

BRIEFS["T1.14"] = dict(
    conf="Firm",
    goal="We know where hidden instructions in untrusted text could enter and what stops them.",
    notes=[
        "Two entry points: bank contract data and document text going into extraction, and customer questions going into the "
        "answer path. For each model, list what it can reach: tools, the candidate store, the network.",
        "Controls the task names: untrusted text marked and kept apart from instructions; schema-only extraction output; no "
        "outbound network for agent runtimes; typed read-only tools only; human approval before content goes live.",
        "The controls become tests in T5.12 and T7.6. The threat model is done only when every control maps to a task or a test.",
    ],
    files=[
        F("docs/threat-model.md (new)",
          "Entry points, what each model can reach, one row per control with the task or test that proves it, residual risks, a sign-off table for Security.",
          "Draft docs/threat-model.md with: a table of entry points; for each model what it can reach; one row per control naming "
          "the task or test that proves it; residual risks; and a sign-off table. Mark unproven controls as GAP."),
        F("tests/test_threat_model.py (new)", "Checks every control row names a task ID that exists.",
          "Create tests/test_threat_model.py: every control row references at least one task ID that exists in "
          "docs/tools/eng_tasks.py, and no row is marked GAP at sign-off."),
    ],
    unit=["Every control maps to an existing task or test.", "No GAP rows remain at sign-off."],
    integ=("no", "A document. The controls are proven by tests in T5.12 and T7.6."),
)

BRIEFS["T1.15"] = dict(
    conf="Provisional",
    why="No console exists yet; the framework and the bank's identity provider are undecided.",
    goal="Only signed-in staff with the right role can use any console, and every restricted action is logged.",
    notes=[
        "`console/` does not exist today: new code. Use OIDC (the bank's provider; SAML only if the bank insists). No local accounts.",
        "Roles: approver, contact-centre staff, compliance, operator, mapped from the provider's groups by a configuration "
        "file, so a bank can change the mapping without code.",
        "Test with a throwaway identity provider (for example Keycloak in a container): users in each group and one in none.",
        "The bank's multi-factor rules are enforced by the provider; the console only checks the authentication strength claim it receives.",
    ],
    files=[
        F("console/auth/oidc.py (new)", "Sign-in, session and sign-out against the provider.",
          "Create console/auth/oidc.py implementing OIDC login with the configured provider, secure session cookies, and sign-out."),
        F("console/auth/roles.py and console/auth/roles.yaml (new)", "Group-to-role mapping and a decorator that requires a role.",
          "Create console/auth/roles.py with a role decorator and load the group-to-role mapping from console/auth/roles.yaml. A "
          "user with no mapped role sees nothing."),
        F("console/auth/audit.py (new)", "Logs every role-restricted action: who, role, action, time, result.",
          "Create console/auth/audit.py that records every role-restricted action with the user, role, action and result."),
        F("tests/test_role_matrix.py (new)", "Role matrix tests against the test provider.",
          "Create tests/test_role_matrix.py that, for each role, checks which actions are allowed and which are refused."),
    ],
    unit=["Role matrix: each role can do only its actions.", "A user with no role gets 403 on every route.", "Every restricted action writes one log row."],
    integ=("yes", ["Start a Keycloak test container with users in each group.", "Sign in as each; run the matrix over HTTP.", "A user in no group sees nothing."]),
)

BRIEFS["T1.16"] = dict(
    conf="Provisional",
    why="Needs the console (T1.15) and the card product catalogue (WP4), which does not exist yet; product names are hard-coded in the code today (T4.5).",
    goal="For the staff-assist pilot, a signed-in staff member picks the card product and every answer records who asked and for which product.",
    notes=[
        "This deliberately brings back a caller-chosen product, but only from a signed-in staff session, from a list the catalogue "
        "supplies, and always logged. It is replaced by the identity-based lookup (T1.4) before any customer use.",
        "Needs two audit columns (`asked_by`, `product_id`) in a migration; the table is partitioned by T1.11 by then, so use the migration pattern from that task.",
        "Reject any product that is not in the catalogue. The endpoint must not be callable without a staff session.",
    ],
    files=[
        F("orchestrator/app.py", "Staff-mode route: takes a catalogue product ID, binds it to the staff session, passes the Scope to the answer path.",
          "Add a staff-only chat route that accepts a product identifier, checks it against the catalogue list, builds the Scope "
          "from it, and records the staff user and product in the audit insert. Reuse the same answer path as the customer route."),
        F("db/migrations/<timestamp>_audit_asked_by.sql (new)", "`asked_by` and `product_id` on the audit log.",
          "Create a dbmate migration adding asked_by and product_id to the audit log, following the T1.11 partition pattern."),
        F("console/ (product picker)", "A product drop-down fed from the catalogue; the choice is held in the session.",
          "Add a product picker to the staff console that lists the catalogue products and stores the choice in the session."),
        F("tests/test_staff_scope.py (new)", "Unit tests.",
          "Create tests/test_staff_scope.py: the staff route without a staff session returns 401; a product that is not in the "
          "catalogue returns 422; and every answer's audit insert carries the staff user and the product identifier."),
    ],
    unit=["Without a staff session: 401.", "A product not in the catalogue: 422.", "Every answer's audit row has `asked_by` and `product_id`."],
    integ=("yes", ["Sign in as staff, pick a product, ask a question: the audit row records who and which product.", "The same call without a staff session is refused."]),
)

# ------------------------------------------------------------------------------------------------------ checkpoints
# One integration checkpoint per work package, run once when the package's tasks are merged. The per-task steps above feed it.
CHECKPOINTS = {
    0: dict(
        script="scripts/it_wp0.sh",
        when="Once, when T0.1 to T0.8 are merged.",
        steps=["Fresh clone into a temporary folder: `git status` is clean and `.gitignore` is under 40 lines (T0.1).",
               "Build the virtual environment from the lock files and run the unit tests (T0.5).",
               "Build both images from scratch twice; compare base image digests and package lists (T0.5).",
               "`scripts/test_migrations.sh`: six scenarios pass (T0.6).",
               "Regenerate the training report with `--check`: no number changes (T0.2).",
               "Restore `rulebook-clerk-v3` from the registry into an empty folder and verify its hashes (T0.3).",
               "Documents: the harness policy, decision log and governance files pass their structure tests (T0.4, T0.7, T0.8)."],
    ),
    1: dict(
        script="scripts/it_wp1.sh",
        when="Once, when T1.1 to T1.16 are merged (or at the end of each wave that finishes a group, running only that group's steps).",
        steps=["Start the base stack. From another network, ports 5432 and 11434 refuse connections (T1.1).",
               "TLS: a `verify-full` connection works and a plain one is refused (T1.2). Rotation drill passes (T1.2).",
               "Chat API: no token, expired and wrong-audience tokens get 401; a good token gets an answer (T1.3).",
               "Two banks loaded: each token reads only its own bank's rules, even when the question names the other bank (T1.4).",
               "Ask a question holding a card number, a phone and an e-mail: both tables hold none of them (T1.6).",
               "200 concurrent clients over a small fixed pool; the embedding worker still wakes on NOTIFY (T1.10).",
               "Audit log partitions: pruning in `EXPLAIN`; `kpi_daily` unchanged (T1.11).",
               "Retention and erasure drill; weekly PII scan reports zero findings; a human read is logged (T1.7, T1.8).",
               "Restore rehearsal with timings (T1.12). vLLM answers from the internal network (T1.13).",
               "Staff sign-in role matrix against the test provider; staff pilot audit rows hold who and which product (T1.15, T1.16)."],
    ),
}
