"""The migration command, on throw-away databases named dcms_test_*."""

import hashlib
import shutil
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from app import migrate as command
from app.db.engine import LOCK_WAIT_SECONDS, build_engine
from app.db.migrations import MigrationError, load_migrations, migrate
from app.db.schema_version import EXPECTED_SCHEMA_VERSION
from app.db.uow import Database
from app.services.system import SystemService
from support import mysql

SHIPPED = Path(__file__).resolve().parents[3] / "db" / "migrations"
NEXT = EXPECTED_SCHEMA_VERSION + 1  # of a migration that this release does not ship
BUSINESS_TABLES = {
    "countries", "car_brands", "model_manufacturers", "tags", "diecast_models", "collections", "diecast_model_tags",
    "model_covers",
}  # fmt: skip


@pytest.fixture
def sandbox(migrator, tmp_path, request):
    """An empty database, a private copy of the migration files, and helpers for both."""

    class Sandbox:
        name = "dcms_test_" + hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:12]
        settings = replace(mysql.migrator_settings(), name=name)
        files = tmp_path / "migrations"
        user = mysql.app_settings().user

        def run(self) -> int:
            engine = build_engine(self.settings)
            try:
                return migrate(engine, self.files, self.user)
            finally:
                engine.dispose()

        def sql(self, statement, *args):
            with mysql.raw_connect(self.settings) as connection:
                return mysql.query(connection, statement, *args)

        def ready(self, expected=EXPECTED_SCHEMA_VERSION):
            engine = build_engine(replace(mysql.app_settings(), name=self.name))
            try:
                state = SystemService(Database(engine), expected).readiness()
                return state.database, state.schema
            finally:
                engine.dispose()

        def registry(self):
            return self.sql("SELECT version, description, checksum, applied_at FROM schema_migrations ORDER BY version")

    shutil.copytree(SHIPPED, Sandbox.files)
    mysql.query(migrator, f"DROP DATABASE IF EXISTS {Sandbox.name}")
    mysql.query(migrator, f"CREATE DATABASE {Sandbox.name} CHARACTER SET utf8mb4")
    yield Sandbox()
    mysql.query(migrator, f"DROP DATABASE {Sandbox.name}")


@pytest.mark.tc("TC-DB-001", "TC-DB-002", "TC-DB-003", "TC-CAT-001", "TC-CAT-012", "TC-ARC-014")
def test_fresh_installation_and_repeated_run(sandbox):
    assert sandbox.ready() == ("up", "mismatch")
    assert sandbox.run() == EXPECTED_SCHEMA_VERSION == len(load_migrations(SHIPPED))
    assert sandbox.ready() == ("up", "ok")
    assert {row[0] for row in sandbox.sql("SHOW TABLES")} == BUSINESS_TABLES | {"schema_migrations"}
    counts = {table: sandbox.sql(f"SELECT COUNT(*) FROM {table}")[0][0] for table in BUSINESS_TABLES}
    assert counts == {**dict.fromkeys(BUSINESS_TABLES, 0), "countries": 249}
    assert sandbox.sql("SELECT COUNT(DISTINCT code) FROM countries") == ((249,),)
    assert sandbox.sql("SELECT name FROM countries WHERE code IN ('CI', 'JP') ORDER BY code") == (
        ("Côte d’Ivoire",),
        ("Japan",),
    )
    before = sandbox.registry()
    for (version, _, checksum, applied_at), path in zip(before, sorted(SHIPPED.iterdir()), strict=True):
        assert path.name.startswith(f"{version:03}_") and applied_at is not None
        assert checksum == hashlib.sha256(path.read_bytes()).digest()
    assert sandbox.run() == 0
    assert sandbox.registry() == before
    assert sandbox.sql("SELECT COUNT(*) FROM countries") == ((249,),)


@pytest.mark.tc("TC-DB-008")
def test_upgrade_keeps_existing_data(sandbox):
    third = sandbox.files / f"{NEXT:03}_synthetic.sql"
    sandbox.run()
    sandbox.sql("INSERT INTO car_brands (name, normalized_name) VALUES ('Synthetic', 'synthetic')")
    third.write_text("ALTER TABLE car_brands ADD COLUMN zz_note VARCHAR(10) NOT NULL DEFAULT 'new';\n", newline="\n")
    assert sandbox.run() == 1
    assert sandbox.sql("SELECT name, zz_note FROM car_brands") == (("Synthetic", "new"),)
    # This release does not know the new version, so it must not serve the newer schema.
    assert sandbox.ready() == ("up", "mismatch")
    assert sandbox.ready(NEXT) == ("up", "ok")
    third.unlink()
    with pytest.raises(MigrationError, match=f"version {NEXT}, which this release does not know"):
        sandbox.run()


def without_vehicle_year_end(sandbox):
    """An applied database, taken back to before version 4."""
    sandbox.sql(
        "ALTER TABLE diecast_models DROP CONSTRAINT ck_diecast_models_vehicle_year_end, DROP COLUMN vehicle_year_end"
    )
    sandbox.sql("DELETE FROM schema_migrations WHERE version = 4")


