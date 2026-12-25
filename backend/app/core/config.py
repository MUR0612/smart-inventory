"""Environment configuration, validated once at startup.

Every problem is reported together, by variable name and rule. Values are never
part of an error message.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

ENVIRONMENTS = ("local", "test")
LOG_LEVELS = ("INFO", "WARNING", "ERROR")  # DEBUG would let libraries log payloads
DEFAULT_REFERENCE_DIR = Path("/var/lib/dcms-reference")
_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,31}")
_HOSTNAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
_SECRET = re.compile(r"[A-Za-z0-9_-]{32,128}")
_PLACEHOLDERS = ("change_me", "changeme", "password", "example", "placeholder")


class ConfigError(RuntimeError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)


@dataclass(frozen=True)
class Settings:
    environment: str
    public_port: int
    log_level: str
    database: DatabaseSettings
    static_dir: Path = Path("/srv/static")
    reference_dir: Path = DEFAULT_REFERENCE_DIR

    @property
    def allowed_hosts(self) -> frozenset[str]:
        """Exact Host values; derived, so the list cannot be widened by configuration."""
        return frozenset({f"127.0.0.1:{self.public_port}", f"localhost:{self.public_port}"})


@dataclass(frozen=True)
class MigrationSettings:
    database: DatabaseSettings
    application_user: str  # receives its table rights from the migration


class _Reader:
    """Reads variables and collects every problem instead of stopping at the first."""

    def __init__(self, environ: Mapping[str, str]):
        self._environ = environ
        self.problems: list[str] = []

    def matching(self, name: str, pattern: re.Pattern[str], rule: str) -> str:
        value = self._environ.get(name) or ""
        if not value:
            self.problems.append(f"{name} is not set")
        elif not pattern.fullmatch(value):
            self.problems.append(f"{name} must be {rule}")
        return value

    def identifier(self, name: str) -> str:
        return self.matching(name, _IDENTIFIER, "a lower-case identifier of at most 32 characters")

    def choice(self, name: str, allowed: tuple[str, ...], default: str) -> str:
        value = self._environ.get(name) or default
        if value not in allowed:
            self.problems.append(f"{name} must be one of {', '.join(allowed)}")
        return value

    def port(self, name: str, default: int, lowest: int) -> int:
        raw = self._environ.get(name) or str(default)
        value = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 5 else 0
        if not lowest <= value <= 65535:
            self.problems.append(f"{name} must be a port number between {lowest} and 65535")
        return value

    def secret(self, name: str) -> str:
        value = self._environ.get(name) or ""
        if not value:
            self.problems.append(f"{name} is not set")
        elif any(word in value.lower() for word in _PLACEHOLDERS):
            self.problems.append(f"{name} still contains a placeholder")
        elif not _SECRET.fullmatch(value):
            self.problems.append(f"{name} must be 32 to 128 characters from A-Z a-z 0-9 _ -")
        return value

    def database(self, account: str) -> DatabaseSettings:
        return DatabaseSettings(
            host=self.matching("DCMS_DB_HOST", _HOSTNAME, "a host name"),
            port=self.port("DCMS_DB_PORT", 3306, 1),
            name=self.identifier("DCMS_DB_NAME"),
            user=self.identifier(f"DCMS_DB_{account}_USER"),
            password=self.secret(f"DCMS_DB_{account}_PASSWORD"),
        )

    def finish(self) -> None:
        if self.problems:
            raise ConfigError(self.problems)


def load_settings(environ: Mapping[str, str]) -> Settings:
    reader = _Reader(environ)
    settings = Settings(
        environment=reader.choice("DCMS_ENV", ENVIRONMENTS, "local"),
        public_port=reader.port("DCMS_PUBLIC_PORT", 8080, 1024),
        log_level=reader.choice("DCMS_LOG_LEVEL", LOG_LEVELS, "INFO"),
        database=reader.database("APP"),
        reference_dir=Path(environ.get("DCMS_REFERENCE_DIR") or DEFAULT_REFERENCE_DIR),
    )
    reader.finish()
    return settings


def load_migration_settings(environ: Mapping[str, str]) -> MigrationSettings:
    reader = _Reader(environ)
    settings = MigrationSettings(reader.database("MIGRATOR"), reader.identifier("DCMS_DB_APP_USER"))
    reader.finish()
    return settings
