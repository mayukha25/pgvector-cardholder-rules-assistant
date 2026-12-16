"""Checks on db/migrations, docker-compose.yml and sql/. Plain file checks: no database, no Docker, no YAML library."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS = sorted((ROOT / "db" / "migrations").glob("*.sql"))
COMPOSE = (ROOT / "docker-compose.yml").read_text(encoding="utf-8").splitlines()


# ---------------------------------------------------------------- db/migrations
def test_every_migration_has_both_markers_and_up_comes_first():
    assert MIGRATIONS, "no migration files found"
    for path in MIGRATIONS:
        lines = path.read_text(encoding="utf-8").splitlines()
        up = [i for i, line in enumerate(lines) if re.match(r"-- migrate:up\b", line)]
        down = [i for i, line in enumerate(lines) if re.match(r"-- migrate:down\b", line)]
        assert up and down, f"{path.name}: needs both '-- migrate:up' and '-- migrate:down'"
        assert up[0] < down[0], f"{path.name}: the up marker must come before the down marker"


def test_version_prefixes_are_unique_and_sorted_and_there_are_eight_files():
    assert len(MIGRATIONS) == 8, [p.name for p in MIGRATIONS]
    versions = []
    for path in MIGRATIONS:
        match = re.match(r"(\d+)_", path.name)
        assert match, f"{path.name}: the name must start with digits and an underscore"
        versions.append(match.group(1))
    assert len(set(versions)) == len(versions), f"duplicate version prefixes: {versions}"
    assert versions == sorted(versions, key=int), f"not in version order: {versions}"


def test_no_statement_that_cannot_run_in_a_migration():
    forbidden = re.compile(r"CONCURRENTLY|VACUUM|ALTER\s+SYSTEM|CREATE\s+DATABASE", re.IGNORECASE)
    for path in MIGRATIONS:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not forbidden.search(line), f"{path.name}:{number}: {line.strip()}"
            assert not line.startswith("\\"), f"{path.name}:{number}: psql command"


# ---------------------------------------------------------------- docker-compose.yml
def _services():
    """service name -> its lines, read from the two-space-indented keys under 'services:'."""
    services, current, inside = {}, None, False
    for line in COMPOSE:
        if re.match(r"services:\s*$", line):
            inside = True
        elif inside and re.match(r"\S", line):
            inside = False
        elif inside:
            match = re.match(r"  ([\w-]+):\s*$", line)
            if match:
                current = services.setdefault(match.group(1), [])
            elif current is not None:
                current.append(line)
    return services


def _section(lines, key):
    """The lines nested under a four-space-indented key of a service."""
    out, inside = [], False
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if inside and indent <= 4:
            break
        if re.match(rf"    {re.escape(key)}:", line):
            inside = True
        elif inside:
            out.append(line)
    return out


def test_postgres_mounts_only_the_roles_script_into_initdb():
    mounts = [line.strip()[2:].strip().strip('"') for line in _section(_services()["postgres-ai"], "volumes")
              if line.strip().startswith("- ")]
    initdb = [m for m in mounts if "/docker-entrypoint-initdb.d" in m]
    assert len(initdb) == 1, f"expected exactly one mount into initdb.d, found {initdb}"
    source, target = initdb[0].split(":")[:2]
    assert target == "/docker-entrypoint-initdb.d/01_roles.sh", f"a folder or another file is mounted: {initdb[0]}"
    assert Path(source).name == "01_roles.sh"


def test_migrate_service_exists_and_its_image_is_not_latest():
    services = _services()
    assert "migrate" in services, "no migrate service"
    images = [line.split("image:", 1)[1].strip().strip('"') for line in services["migrate"] if "image:" in line]
    assert len(images) == 1, "the migrate service needs an image"
    name = images[0].rsplit("/", 1)[-1]
    assert "@sha256:" in name or ":" in name, f"{images[0]} has no tag, which means latest"
    assert name.rsplit(":", 1)[-1] != "latest", f"{images[0]} uses the latest tag"


def test_orchestrator_waits_for_migrate_to_finish():
    depends = _section(_services()["orchestrator"], "depends_on")
    assert any(re.match(r"      migrate:\s*$", line) for line in depends), "orchestrator does not depend on migrate"
    start = next(i for i, line in enumerate(depends) if re.match(r"      migrate:\s*$", line))
    condition = next((line for line in depends[start + 1:] if re.match(r"        condition:", line)), "")
    assert "service_completed_successfully" in condition, "orchestrator must wait for migrate to complete successfully"


# ---------------------------------------------------------------- sql/
def test_sql_folder_holds_only_the_roles_script_and_the_client_test_folder():
    # .DS_Store is the macOS Finder's own file, not part of the repository
    present = {p.name for p in (ROOT / "sql").iterdir() if p.name != ".DS_Store"}
    assert present <= {"01_roles.sh", "Test_client_api"}, sorted(present - {"01_roles.sh", "Test_client_api"})
