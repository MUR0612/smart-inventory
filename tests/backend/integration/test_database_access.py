"""Accounts, transport encryption, session settings and the Unit of Work."""

import threading
from dataclasses import replace

import pymysql
import pytest
from sqlalchemy import text

from app.core.errors import ConcurrentOperation, DatabaseUnavailable
from app.db.engine import MAX_OVERFLOW, POOL_SIZE, SQL_MODE, build_engine
from app.db.schema_version import EXPECTED_SCHEMA_VERSION
from app.db.uow import Database
from app.services.system import SystemService
from support import mysql

ADD = text("UPDATE zz_probe SET n = n + :amount WHERE id = :id")
INSERT = text("INSERT INTO zz_probe VALUES (:id, :n)")


# --- accounts and transport


@pytest.mark.tc("TC-DB-023", "TC-SEC-023")
def test_application_account_has_dml_only():
    with mysql.raw_connect(mysql.app_settings()) as connection:
        grants = {row[0] for row in mysql.query(connection, "SHOW GRANTS")}
        rights = {grant.split(" ON ")[1].split(" TO ")[0]: grant.split(" ON ")[0] for grant in grants}
        write = "GRANT SELECT, INSERT, UPDATE, DELETE"
        tables = (
            "car_brands", "model_manufacturers", "tags", "diecast_models", "collections", "diecast_model_tags",
            "model_covers",
        )  # fmt: skip
        rights = {scope: right for scope, right in rights.items() if not scope.startswith("`dcms_test_")}
        assert rights == {
            "*.*": "GRANT USAGE",
            "`dcms`.`countries`": "GRANT SELECT",
            "`dcms`.`schema_migrations`": "GRANT SELECT",
            **{f"`dcms`.`{table}`": write for table in tables},
        }
        for statement in (
            "CREATE TABLE zz_no (id INT)",
            "CREATE DATABASE zz_no",
            "DROP DATABASE dcms",
            "SELECT * FROM mysql.user",
            "DELETE FROM schema_migrations",
            "INSERT INTO countries (code, name) VALUES ('ZZ', 'x')",
            "ALTER TABLE tags ADD zz INT",
            "GRANT SELECT ON dcms.tags TO CURRENT_USER()",
            "CREATE USER zz_no",
            "SET GLOBAL max_connections = 10",
        ):
            with pytest.raises(pymysql.err.MySQLError) as caught:
                mysql.query(connection, statement)
            assert caught.value.args[0] in (1044, 1142, 1227), statement


@pytest.mark.tc("TC-SEC-023")
def test_migration_account_is_limited_to_the_schema(migrator):
    mysql.query(migrator, "CREATE TABLE zz_ddl (id INT)")
    mysql.query(migrator, "DROP TABLE zz_ddl")
    for statement in ("CREATE DATABASE zz_no", "CREATE USER zz_no", "SELECT * FROM mysql.user"):
        with pytest.raises(pymysql.err.MySQLError):
            mysql.query(migrator, statement)


@pytest.mark.tc("TC-SUP-M201-017")
@pytest.mark.parametrize("settings", [mysql.app_settings, mysql.migrator_settings])
def test_unencrypted_connections_are_refused(settings):
    with pytest.raises(pymysql.err.OperationalError) as caught:
        mysql.raw_connect(settings(), ssl=None, ssl_disabled=True)
    assert caught.value.args[0] in (1045, 3159)


@pytest.mark.tc("TC-SUP-M201-019")
def test_root_is_not_reachable_over_the_network():
    with pytest.raises(pymysql.err.OperationalError) as caught:
        mysql.raw_connect(replace(mysql.app_settings(), user="root"))
    assert caught.value.args[0] in (1045, 1130)


