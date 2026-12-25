"""Back up and restore the DCMS database. Needs Docker and Python only; run it on the computer that runs DCMS.

    python scripts/dcms_backup.py backup  --output <folder outside the project>
    python scripts/dcms_backup.py restore --input <package> --output <folder for the safety backup>
    python scripts/dcms_backup.py switch  <volume> --confirm         # use the restored data, or go back
    python scripts/dcms_backup.py resume                             # keep the current data and work again
    python scripts/dcms_backup.py status

restore never changes the current data: it stops the application, closes the current volume for writing, makes a
backup of it, loads the package into a new volume and checks it. Only switch makes the application use that. The
volume it replaces is kept, closed, and can be switched back to. This program removes no volume that could have
been used; "status" lists them, and removing one is your decision.

After any interruption: "status" shows what is there, "resume" opens the volume that the settings name.

A backup package holds your whole collection, unencrypted. Keep it outside the project and protect it like the
data itself. The checksums detect damage, not forgery: restore only packages that you made.

Exit codes: 0 done, 1 failed (the message says what to do), 2 wrong use, 3 confirmation needed.
"""

import argparse
import contextlib
import datetime
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import IO

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from init_env import write_new  # noqa: E402

FORMAT, FORMAT_VERSION = "dcms-backup", 1
ENTRIES = ("manifest.json", "dump.sql", "SHA256SUMS")
# Of the uncompressed dump, in every step that makes, packs, checks or loads one (BATCH3_CONTRACT §7).
MAX_DUMP_BYTES = 12 * 1024**3
# Measured, rounded up: hexadecimal pictures pack to a little more than half their size.
PACKED = 0.6
SPARE_BYTES = 256 * 1024**2
MAX_META_BYTES = 64 * 1024
TRAILER = b"-- Dump completed\n"
# Deterministic on purpose: the same data gives the same lines, which is how a restored database is compared.
DUMP_OPTIONS = (
    "--single-transaction --skip-lock-tables --no-tablespaces --skip-add-locks --skip-triggers "
    "--set-gtid-purged=OFF --hex-blob --order-by-primary --skip-extended-insert --skip-dump-date "
    "--default-character-set=utf8mb4"
)
_PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
MAINTENANCE_FOLDER = ".dcms-maintenance"
_WORK = re.compile(r"dcms-work-[0-9a-f]+")
RESTORE_RIGHTS = "SELECT, INSERT, CREATE, DROP, ALTER, INDEX, REFERENCES"
_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,31}")
_PASSWORDS = ("DCMS_DB_APP_PASSWORD", "DCMS_DB_MIGRATOR_PASSWORD", "DCMS_DB_ROOT_PASSWORD")


class Failure(RuntimeError):
    """The message is safe to print: it holds no data and no password."""


def expected_schema_version() -> int:
    source = (ROOT / "backend" / "app" / "db" / "schema_version.py").read_text(encoding="utf-8")
    return int(re.search(r"^EXPECTED_SCHEMA_VERSION = (\d+)$", source, re.M)[1])


def read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise Failure(f"{path} does not exist")
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.lstrip().startswith("#"))


def outside_project(folder: Path) -> Path:
    folder = folder.resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise Failure("the backup folder must be outside the project folder")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def readable(size: float) -> str:
    return f"{size / 1024**3:.1f} GiB"


def too_large(size: float) -> Failure:
    return Failure(
        f"the uncompressed dump has {readable(size)} or more; this program supports {readable(MAX_DUMP_BYTES)}. "
        "Nothing was written. Fewer or smaller cover images make it smaller"
    )


def require_space(*needs: tuple[Path, float]) -> None:
    """Refuse before the work. Folders on the same disk share its free space."""
    disks: dict[int, tuple[Path, float]] = {}
    for folder, size in needs:
        device = folder.stat().st_dev
        disks[device] = (folder, disks.get(device, (folder, 0))[1] + size)
    for folder, size in disks.values():
        free = shutil.disk_usage(folder).free
        if free < size + SPARE_BYTES:
            raise Failure(
                f"not enough free disk space for {folder}: about {readable(size + SPARE_BYTES)} needed, "
                f"{readable(free)} free. Free some space or choose a folder on another disk"
            )


def rows_in(dump: Path) -> dict[str, int]:
    """One INSERT line per row, so the dump itself says how many rows each table holds."""
    counts: dict[str, int] = {}
    with dump.open("rb") as handle:
        for line in handle:
            if found := re.match(rb"INSERT INTO `([a-z_]+)`", line):
                name = found[1].decode()
                counts[name] = counts.get(name, 0) + 1
    return counts


def content_digest(dump: Path) -> str:
    """Of everything but comments, which name the server version."""
    digest = hashlib.sha256()
    with dump.open("rb") as handle:
        for line in handle:
            if not line.startswith(b"--"):
                digest.update(line)
    return digest.hexdigest()


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_package(target: Path, dump: Path, manifest: dict) -> None:
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True).encode("utf-8")
    sums = f"{hashlib.sha256(manifest_bytes).hexdigest()}  manifest.json\n{file_digest(dump)}  dump.sql\n"
    partial = target.with_name(target.name + ".partial")
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle, zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", manifest_bytes)
            archive.write(dump, "dump.sql")
            archive.writestr("SHA256SUMS", sums)
        if target.exists():
            raise Failure(f"{target} already exists")
        os.replace(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)  # our own, and incomplete
        raise