def item_of_an_older_schema(sandbox):
    sandbox.sql("INSERT INTO car_brands (name, normalized_name) VALUES ('Old', 'old')")
    sandbox.sql("INSERT INTO model_manufacturers (name, normalized_name) VALUES ('Old', 'old')")
    sandbox.sql(
        "INSERT INTO diecast_models "
        "(car_brand_id, model_manufacturer_id, model_name, vehicle_year, identity_key, revision) "
        "VALUES (1, 1, 'kept', 1984, REPEAT('k', 32), 7)"
    )


@pytest.mark.tc("TC-DB-008")
def test_schema_3_with_items_becomes_schema_4_and_keeps_them(sandbox):
    content = (sandbox.files / "004_vehicle_year_end.sql").read_bytes()
    sandbox.run()
    without_vehicle_year_end(sandbox)
    item_of_an_older_schema(sandbox)
    before = sandbox.sql("SELECT * FROM diecast_models"), sandbox.registry()
    assert sandbox.ready() == ("up", "mismatch")
    assert sandbox.run() == 1 and sandbox.ready() == ("up", "ok")
    assert sandbox.sql("SELECT * FROM diecast_models") == tuple((*row, None) for row in before[0])
    assert sandbox.registry()[:3] == before[1]
    assert sandbox.registry()[3][2] == hashlib.sha256(content).digest() and sandbox.run() == 0
    for end in (1983, 1984, 10000):
        with pytest.raises(Exception, match="ck_diecast_models_vehicle_year_end"):
            sandbox.sql("UPDATE diecast_models SET vehicle_year_end = %s", end)
    for end in (0, 1989, None):
        sandbox.sql("UPDATE diecast_models SET vehicle_year_end = %s", end)


@pytest.mark.tc("TC-DB-008", "AC-01-13")
def test_schema_2_with_items_is_upgraded_without_covers(sandbox):
    """The steps every installation from before the cover images takes."""
    covers = sandbox.files / "003_model_covers.sql"
    content = covers.read_bytes()
    sandbox.run()  # grants need every table
    without_vehicle_year_end(sandbox)
    sandbox.sql("DROP TABLE model_covers")
    sandbox.sql("DELETE FROM schema_migrations WHERE version = 3")
    item_of_an_older_schema(sandbox)
    before = sandbox.sql("SELECT * FROM diecast_models"), sandbox.registry()
    assert sandbox.ready() == ("up", "mismatch")
    assert sandbox.run() == 2 and sandbox.ready() == ("up", "ok")
    kept = tuple((*row, None) for row in before[0])
    assert (sandbox.sql("SELECT * FROM diecast_models"), sandbox.registry()[:2]) == (kept, before[1])
    assert sandbox.sql("SELECT COUNT(*) FROM model_covers") == ((0,),)
    assert sandbox.registry()[2][2] == hashlib.sha256(content).digest() and sandbox.run() == 0


@pytest.mark.tc("TC-DB-004")
def test_interrupted_migration_stops_everything(sandbox):
    # A complete installation first: the application account then has its rights, so
    # only the unfinished registry row can make the newer build refuse to serve.
    sandbox.run()
    assert sandbox.ready() == ("up", "ok")
    third = sandbox.files / f"{NEXT:03}_broken.sql"
    third.write_text("CREATE TABLE zz_half (id INT);\nCREATE TABLE zz_bad (id NONSENSE);\n", newline="\n")
    with pytest.raises(MigrationError, match=f"version {NEXT} failed at statement 2 of 2"):
        sandbox.run()
    assert sandbox.registry()[NEXT - 1][3] is None
    # Honest about MySQL: the first statement is still there.
    assert ("zz_half",) in sandbox.sql("SHOW TABLES")
    assert sandbox.ready(NEXT) == ("up", "mismatch")
    third.write_text("CREATE TABLE zz_fine (id INT);\n", newline="\n")
    with pytest.raises(MigrationError, match="interrupted and may be partly applied"):
        sandbox.run()
    assert ("zz_fine",) not in sandbox.sql("SHOW TABLES")


@pytest.mark.tc("TC-DB-005", "TC-DB-006")
@pytest.mark.parametrize(
    ("damage", "message"),
    [
        ("UPDATE schema_migrations SET checksum = REPEAT('x', 32) WHERE version = 1", "version 1 was changed"),
        ("UPDATE schema_migrations SET version = 9 WHERE version = 4", "version 9, which this release"),
        ("DELETE FROM schema_migrations WHERE version = 1", "version 1 was never applied"),
    ],
)
def test_unexpected_registry_is_refused(sandbox, damage, message):
    sandbox.run()
    sandbox.sql(damage)
    before = sandbox.registry()
    (sandbox.files / f"{NEXT:03}_more.sql").write_text("CREATE TABLE zz_more (id INT);\n", newline="\n")
    with pytest.raises(MigrationError, match=message):
        sandbox.run()
    assert sandbox.registry() == before
    assert ("zz_more",) not in sandbox.sql("SHOW TABLES")


