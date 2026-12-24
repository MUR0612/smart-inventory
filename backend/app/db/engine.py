"""SQLAlchemy Core engine with a bounded pool and fixed session settings."""

import ssl

from sqlalchemy import URL, Engine, create_engine

from app.core.config import DatabaseSettings

POOL_SIZE = 5
MAX_OVERFLOW = 5
POOL_TIMEOUT_SECONDS = 3
CONNECT_TIMEOUT_SECONDS = 3
LOCK_WAIT_SECONDS = 5
# Longer than both server-side limits, so MySQL reports the precise error first.
SOCKET_TIMEOUT_SECONDS = 15
SELECT_MARGIN_SECONDS = 5
SQL_MODE = (
    "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,"
    "ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
)
_SESSION = (
    f"SET SESSION time_zone = '+00:00', sql_mode = '{SQL_MODE}', "
    f"innodb_lock_wait_timeout = {LOCK_WAIT_SECONDS}, lock_wait_timeout = {LOCK_WAIT_SECONDS}, "
    "max_execution_time = "
)


def encrypted_transport() -> ssl.SSLContext:
    """Require TLS without checking who the server is.

    MySQL creates a self-signed certificate on first start, so this encrypts the
    connection but does not authenticate the server and does not stop an active
    man in the middle. The internal Compose network is what keeps others out.
    """
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def build_engine(settings: DatabaseSettings, socket_timeout: int = SOCKET_TIMEOUT_SECONDS) -> Engine:
    """A longer ``socket_timeout`` lets a SELECT run longer too: maintenance reads the whole collection."""
    url = URL.create(
        "mysql+pymysql",
        username=settings.user,
        password=settings.password,
        host=settings.host,
        port=settings.port,
        database=settings.name,
    )
    return create_engine(
        url,
        isolation_level="READ COMMITTED",
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=POOL_TIMEOUT_SECONDS,
        pool_recycle=1800,
        # Also needed for correctness: when a TLS connection dies, Python can report
        # that error again on the next healthy connection used by the same thread.
        # The ping absorbs it, and reconnecting clears it.
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "charset": "utf8mb4",
            "connect_timeout": CONNECT_TIMEOUT_SECONDS,
            "read_timeout": socket_timeout,
            "write_timeout": socket_timeout,
            "init_command": f"{_SESSION}{(socket_timeout - SELECT_MARGIN_SECONDS) * 1000}",
            "local_infile": False,
            "ssl": encrypted_transport(),
        },
    )