def open_package(package: Path, into: Path, schema: int) -> tuple[dict, Path]:
    """Check everything about a package and unpack its dump into ``into``. Nothing else is touched.

    Only the three expected names are accepted, so no entry can name a path.
    """
    try:
        with zipfile.ZipFile(package) as archive:
            entries = archive.infolist()
            if sorted(entry.filename for entry in entries) != sorted(ENTRIES):
                raise Failure("the package does not hold exactly manifest.json, dump.sql and SHA256SUMS")
            for entry in entries:
                limit = MAX_DUMP_BYTES if entry.filename == "dump.sql" else MAX_META_BYTES
                if entry.flag_bits & 1 or entry.file_size > limit:
                    raise Failure(f"{entry.filename} is encrypted or too large")
            require_space((into, archive.getinfo("dump.sql").file_size))
            manifest_bytes = archive.read("manifest.json")
            sums = archive.read("SHA256SUMS").decode("ascii")
            dump = into / "dump.sql"
            digest, size = hashlib.sha256(), 0
            with archive.open("dump.sql") as source, dump.open("wb") as out:
                while chunk := source.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_DUMP_BYTES:
                        raise Failure("dump.sql is too large")
                    digest.update(chunk)
                    out.write(chunk)
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise Failure(f"the disk of {into} is full") from None
        raise Failure(f"the package cannot be read ({type(error).__name__})") from None
    except (zipfile.BadZipFile, zlib_error(), EOFError, UnicodeDecodeError, NotImplementedError) as error:
        raise Failure(f"the package cannot be read ({type(error).__name__})") from None

    wanted = f"{hashlib.sha256(manifest_bytes).hexdigest()}  manifest.json\n{digest.hexdigest()}  dump.sql\n"
    if sums != wanted:
        raise Failure("a checksum does not match: the package is damaged")
    try:
        manifest = json.loads(manifest_bytes)
        if (manifest["format"], manifest["format_version"]) != (FORMAT, FORMAT_VERSION):
            raise Failure("this package format is not supported")
        listed = manifest["files"]["dump.sql"]
        if (listed["size"], listed["sha256"]) != (size, digest.hexdigest()):
            raise Failure("the manifest does not describe dump.sql")
        version = manifest["schema_version"]
        if type(version) is not int or not 1 <= version <= schema:
            raise Failure(f"schema version {version} of the package is not supported by this release")
        if not isinstance(manifest["rows"], dict) or not _IDENTIFIER.fullmatch(manifest["database"]):
            raise Failure("the manifest is not valid")
    except (ValueError, KeyError, TypeError):
        raise Failure("the manifest is not valid") from None
    with dump.open("rb") as handle:
        handle.seek(max(0, size - len(TRAILER)))
        if handle.read().replace(b"\r\n", b"\n") != TRAILER:
            raise Failure("the dump is not complete")
    if rows_in(dump) != manifest["rows"]:
        raise Failure("the dump does not hold the rows that the manifest lists")
    return manifest, dump


def zlib_error() -> type[Exception]:
    import zlib

    return zlib.error