@pytest.mark.tc("TC-DB-005")
def test_foreign_database_is_left_alone(sandbox):
    sandbox.sql("CREATE TABLE products (id INT)")
    with pytest.raises(MigrationError, match="not created by DCMS"):
        sandbox.run()
    assert sandbox.sql("SHOW TABLES") == (("products",),)


@pytest.mark.tc("TC-DB-007")
def test_simultaneous_runs_are_serialized(sandbox):
    results = []
    threads = [threading.Thread(target=lambda: results.append(sandbox.run())) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert sorted(results) == [0, EXPECTED_SCHEMA_VERSION]


@pytest.mark.tc("TC-DB-007")
def test_busy_lock_changes_nothing(sandbox, monkeypatch):
    monkeypatch.setattr("app.db.migrations.LOCK_WAIT_SECONDS", 1)
    with mysql.raw_connect(sandbox.settings) as other:
        mysql.query(other, "SELECT GET_LOCK(%s, 0)", f"dcms:{sandbox.name}:migrate")
        with pytest.raises(MigrationError, match="another migration is running"):
            sandbox.run()
    assert sandbox.sql("SHOW TABLES") == ()


@pytest.mark.tc("TC-SUP-M202-002")
@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"001_a.sql": "SELECT 1;\n", "003_c.sql": "SELECT 1;\n"}, "migration 002 is missing"),
        ({"001_a.sql": "SELECT 1;\n", "notes.txt": ""}, "not a valid migration file name"),
        ({"001_a.sql": "SELECT 1;\r\n"}, "LF line endings"),
        ({"001_a.sql": "SELECT 1"}, "must end with a semicolon"),
        ({}, "no migration files"),
    ],
)
def test_invalid_files(tmp_path, files, message):
    for name, content in files.items():
        (tmp_path / name).write_bytes(content.encode())
    with pytest.raises(MigrationError, match=message):
        load_migrations(tmp_path)


@pytest.mark.tc("TC-DB-004")
def test_command_exit_codes(sandbox, monkeypatch, logs):
    monkeypatch.setattr(command, "configure_logging", lambda level: None)
    monkeypatch.setenv("DCMS_DB_NAME", sandbox.name)
    assert command.main(sandbox.files) == 0
    sandbox.sql("UPDATE schema_migrations SET applied_at = NULL WHERE version = 2")
    assert command.main(sandbox.files) == 1
    assert "interrupted" in logs[-1]
    monkeypatch.setenv("DCMS_DB_PORT", "1")
    assert command.main(sandbox.files) == 1
    monkeypatch.setenv("DCMS_DB_MIGRATOR_PASSWORD", "CHANGE_ME")
    assert command.main(sandbox.files) == 78
    assert "CHANGE_ME" not in "".join(logs)


def add_version(sandbox, statement):
    """One more migration on top of an applied database."""
    (sandbox.files / f"{NEXT:03}_probe.sql").write_bytes(f"{statement};\n".encode())
    return NEXT


@pytest.mark.tc("TC-DB-008", "TC-SUP-M207-002")
def test_an_upgrade_waits_longer_for_a_table_than_a_request_would(sandbox):
    """F-3: a transaction of the running application holds the table for more than the request limit."""
    sandbox.run()
    version = add_version(sandbox, "ALTER TABLE tags ADD COLUMN probe INT NULL")
    with mysql.raw_connect(sandbox.settings, autocommit=False) as holder:
        mysql.query(holder, "SELECT COUNT(*) FROM tags")  # holds a metadata lock until the end of the transaction
        release = threading.Timer(LOCK_WAIT_SECONDS + 2, holder.rollback)
        release.start()
        try:
            assert sandbox.run() == 1
        finally:
            release.join()
    assert sandbox.registry()[-1][0] == version and sandbox.registry()[-1][3] is not None


@pytest.mark.tc("TC-DB-004", "TC-SUP-M207-003")
def test_a_connection_lost_during_a_version_leaves_it_marked_as_started(sandbox, migrator):
    sandbox.run()
    add_version(sandbox, "SELECT SLEEP(30)")
    failures = []

    def run():
        try:
            sandbox.run()
        except MigrationError as error:
            failures.append(str(error))

    thread = threading.Thread(target=run)
    thread.start()
    find = "SELECT id FROM information_schema.processlist WHERE db = %s AND info LIKE 'SELECT SLEEP%%'"
    deadline, sessions = time.monotonic() + 10, ()
    while not sessions and time.monotonic() < deadline:
        sessions = mysql.query(migrator, find, sandbox.name)
        time.sleep(0.05)
    mysql.query(migrator, "KILL %s", sessions[0][0])
    thread.join(30)
    assert failures and "failed at statement 1" in failures[0]
    assert sandbox.registry()[-1][3] is None
    with pytest.raises(MigrationError, match="was interrupted"):
        sandbox.run()