@pytest.mark.tc("TC-SUP-M201-018", "TC-DB-022")
def test_every_pooled_connection_has_the_session_settings(engine):
    connections = [engine.connect() for _ in range(POOL_SIZE + 1)]
    try:
        for connection in connections:
            row = connection.execute(
                text(
                    "SELECT @@time_zone, @@sql_mode, @@innodb_lock_wait_timeout, @@max_execution_time, "
                    "@@transaction_isolation, @@character_set_connection, TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), NOW())"
                )
            ).one()
            assert set(row[1].split(",")) == set(SQL_MODE.split(","))
            assert (row[0], *row[2:]) == ("+00:00", 5, 10_000, "READ-COMMITTED", "utf8mb4", 0)
            assert connection.execute(text("SHOW SESSION STATUS LIKE 'Ssl_cipher'")).one()[1]
    finally:
        for connection in connections:
            connection.close()


# --- Unit of Work


@pytest.mark.tc("TC-SUP-M201-014")
def test_only_an_explicit_commit_persists(database, probe):
    with database.write() as tx:
        tx.connection.execute(ADD, {"id": 1, "amount": 5})
    assert probe()[1] == 0
    with pytest.raises(ZeroDivisionError), database.write() as tx:
        tx.connection.execute(ADD, {"id": 1, "amount": 5})
        raise ZeroDivisionError
    assert probe()[1] == 0
    with database.write() as tx:
        tx.connection.execute(ADD, {"id": 1, "amount": 5})
        tx.commit()
        with pytest.raises(RuntimeError, match="already been committed"):
            _ = tx.connection
    assert probe()[1] == 5


@pytest.mark.tc("TC-SUP-M201-014")
def test_units_of_work_cannot_be_nested(database, probe):
    with database.write(), pytest.raises(RuntimeError, match="nested"), database.read():
        pass
    with database.write() as tx:  # the guard is released again
        tx.commit()


@pytest.mark.tc("TC-SUP-M201-018")
def test_read_uses_one_snapshot_and_cannot_write(database, probe, migrator):
    with database.read() as connection:
        count = text("SELECT COUNT(*) FROM zz_probe")
        assert connection.execute(count).scalar() == 2
        mysql.query(migrator, "INSERT INTO zz_probe VALUES (3, 0)")
        assert connection.execute(count).scalar() == 2
        with pytest.raises(Exception, match="1792"):
            connection.execute(ADD, {"id": 1, "amount": 1})
    with database.write() as tx:  # the pooled connection is back to normal
        assert tx.connection.execute(text("SELECT @@transaction_isolation")).scalar() == "READ-COMMITTED"
        tx.connection.execute(ADD, {"id": 1, "amount": 1})
        tx.commit()
    assert probe()[1] == 1


@pytest.mark.tc("TC-CON-017")
def test_lock_timeout_rolls_back_the_whole_transaction(database, probe):
    with mysql.raw_connect(mysql.app_settings(), autocommit=False) as holder:
        mysql.query(holder, "SELECT * FROM zz_probe WHERE id = 2 FOR UPDATE")
        with pytest.raises(ConcurrentOperation) as caught, database.write() as tx:
            tx.connection.execute(text("SET SESSION innodb_lock_wait_timeout = 1"))
            tx.connection.execute(ADD, {"id": 1, "amount": 7})
            tx.connection.execute(ADD, {"id": 2, "amount": 7})
            tx.commit()
        holder.rollback()
    assert (caught.value.status, caught.value.details) == (409, {"outcome": "not_committed"})
    assert probe() == {1: 0, 2: 0}