class Compose:
    """docker compose for one project. Passwords travel through stdin, never on a command line."""

    def __init__(self, project: str, env_file: Path, files: list[Path], instead: dict[str, str] | None = None):
        """``instead`` replaces settings of the file for this project only, without a second file."""
        self.project, self.env_file, self.files = project, env_file, files
        # The shell outranks --env-file; do not let it leak in.
        inherited = {name: value for name, value in os.environ.items() if not name.startswith(("DCMS_", "COMPOSE_"))}
        self.environment = inherited | (instead or {})

    def command(self, *args: str) -> list[str]:
        files = [part for path in self.files for part in ("-f", str(path))]
        return ["docker", "compose", "-p", self.project, "--env-file", str(self.env_file), *files, *args]

    def run(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
        # No terminal input: compose must never ask whether it may recreate a volume, and get a yes by accident.
        result = subprocess.run(
            self.command(*args), cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, env=self.environment
        )
        if check and result.returncode:
            raise Failure(f"docker compose {args[0]} failed: {tail(result.stderr)}")
        return result

    def running(self) -> set[str]:
        return set(self.run("ps", "--services", "--status", "running").stdout.decode().split())

    def sql(self, statements: str) -> str:
        """Statements as the root account, which only exists on the socket inside the container."""
        script = 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot --protocol=socket --batch --skip-column-names'
        result = subprocess.run(
            self.command("exec", "-T", "db", "sh", "-c", script),
            cwd=ROOT,
            input=statements.encode("utf-8"),
            capture_output=True,
            env=self.environment,
        )
        if result.returncode:
            raise Failure(f"a database statement failed: {tail(result.stderr)}")
        return result.stdout.decode("utf-8")

    def resolved(self) -> dict:
        """The configuration as Compose understands the files, which is what counts when it starts something."""
        return json.loads(self.run("config", "--format", "json").stdout)

    def database_service(self) -> dict:
        service = self.resolved()["services"]["db"]
        # Compose doubles every dollar sign in this output.
        environment = {name: str(value).replace("$$", "$") for name, value in service["environment"].items()}
        return {"image": service["image"], "environment": environment}

    def close(self, yes: bool) -> None:
        """Refuse every write, also after a restart, or allow them again. Kept in the volume by MySQL itself.

        Root is exempt. Turning it on waits for transactions that are committing.
        """
        self.sql(f"SET PERSIST read_only = {'ON' if yes else 'OFF'};\n")
        if self.sql("SELECT @@GLOBAL.read_only;\n").strip() != str(int(yes)):
            raise Failure("the database did not accept the change of read_only")

    def pause_writes(self) -> None:
        """Refuse writes until the next start only: this does not mark the volume as closed."""
        self.sql("SET GLOBAL read_only = ON;\n")

    def set_passwords(self, settings: dict[str, str]) -> None:
        def quoted(text: str) -> str:
            return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"

        accounts = [
            (f"{quoted(settings['DCMS_DB_APP_USER'])}@'%'", settings["DCMS_DB_APP_PASSWORD"]),
            (f"{quoted(settings['DCMS_DB_MIGRATOR_USER'])}@'%'", settings["DCMS_DB_MIGRATOR_PASSWORD"]),
            ("'root'@'localhost'", settings["MYSQL_ROOT_PASSWORD"]),
        ]
        self.sql("".join(f"ALTER USER {name} IDENTIFIED BY {quoted(password)};\n" for name, password in accounts))

    @contextlib.contextmanager
    def account(self, name: str, rights: str, database: str) -> Iterator[str]:
        """A short-lived local account with only the rights of one task. Yields its password."""
        password = secrets.token_urlsafe(32)
        self.sql(
            f"DROP USER IF EXISTS '{name}'@'localhost';\n"
            f"CREATE USER '{name}'@'localhost' IDENTIFIED BY '{password}';\n"
            f"GRANT {rights} ON `{database}`.* TO '{name}'@'localhost';\n"
        )
        try:
            yield password
        finally:
            self.sql(f"DROP USER IF EXISTS '{name}'@'localhost';\n")

    def dump(self, database: str, target: Path) -> None:
        with self.account("dcms_backup", "SELECT", database) as password:
            script = (
                "read -r MYSQL_PWD; export MYSQL_PWD; "
                f"exec mysqldump -udcms_backup --protocol=socket {DUMP_OPTIONS} {database}"
            )
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
            with os.fdopen(descriptor, "wb") as out, tempfile.TemporaryFile() as errors:
                process = subprocess.Popen(
                    self.command("exec", "-T", "db", "sh", "-c", script),
                    cwd=ROOT,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=errors,
                    env=self.environment,
                )
                size = 0
                try:
                    with contextlib.suppress(BrokenPipeError), process.stdin as pipe:
                        pipe.write((password + "\n").encode())
                    while chunk := process.stdout.read(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_DUMP_BYTES:
                            raise too_large(size)
                        out.write(chunk)
                except BaseException:
                    process.kill()  # mysqldump ends when nobody reads what it writes
                    raise
                finally:
                    process.stdout.close()
                    returncode = process.wait()
                errors.seek(0)
                if returncode:
                    raise Failure(f"mysqldump failed: {tail(errors.read())}")

    def dump_size(self, database: str) -> int:
        """About how large a dump will be, erring to the high side, from what the server knows without a dump."""
        name = f"'{database}'"  # a checked identifier
        tables = self.sql(f"SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = {name};\n").split()  # noqa: S608
        files = self.sql(
            "SELECT COALESCE(SUM(FILE_SIZE), 0) FROM information_schema.INNODB_TABLESPACES "  # noqa: S608
            f"WHERE NAME LIKE CONCAT({name}, '/%') AND NAME <> CONCAT({name}, '/model_covers');\n"
        )
        # Counted, not taken from the file: the file does not shrink when covers are removed.
        covers = (
            self.sql(f"SELECT COALESCE(SUM(LENGTH(content)), 0) FROM `{database}`.model_covers;\n")  # noqa: S608
            if "model_covers" in tables
            else "0"
        )
        return 2 * (int(files) + int(covers))  # two hexadecimal digits for each byte

    def load(self, database: str, dump: Path) -> None:
        """--binary-mode: the client obeys no commands of its own, such as running a shell, inside the file."""
        with self.account("dcms_restore", RESTORE_RIGHTS, database) as password:
            script = (
                "read -r MYSQL_PWD; export MYSQL_PWD; "
                f"exec mysql --binary-mode -udcms_restore --protocol=socket {database}"
            )
            with tempfile.TemporaryFile() as errors:
                process = subprocess.Popen(
                    self.command("exec", "-T", "db", "sh", "-c", script),
                    cwd=ROOT,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=errors,
                    env=self.environment,
                )
                # A broken pipe means that the server refused a statement; the exit code says so.
                with contextlib.suppress(BrokenPipeError, OSError), process.stdin as pipe, dump.open("rb") as source:
                    pipe.write((password + "\n").encode())
                    while chunk := source.read(1024 * 1024):
                        pipe.write(chunk)
                if process.wait():
                    errors.seek(0)
                    # The message of a refused statement can quote data: show the error number only.
                    number = re.search(rb"ERROR (\d+)", errors.read())
                    raise Failure(f"loading the dump failed (MySQL error {number[1].decode() if number else '?'})")


def tail(output: bytes) -> str:
    return output.decode("utf-8", errors="replace").strip()[-600:]


def docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], capture_output=True, text=True)
    if result.returncode:
        raise Failure(f"docker {args[0]} {args[1]} failed: {result.stderr.strip()[-600:]}")
    return result.stdout


