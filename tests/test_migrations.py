"""db/migrations: the migration files stay verbatim copies of sql/02 to sql/09 and keep dbmate's format.

No database is needed. The behaviour against PostgreSQL (empty database, baselined copy, re-run) is described in
db/README.md and was checked with throwaway containers.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "sql"
MIGRATIONS = ROOT / "db" / "migrations"
UP, DOWN = "-- migrate:up\n", "\n-- migrate:down\n"


def _migrations():
    return sorted(MIGRATIONS.glob("*.sql"))


def _up_body(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith(UP), f"{path.name} must start with '-- migrate:up'"
    assert text.count(DOWN) == 1, f"{path.name} must have exactly one '-- migrate:down'"
    return text[len(UP):text.index(DOWN)]


def test_every_sql_file_has_a_migration_with_the_same_statements():
    originals = sorted(SQL.glob("[0-9][0-9]_*.sql"))
    assert originals, "no sql/NN_*.sql files found"
    assert [p.name for p in _migrations()] == [p.name for p in originals]
    for original in originals:
        body = original.read_text(encoding="utf-8")
        assert _up_body(MIGRATIONS / original.name) == (body if body.endswith("\n") else body + "\n"), original.name


def test_the_role_bootstrap_is_not_a_migration():
    # sql/01_roles.sh needs passwords from the environment and runs once on an empty database
    assert not list(MIGRATIONS.glob("01_*"))
    assert (SQL / "01_roles.sh").exists()


def test_versions_are_unique_and_sorted():
    versions = [p.name.split("_", 1)[0] for p in _migrations()]
    assert all(re.fullmatch(r"\d+", v) for v in versions)
    assert versions == sorted(versions) and len(set(versions)) == len(versions)


def test_migrations_contain_no_psql_meta_commands():
    # dbmate sends the file to the server as is; a backslash command would be a syntax error
    for path in _migrations():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not line.lstrip().startswith("\\"), f"{path.name}:{number}"
