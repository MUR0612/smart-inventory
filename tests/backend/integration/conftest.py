"""These tests need the stack started by scripts/run_tests.py and never skip."""

import os

import pytest

from app.core.config import load_settings
from app.db.engine import build_engine
from app.db.uow import Database
from app.main import create_api, wrap
from support import asgi, mysql
from support.client import Client


@pytest.fixture(scope="session", autouse=True)
def _disposable_stack_only():
    if os.environ.get("DCMS_ENV") != "test" or not os.environ.get("DCMS_TEST_RUN_ID"):
        pytest.exit("integration tests run only in a disposable stack: python scripts/run_tests.py", returncode=3)


@pytest.fixture(scope="session")
def migrator():
    with mysql.raw_connect(mysql.migrator_settings()) as connection:
        yield connection


@pytest.fixture
def probe(migrator):
    """An empty two-row table that only exists for the current test."""
    mysql.query(migrator, "DROP TABLE IF EXISTS zz_probe")
    mysql.query(migrator, "CREATE TABLE zz_probe (id INT PRIMARY KEY, n INT NOT NULL) ENGINE=InnoDB")
    mysql.query(migrator, "INSERT INTO zz_probe VALUES (1, 0), (2, 0)")
    user = mysql.app_settings().user
    mysql.query(migrator, f"GRANT SELECT, INSERT, UPDATE, DELETE ON zz_probe TO `{user}`@`%`")

    def rows():
        # A new connection each time: see the note on pool_pre_ping in app/db/engine.py.
        with mysql.raw_connect(mysql.app_settings()) as connection:
            return dict(mysql.query(connection, "SELECT id, n FROM zz_probe ORDER BY id"))

    yield rows
    mysql.query(
        migrator, f"REVOKE SELECT, INSERT, UPDATE, DELETE ON zz_probe FROM `{user}`@`%`"
    )  # rights outlive their table
    mysql.query(migrator, "DROP TABLE zz_probe")


@pytest.fixture
def engine():
    engine = build_engine(mysql.app_settings())
    yield engine
    assert engine.pool.checkedout() == 0, "a connection was not returned to the pool"
    engine.dispose()


@pytest.fixture
def database(engine):
    return Database(engine)


@pytest.fixture(scope="session")
def _real_app():
    settings = load_settings({**os.environ, "DCMS_PUBLIC_PORT": asgi.HOST.rpartition(":")[2]})
    api = create_api(settings)
    return api, wrap(api, settings)


@pytest.fixture
def state(_real_app):
    """The services of the application behind ``client``."""
    state = _real_app[0].state
    yield state
    # The account allows fewer connections than several full pools would hold.
    state.database.dispose()


@pytest.fixture
def client(_real_app, state):
    """The complete application in this process, on empty tables. Only the country seed is kept."""
    with mysql.raw_connect(mysql.app_settings()) as connection:
        for table in ("diecast_models", "car_brands", "model_manufacturers", "tags"):
            mysql.query(connection, f"DELETE FROM {table}")
    return Client(_real_app[1])


@pytest.fixture
def sql():
    """Run one statement on its own connection, as the application account."""

    def run(statement, *args):
        with mysql.raw_connect(mysql.app_settings()) as connection:
            return mysql.query(connection, statement, *args)

    return run