class Installation:
    """Every effect on Docker and MySQL, and every observation of them. It decides nothing."""

    def __init__(self, project: str, env_file: Path, files: list[Path]):
        self.project, self.files = project, files
        self.current = Compose(project, env_file, files)

    def volumes(self) -> set[str]:
        return set(docker("volume", "ls", "--format", "{{.Name}}").split())

    def selected(self) -> str:
        """The volume that the settings name."""
        return self.current.resolved()["volumes"]["mysql_data"]["name"]

    def _database(self) -> list[str]:
        """The ID of the database container, running or not. A container of "compose run" is not it."""
        labels = {"project": self.project, "service": "db", "oneoff": "False"}
        filters = [
            part for name, value in labels.items() for part in ("--filter", f"label=com.docker.compose.{name}={value}")
        ]
        return docker("ps", "-a", "-q", "--no-trunc", *filters).split()

    def mounted(self) -> str | None:
        """The volume of the database container that exists now, running or not."""
        found = self._database()
        if not found:
            return None
        template = '{{range .Mounts}}{{if eq .Destination "/var/lib/mysql"}}{{.Name}}{{end}}{{end}}'
        return docker("inspect", found[0], "--format", template).strip()

    def users(self, volume: str) -> set[str]:
        """Running containers that hold the volume, other than the database container itself."""
        own = self._database()
        lines = docker(
            "ps", "--no-trunc", "--filter", f"volume={volume}", "--format", "{{.ID}} {{.Names}}"
        ).splitlines()
        return {line.split()[1] for line in lines if line.split()[0] not in own}

    def closed(self, volume: str) -> bool:
        """Read from the volume itself, so it is known for a stopped database too. The volume must exist."""
        script = "[ ! -e /v/mysqld-auto.cnf ] || cat /v/mysqld-auto.cnf"
        text = docker(
            "run", "--rm", "--network", "none", "--entrypoint", "sh", "-v", f"{volume}:/v:ro",
            self.current.database_service()["image"], "-c", script,
        )  # fmt: skip
        try:
            persisted = json.loads(text) if text.strip() else {}
            return persisted.get("mysql_dynamic_variables", {}).get("read_only", {}).get("Value") == "ON"
        except (ValueError, AttributeError):
            raise Failure(f"the persisted settings of {volume} cannot be read") from None

    def free_space(self, volume: str) -> int:
        """In the place where Docker keeps its volumes. With Docker Desktop that is a virtual disk, which can also be
        stopped by the real one below it; that is not visible from here."""
        text = docker(
            "run", "--rm", "--network", "none", "--entrypoint", "df", "-v", f"{volume}:/v:ro",
            self.current.database_service()["image"], "--output=avail", "-B1", "/v",
        )  # fmt: skip
        return int(text.split()[-1])

    def dump_size(self, database: str) -> int:
        return self.current.dump_size(database)

    def app_running(self) -> bool:
        return "app" in self.current.running()

    def stop_app(self) -> None:
        self.current.run("stop", "app")

    def start_database(self) -> None:
        self.current.run("up", "-d", "--wait", "--wait-timeout", "120", "db")

    def start_app(self) -> None:
        # Compose gives up at once on a container that is unhealthy already, such as one that waited for a migration.
        if "unhealthy" in self.current.run("ps", "--format", "{{.Health}}", "app").stdout.decode().split():
            self.stop_app()
        self.current.run("up", "-d", "--wait", "--wait-timeout", "180", "app")

    def close(self, yes: bool) -> None:
        self.current.close(yes)

    def remove_containers(self) -> None:
        self.current.run("down", "--timeout", "60")  # never with --volumes

    def fill(self, volume: str, manifest: dict, dump: Path) -> None:
        """Create ``volume``, load the dump and check it, in a Compose project of its own. Closing it comes last:
        a volume that is not closed was not finished."""
        restore_id = volume.rsplit("_", 1)[-1]
        database = manifest["database"]
        # Created here rather than by compose, so that no project sees it as its own to recreate or remove.
        docker(
            "volume", "create", "--label", "dcms.owner=restore", "--label", f"dcms.restore_id={restore_id}", volume
        )  # fmt: skip
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        place = {"DCMS_DB_VOLUME": volume, "DCMS_HOST_PORT": str(port)}
        with tempfile.TemporaryDirectory(prefix="load-", dir=dump.parent, ignore_cleanup_errors=True) as work:
            project = f"{self.project}-restore-{restore_id}"
            files = [*self.files, labelled(restore_id, Path(work))]
            # Loaded under fresh passwords, which exist in memory only.
            fresh = {name: secrets.token_urlsafe(32) for name in _PASSWORDS}
            loading = Compose(project, self.current.env_file, files, place | fresh)
            final = Compose(project, self.current.env_file, files, place)
            try:
                loading.run("up", "-d", "--wait", "--wait-timeout", "180", "db")
                loading.load(database, dump)
                check = Path(work, "restored.sql")
                loading.dump(database, check)
                if rows_in(check) != manifest["rows"] or content_digest(check) != content_digest(dump):
                    raise Failure("the restored data differs from the package")
                check.unlink()
                print(f"loaded and compared: {sum(manifest['rows'].values())} rows are the same")
                loading.set_passwords(final.database_service()["environment"])
                # From here on with the passwords of the settings file: the steps below prove all three of them.
                final.run("up", "-d", "--wait", "--wait-timeout", "120", "db")
                # Verifies the checksums of the applied migrations, adds newer ones and grants the app its rights.
                final.run("run", "--rm", "migrate")
                check_constraints(final, database)
                print(final.run("run", "--rm", "--no-deps", "app", "python", "-m", "app.verify_data").stdout.decode())
                renumber(final, database)
                # This application has a local port. A write that it accepted would be lost if the restore failed now.
                final.pause_writes()
                final.run("up", "-d", "--wait", "--wait-timeout", "120", "app")
                print("the application starts and is ready on the restored data")
                final.run("stop", "app")
                final.close(True)
                final.run("down", "--timeout", "60")
            except BaseException:
                final.run("down", "--timeout", "30", check=False)
                raise

    def remove_volume(self, volume: str) -> None:
        docker("volume", "rm", volume)

    def counters(self, database: str) -> dict[str, int]:
        return id_counters(self.current, database)

    def _helper(self, files: list[Path], volume: str) -> Compose:
        """The database of ``volume`` alone, in a Compose project that only a switch to this volume uses: a Docker
        command that outlives a killed switch cannot reach the helper of another volume."""
        name = f"{self.project}-switch-{hashlib.sha256(volume.encode()).hexdigest()[:8]}"
        return Compose(name, self.current.env_file, files, {"DCMS_DB_VOLUME": volume})

    def remove_helper(self, volume: str) -> None:
        """What a killed switch to this volume left running. With the lock held, no other switch is using it."""
        self._helper(self.files, volume).run("down", "--timeout", "60")  # never with --volumes

    def carry_counters(self, volume: str, database: str, issued: dict[str, int]) -> None:
        """Raise the ID counters of a volume that is not in use. It stays closed."""
        with tempfile.TemporaryDirectory(prefix="dcms-switch-", ignore_cleanup_errors=True) as work:
            helper = self._helper([*self.files, labelled("switch", Path(work))], volume)
            try:
                helper.run("up", "-d", "--wait", "--wait-timeout", "120", "db")
                raise_counters(helper, database, issued)
                helper.run("down", "--timeout", "60")
            except BaseException:
                helper.run("down", "--timeout", "60", check=False)
                raise