@pytest.mark.tc("TC-CON-018")
def test_deadlock_has_one_victim_and_no_retry(database, probe):
    barrier = threading.Barrier(2, timeout=10)
    outcomes = {}

    def run(first, second, amount):
        attempts = 0
        try:
            with database.write() as tx:
                attempts += 1
                tx.connection.execute(ADD, {"id": first, "amount": amount})
                barrier.wait()
                tx.connection.execute(ADD, {"id": second, "amount": amount})
                tx.commit()
            outcomes[amount] = ("committed", attempts)
        except ConcurrentOperation:
            outcomes[amount] = ("conflict", attempts)

    threads = [threading.Thread(target=run, args=args) for args in ((1, 2, 10), (2, 1, 100))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    assert sorted(outcomes.values()) == [("committed", 1), ("conflict", 1)]
    winner = next(amount for amount, (state, _) in outcomes.items() if state == "committed")
    assert probe() == {1: winner, 2: winner}


@pytest.mark.tc("TC-CON-020")
def test_connection_lost_before_commit(database, probe):
    with pytest.raises(DatabaseUnavailable) as caught, database.write() as tx:
        tx.connection.execute(ADD, {"id": 1, "amount": 3})
        thread_id = tx.connection.execute(text("SELECT CONNECTION_ID()")).scalar()
        with mysql.raw_connect(mysql.app_settings()) as other:
            mysql.query(other, "KILL %s", thread_id)
        tx.connection.execute(ADD, {"id": 2, "amount": 3})
    assert caught.value.outcome == "not_committed"
    assert probe() == {1: 0, 2: 0}
    with database.write() as tx:  # the pool recovered
        tx.connection.execute(ADD, {"id": 1, "amount": 1})
        tx.commit()
    assert probe()[1] == 1


@pytest.mark.tc("TC-CON-020")
def test_dead_connection_does_not_break_the_next_operation_of_the_thread(engine, database, probe):
    """A dead TLS connection can poison a healthy one in the same thread; the pool must hide that."""
    first, second = engine.connect(), engine.connect()
    first.close()
    second.close()  # two idle, healthy connections
    with pytest.raises(DatabaseUnavailable), database.write() as tx:
        thread_id = tx.connection.execute(text("SELECT CONNECTION_ID()")).scalar()
        with mysql.raw_connect(mysql.app_settings()) as other:
            mysql.query(other, "KILL %s", thread_id)
        tx.connection.execute(ADD, {"id": 1, "amount": 1})
    for _ in range(3):
        with database.write() as tx:
            tx.connection.execute(ADD, {"id": 1, "amount": 1})
            tx.commit()
    assert probe() == {1: 3, 2: 0}


@pytest.mark.tc("TC-CON-019", "TC-SUP-M201-015")
def test_lost_commit_answer_is_reported_as_unknown_and_not_repeated(probe, logs):
    settings = mysql.app_settings()
    proxy = mysql.CuttableProxy(settings.host, settings.port)
    engine = build_engine(replace(settings, host="127.0.0.1", port=proxy.port))
    try:
        with pytest.raises(DatabaseUnavailable) as caught, Database(engine).write() as tx:
            tx.connection.execute(INSERT, {"id": 9, "n": 1})
            tx.connection.execute(ADD, {"id": 1, "amount": 1})
            proxy.cut_replies()
            tx.commit()
        assert (caught.value.status, caught.value.details) == (503, {"outcome": "unknown"})
        assert engine.pool.checkedout() == 0
    finally:
        proxy.close()
        engine.dispose()
    # The server did apply it, exactly once: this is why a blind retry is wrong.
    assert probe() == {1: 1, 2: 0, 9: 1}
    assert sum("commit_outcome_unknown" in line for line in logs) == 1


@pytest.mark.tc("TC-SUP-M201-016")
def test_exhausted_pool_fails_fast_and_recovers(engine, database):
    held = [engine.connect() for _ in range(POOL_SIZE + MAX_OVERFLOW)]
    try:
        with pytest.raises(DatabaseUnavailable), database.read():
            pass
    finally:
        for connection in held:
            connection.close()
    with database.read() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1


# --- readiness


@pytest.mark.tc("TC-ARC-014")
def test_readiness_depends_on_the_schema_version(database, logs):
    assert SystemService(database, EXPECTED_SCHEMA_VERSION).readiness().ready
    state = SystemService(database, EXPECTED_SCHEMA_VERSION + 1)
    assert (state.readiness().database, state.readiness().schema) == ("up", "mismatch")
    with pytest.raises(DatabaseUnavailable) as caught:
        state.require_ready()
    assert caught.value.details["checks"] == {"database": "up", "schema": "mismatch"}
    assert any("schema_version_mismatch" in line for line in logs)
