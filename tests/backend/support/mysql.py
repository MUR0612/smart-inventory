"""Helpers for tests that use the real MySQL server of a disposable stack."""

import contextlib
import os
import socket
import threading
from dataclasses import replace

import pymysql

from app.core.config import DatabaseSettings, load_settings
from app.db.engine import encrypted_transport


def app_settings() -> DatabaseSettings:
    return load_settings(os.environ).database


def migrator_settings() -> DatabaseSettings:
    return replace(
        app_settings(), user=os.environ["DCMS_DB_MIGRATOR_USER"], password=os.environ["DCMS_DB_MIGRATOR_PASSWORD"]
    )


def raw_connect(settings: DatabaseSettings, **options) -> pymysql.Connection:
    """A plain driver connection, independent of the code under test."""
    options = {
        "ssl": encrypted_transport(),
        "autocommit": True,
        "connect_timeout": 5,
        "read_timeout": 20,
        "database": settings.name,
        **options,
    }
    return pymysql.connect(
        host=settings.host, port=settings.port, user=settings.user, password=settings.password, **options
    )


def query(connection: pymysql.Connection, sql: str, *args):
    with connection.cursor() as cursor:
        cursor.execute(sql, args or None)
        return cursor.fetchall()


class CuttableProxy:
    """Forwards one TCP connection. After ``cut_replies()`` the server still
    receives and executes requests, but its answer is lost with the connection."""

    def __init__(self, host: str, port: int):
        self._target = (host, port)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port = self._listener.getsockname()[1]
        self._cut = threading.Event()
        self._sockets: list[socket.socket] = [self._listener]
        threading.Thread(target=self._accept, daemon=True).start()

    def cut_replies(self) -> None:
        self._cut.set()

    def close(self) -> None:
        for item in self._sockets:
            with contextlib.suppress(OSError):
                item.shutdown(socket.SHUT_RDWR)
            item.close()

    def _accept(self) -> None:
        with contextlib.suppress(OSError):
            while True:
                client, _ = self._listener.accept()
                server = socket.create_connection(self._target)
                self._sockets += [client, server]
                threading.Thread(target=self._pump, args=(client, server, False), daemon=True).start()
                threading.Thread(target=self._pump, args=(server, client, True), daemon=True).start()

    def _pump(self, source: socket.socket, sink: socket.socket, replies: bool) -> None:
        with contextlib.suppress(OSError):
            while data := source.recv(65536):
                if replies and self._cut.is_set():
                    sink.shutdown(socket.SHUT_RDWR)
                    return
                sink.sendall(data)