def labelled(restore_id: str, folder: Path) -> Path:
    """The Compose file that marks what a project of this program starts, and keeps it from starting again by itself."""
    label = f'labels: {{ dcms.restore_id: "{restore_id}" }}'
    override = folder / "restore.yaml"
    # The reference cache is rebuildable; in memory here, so that no restore leaves a volume of it behind.
    cache = "volumes: [{ type: tmpfs, target: /var/lib/dcms-reference }]"
    override.write_text(
        f'services:\n  app: {{ restart: "no", {label}, {cache} }}\n  db: {{ restart: "no", {label} }}\n'
        f"networks:\n  edge: {{ {label} }}\n  data: {{ {label} }}\n",
        encoding="utf-8",
    )
    return override


def id_counters(target: Compose, database: str) -> dict[str, int]:
    """For every table that gives out IDs, a number that is not below any ID given out so far. MySQL keeps it when rows
    are deleted; the highest ID in the table would miss those. It is the next ID, but after a restart of the server and
    until the next new row it is the last one (seen with 8.4.13)."""
    lines = target.sql(
        "SET SESSION information_schema_stats_expiry = 0;\n"  # noqa: S608 - otherwise the answer can be a day old
        "SELECT TABLE_NAME, COALESCE(AUTO_INCREMENT, 1) FROM information_schema.TABLES "
        f"WHERE TABLE_SCHEMA = '{database}' AND TABLE_NAME IN (SELECT TABLE_NAME FROM information_schema.COLUMNS "
        f"WHERE TABLE_SCHEMA = '{database}' AND EXTRA LIKE '%auto_increment%');\n"
    ).splitlines()
    return {name: int(number) for name, number in (line.split("\t") for line in lines)}


def raise_counters(target: Compose, database: str, issued: dict[str, int]) -> None:
    """The next ID of each table becomes higher than ``issued``. Never lower than it was: MySQL would accept that and
    give out IDs again."""
    own = id_counters(target, database)
    if not issued or not issued.keys() <= own.keys():
        raise Failure("the two databases do not have the same tables")
    wanted = {name: number + 1 for name, number in issued.items() if own[name] <= number}
    if wanted:
        target.sql("".join(f"ALTER TABLE `{database}`.`{t}` AUTO_INCREMENT = {n};\n" for t, n in wanted.items()))
    now = id_counters(target, database)
    if any(now[name] < wanted.get(name, number) for name, number in own.items()):
        raise Failure("the database did not accept the ID counters")


def renumber(target: Compose, database: str) -> None:
    """Give every item of a restored volume a revision that no page from before the restore holds.

    A write names the revision that its page read. The package brings the old numbers back, so without this such a
    page could change or delete an item that it has never seen. The step is random, so two restores differ too.
    """
    step = (1 + secrets.randbelow(2**31)) << 20
    table = f"`{database}`.`diecast_models`"  # the name is a plain identifier, checked before
    target.sql(f"UPDATE {table} SET revision = revision + {step}, updated_at = updated_at;\n")  # noqa: S608


def check_constraints(target: Compose, database: str) -> None:
    """Every foreign key of the schema, asked of the data itself."""
    keys = target.sql(
        "SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "  # noqa: S608
        "FROM information_schema.KEY_COLUMN_USAGE "
        f"WHERE TABLE_SCHEMA = '{database}' AND REFERENCED_TABLE_NAME IS NOT NULL;\n"
    ).split("\n")
    queries = []
    for line in filter(None, keys):
        table, column, parent, key = line.split("\t")
        queries.append(
            f"SELECT COUNT(*) FROM `{database}`.`{table}` c LEFT JOIN `{database}`.`{parent}` p "  # noqa: S608
            f"ON p.`{key}` = c.`{column}` WHERE c.`{column}` IS NOT NULL AND p.`{key}` IS NULL;"
        )
    if not queries or set(target.sql("\n".join(queries) + "\n").split()) != {"0"}:
        raise Failure("the restored data breaks a foreign key")


class Tool:
    """What may happen, decided from two facts and nothing else. There is no journal.

    1. Which volume the application uses: DCMS_DB_VOLUME in the settings file, replaced in one step.
    2. Whether a volume may be written: MySQL's persisted read_only, stored in the volume. "Closed" means ON.

    Rules, true after every single step, so that a command can be cut off anywhere and run again:
    - Only the volume that the settings name is ever opened, and it is closed before the settings name another.
    - A restored volume is closed as the last step of its preparation. Only a closed volume can be switched to, so
      an unfinished one never can.
    - A volume is removed only by the restore call that created it, before anything could use it.
    - If the settings, the database container and Docker do not agree on the volume, nothing is started.
    - An ID is given out once in an installation, whichever volume was in use. The ID counters of the volume in use are
      above every ID given out so far; a switch carries them over while nothing can be written, before the settings
      name the other volume. So a page from before the switch never names an entry that was made after it.
    """

    def __init__(self, project: str, env_file: Path, world: Installation, home: Path | None = None):
        if not _PROJECT.fullmatch(project):
            raise Failure("the project name is not a plain Compose project name")
        self.project, self.env_file, self.world = project, env_file.resolve(), world
        self.home = home or ROOT / MAINTENANCE_FOLDER
        self.note = self.home / f"{project}.work"

    @contextlib.contextmanager
    def exclusive(self) -> Iterator[None]:
        """One maintenance command at a time. The system drops the lock when the process ends, however it ends."""
        self.home.mkdir(mode=0o700, exist_ok=True)
        with open(self.home / f"{self.project}.lock", "a+b") as handle:
            try:
                lock_file(handle)
            except OSError:
                raise Failure("another maintenance command is running") from None
            self.remove_work()  # of a command that was killed: with the lock held, no other one is running
            yield

    @contextlib.contextmanager
    def work_folder(self, folder: Path) -> Iterator[Path]:
        """For unpacked copies of the collection, on the disk that the owner chose. Its path is noted while it is still
        empty, so that the next command can remove exactly this folder if nothing here gets the chance to."""
        self.home.mkdir(mode=0o700, exist_ok=True)
        work = folder / f"dcms-work-{secrets.token_hex(8)}"
        work.mkdir(mode=0o700)  # fails if it exists, so only a folder of our own is ever noted
        try:
            self.write_note([*self.noted(), str(work)])  # after folders that could not be removed yet
        except BaseException:
            work.rmdir()
            raise
        try:
            yield work
        finally:
            self.remove_work()

    def noted(self) -> list[str]:
        return json.loads(self.note.read_text(encoding="utf-8")) if self.note.is_file() else []

    def write_note(self, folders: list[str]) -> None:
        """In one step: an interruption leaves the old note or the new one."""
        partial = self.note.with_name(f"{self.note.name}.partial")
        partial.write_text(json.dumps(folders), encoding="utf-8")
        os.replace(partial, self.note)

    def remove_work(self) -> None:
        """Remove the noted folders. One that cannot be removed now stays noted. This never raises for a file problem:
        it must not hide how the command itself ended."""
        try:
            kept = [path for path in self.noted() if _WORK.fullmatch(Path(path).name) and not self.removed(Path(path))]
            if kept:
                self.write_note(kept)
            else:
                self.note.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError) as error:
            print(f"{self.note} cannot be used ({type(error).__name__}); look for folders dcms-work-... next to your "
                  "backups and delete them", file=sys.stderr)  # fmt: skip

    def removed(self, work: Path) -> bool:
        try:
            if work.parent.is_dir():  # else the disk is not connected, and the folder may still be on it
                with contextlib.suppress(FileNotFoundError):
                    shutil.rmtree(work)
                return True
            reason = "its disk or folder is not there"
        except OSError as error:
            reason = type(error).__name__
        print(f"{work} can hold an unpacked copy of the collection and could not be removed ({reason}). "
              "The next command tries again", file=sys.stderr)  # fmt: skip
        return False

    # --- the two facts

    def ours(self, volume: str) -> bool:
        return volume.startswith(f"{self.project}_mysql_")

    def configured(self) -> str:
        return self.world.selected()

    def require_volume(self) -> str:
        """Without this, "up" could put the database on another volume, or on a new and empty one."""
        configured, mounted = self.configured(), self.world.mounted()
        if mounted not in (None, configured):
            raise Failure(f"the database container uses the volume {mounted}, the settings name {configured}. Was it "
                          "started by hand during a switch, or with DCMS_DB_VOLUME set in the shell?\nIf the settings "
                          "are right: docker compose down (never with -v or --volumes), then resume")  # fmt: skip
        if not self.ours(configured):  # switch could not come back to it
            raise Failure(f"the settings name the volume {configured}, which is not one of this installation")
        if configured not in self.world.volumes():
            raise Failure(f"the database volume {configured} does not exist")
        self.require_free(configured)
        return configured

    def require_free(self, volume: str) -> None:
        """Two database servers must never run on one volume. A killed restore can leave its own one running."""
        if users := self.world.users(volume):
            raise Failure(f"{volume} is in use by {', '.join(sorted(users))}; stop that first with docker stop")

    def point_to(self, volume: str) -> None:
        """One line of the settings changes, in one step: the file is the old one or the new one, never a part."""
        lines = self.env_file.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if not re.match(r"\s*(export\s+)?DCMS_DB_VOLUME\s*=", line)]
        partial = self.env_file.with_name(f".env.partial-{self.project}")  # a name that git ignores
        partial.unlink(missing_ok=True)
        write_new(partial, "\n".join([*kept, f"DCMS_DB_VOLUME={volume}"]) + "\n")
        with partial.open("rb+") as handle:
            os.fsync(handle.fileno())
        replace_durably(partial, self.env_file)

    def start(self, volume: str) -> None:
        self.world.start_database()
        if (mounted := self.world.mounted()) != volume:
            raise Failure(f"the database started on {mounted} instead of {volume}; nothing was changed there")

    def close(self) -> str:
        """No writes from here on, not even by an application that is started again. Returns the volume."""
        volume = self.require_volume()
        self.world.stop_app()
        if not self.world.closed(volume):
            self.start(volume)
            self.world.close(True)
        return volume

    def open(self, start_app: bool = True) -> str:
        volume = self.require_volume()
        self.start(volume)
        self.world.close(False)
        if start_app:
            self.world.start_app()
        return volume

    # --- commands

    def database(self) -> str:
        name = read_env(self.env_file).get("DCMS_DB_NAME", "")
        if not _IDENTIFIER.fullmatch(name):
            raise Failure("DCMS_DB_NAME is missing or not a plain name")
        return name

    def backup(self, output: Path) -> Path:
        folder = outside_project(output)
        with self.work_folder(folder) as work:
            return self.save(folder, work)

    def save(self, folder: Path, work: Path) -> Path:
        database = self.database()
        self.start(self.require_volume())
        target = make_backup(self.world.current, database, folder, work)
        print(f"backup written and checked: {target}")
        return target

    def restore(self, package: Path, output: Path) -> str:
        folder, database = outside_project(output), self.database()
        with self.work_folder(folder) as work:
            manifest, dump = open_package(package, work, expected_schema_version())
            if manifest["database"] != database:
                raise Failure("the package is of a database with another name")
            print("package checked")
            current = self.require_volume()
            was_closed, app_was_running = self.world.closed(current), self.world.app_running()
            size = dump.stat().st_size
            # A second dump, to compare; and the new volume: the pictures as bytes, once in the table and once in the
            # binary log, which together are as large as their hexadecimal form.
            require_space((work, size))
            if (free := self.world.free_space(current)) < size * 1.2 + SPARE_BYTES:
                raise Failure(f"not enough space for a new volume where Docker keeps its data: about "
                              f"{readable(size * 1.2 + SPARE_BYTES)} needed, {readable(free)} free")  # fmt: skip
            volume = f"{self.project}_mysql_restore_{secrets.token_hex(4)}"
            if volume in self.world.volumes():
                raise Failure("the volume for the restore already exists")
            try:
                self.close()  # before the safety backup, so that it holds everything
                self.save(folder, work)
                require_space((work, size))  # again: the safety backup took some
                self.world.fill(volume, manifest, dump)
            except BaseException as error:
                # What follows can fail too, and must not hide the reason.
                print(f"the restore failed: {error or type(error).__name__}", file=sys.stderr)
                # The current volume first: the owner can work again even if the clean-up fails.
                if not was_closed:
                    self.open(app_was_running)
                if volume in self.world.volumes():
                    self.world.remove_volume(volume)
                raise
        print(f"restored and checked: {volume}\n"
              f"The application stays stopped and the current data cannot be changed until you decide.\n"
              f"  use the restored data:  python scripts/dcms_backup.py switch {volume} --confirm\n"
              f"  keep the current data:  python scripts/dcms_backup.py resume")  # fmt: skip
        return volume

    def switch(self, target: str, confirmed: bool) -> None:
        current = self.configured()
        if target == current:
            raise Failure(f"the settings name {target} already; use resume")
        if not self.ours(target) or target not in self.world.volumes():
            raise Failure(f"there is no volume {target} of this installation")
        if not self.world.closed(target):
            raise Failure(f"{target} was not finished by a restore, or not left by a switch; it is not used")
        self.world.remove_helper(target)
        self.require_free(target)
        if not confirmed:
            print(f"switch makes the application use {target} instead of {current}. What was entered in {current}\n"
                  "stays in that volume and is not carried over. Add --confirm to do it.")  # fmt: skip
            raise SystemExit(3)
        database = self.database()
        self.close()
        try:
            self.start(current)  # closed before, it can be stopped
            self.world.carry_counters(target, database, self.world.counters(database))
        except Failure as error:
            raise Failure(f"{error}\nThe settings still name {current}. Go on with it: resume") from None
        self.world.remove_containers()
        self.point_to(target)
        back = f"python scripts/dcms_backup.py switch {current} --confirm"
        try:
            self.open()
        except Failure as error:
            raise Failure(
                f"{error}\nThe settings name {target} now. Try again with resume, or go back with\n  {back}"
            ) from None
        print(f"the application uses {target}.\n{current} is kept and cannot be changed. Back to it:\n  {back}\n"
              "Reload every open DCMS page: it still shows the other data.")  # fmt: skip

    def resume(self) -> None:
        print(f"the application uses {self.open()}")

    def status(self) -> None:
        configured, mounted, volumes = self.configured(), self.world.mounted(), self.world.volumes()
        print(f"settings:  {configured}{'' if configured in volumes else ' - DOES NOT EXIST'}")
        print(
            f"container: {mounted or 'none'}{'' if mounted in (None, configured) else ' - DIFFERS FROM THE SETTINGS'}"
        )
        print(f"application: {'running' if self.world.app_running() else 'stopped'}")
        for volume in sorted(name for name in volumes if self.ours(name)):
            closed = self.world.closed(volume)
            if volume == configured:
                word = "in use, closed: run resume or switch" if closed else "in use"
            else:
                word = "kept, can be switched to" if closed else "not finished by a restore; not used by this program"
            print(f"  {volume}: {word}")


def make_backup(source: Compose, database: str, folder: Path, work: Path) -> Path:
    """The package is opened again and checked. ``work`` is on the same disk as ``folder``."""
    try:
        return _make_backup(source, database, folder, work)
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise Failure(f"the disk of {folder} is full. No backup was written; free some space first") from None
        raise


def _make_backup(source: Compose, database: str, folder: Path, work: Path) -> Path:
    estimate = source.dump_size(database)
    # An estimate only refuses what is far too large; the dump itself is stopped exactly at the limit.
    if estimate > 2 * MAX_DUMP_BYTES:
        raise too_large(estimate)
    require_space((folder, min(estimate, MAX_DUMP_BYTES) * (1 + PACKED)))
    now = datetime.datetime.now(datetime.UTC)
    target = folder / f"dcms-backup-{now:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.zip"
    # What cannot be removed here is left to the caller, who removes ``work``: the package may be finished already.
    with tempfile.TemporaryDirectory(prefix="backup-", dir=work, ignore_cleanup_errors=True) as own:
        dump = Path(own, "dump.sql")
        source.dump(database, dump)
        versions = source.sql(
            f"SELECT MAX(version), COUNT(*) = COUNT(applied_at) FROM `{database}`.schema_migrations;\n"  # noqa: S608 - a checked identifier
            "SELECT VERSION();\n"
        ).split()
        if versions[1] != "1":
            raise Failure("a migration of this database did not finish; a backup of it would not be usable")
        manifest = {
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "database": database,
            "schema_version": int(versions[0]),
            "mysql_version": versions[2],
            "files": {"dump.sql": {"size": dump.stat().st_size, "sha256": file_digest(dump)}},
            "rows": rows_in(dump),
        }
        # It gets its name when it is complete and has been read back: whatever happens before leaves no package.
        package, check = Path(own, "package.zip"), Path(own, "check")
        write_package(package, dump, manifest)
        dump.unlink()  # makes room for the copy that is unpacked now
        check.mkdir()
        open_package(package, check, expected_schema_version())
        if target.exists():
            raise Failure(f"{target} already exists")
        os.replace(package, target)
    return target


def replace_durably(source: Path, target: Path) -> None:
    """os.replace that returns when the disk has it. Otherwise a power loss could bring the old settings back after the
    volume that the new ones name has given out IDs."""
    if os.name == "nt":
        import ctypes

        move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        if not move(str(source), str(target), 0x1 | 0x8):  # REPLACE_EXISTING, WRITE_THROUGH
            raise ctypes.WinError(ctypes.get_last_error())
        return
    os.replace(source, target)
    folder = os.open(target.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


def lock_file(handle: IO[bytes]) -> None:
    """An exclusive lock that fails at once if another process holds it."""
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def parse(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--project", default="dcms")
    parser.add_argument("--file", action="append", type=Path, help="compose file (default compose.yaml)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backup").add_argument("--output", type=Path, required=True)
    restore = commands.add_parser("restore")
    restore.add_argument("--input", type=Path, required=True)
    restore.add_argument("--output", type=Path, required=True, help="folder for the safety backup")
    switch = commands.add_parser("switch")
    switch.add_argument("volume")
    switch.add_argument("--confirm", action="store_true")
    commands.add_parser("resume")
    commands.add_parser("status")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse(arguments)
    try:
        installation = Installation(args.project, args.env_file.resolve(), args.file or [ROOT / "compose.yaml"])
        tool = Tool(args.project, args.env_file, installation)
        if args.command == "status":
            tool.status()
            return 0
        with tool.exclusive():
            if args.command == "backup":
                tool.backup(args.output)
            elif args.command == "restore":
                tool.restore(args.input.resolve(), args.output)
            elif args.command == "switch":
                tool.switch(args.volume, args.confirm)
            else:
                tool.resume()
    except (Failure, OSError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
