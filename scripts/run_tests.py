"""Run the DCMS backend tests in a disposable stack with a real MySQL server.

    python scripts/run_tests.py               # everything
    python scripts/run_tests.py -k uow        # extra arguments go to pytest

Each run has its own Compose project, network, volume, port and random secrets.
Cleanup removes only resources that carry this run's label. If ownership is not
certain it stops and reports instead of deleting. Needs Docker and Python only.

Evidence goes to test-evidence/<run id>/ (git-ignored, contains no secrets).
"""

import contextlib
import datetime
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import zipfile
import zlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dcms_backup  # noqa: E402
from init_env import render, write_new  # noqa: E402

HEALTH, LIVE = "/api/v1/system/health", "/api/v1/system/live"
KINDS = {
    "container": ["docker", "ps", "-a", "--format", "{{.Names}}"],
    "network": ["docker", "network", "ls", "--format", "{{.Name}}"],
    "volume": ["docker", "volume", "ls", "--format", "{{.Name}}"],
}
TEST_IMAGES = ["docker", "images", "--filter", "label=dcms.owner=test", "--format", "{{.Repository}}:{{.Tag}}"]


def run(*command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode:
        raise RuntimeError(
            f"{' '.join(command[:6])} ... exited with {result.returncode}\n{(result.stdout + result.stderr)[-3000:]}"
        )
    return result


def inventory() -> dict[str, set[str]]:
    """Names only. Nothing that belongs to anyone else is inspected."""
    return {kind: set(run(*command).stdout.split()) for kind, command in {**KINDS, "image": TEST_IMAGES}.items()}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def lan_address() -> str | None:
    """This computer's own address on the local network. No packet is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError:
            return None
        address = probe.getsockname()[0]
        return None if address.startswith("127.") else address


class Stack:
    def __init__(self, evidence_root: Path):
        self.run_id = secrets.token_hex(4)
        self.project = f"dcms-test-{self.run_id}"
        self.port = free_port()
        self.evidence = evidence_root / self.run_id
        self.evidence.mkdir(parents=True)
        self.evidence.chmod(0o777)  # the container writes here as another user
        self.private = Path(tempfile.mkdtemp(prefix="dcms-test-"))
        self.env_file = self.private / "test.env"
        content = render(self.port, "test")
        write_new(
            self.env_file, content + f"DCMS_TEST_RUN_ID={self.run_id}\nDCMS_EVIDENCE_HOST={self.evidence.as_posix()}\n"
        )
        self.values = dict(line.split("=", 1) for line in content.splitlines())
        self.secrets = [value for name, value in self.values.items() if name.endswith("_PASSWORD")]
        self.checks: dict[str, dict[str, str]] = {}
        # The shell environment outranks --env-file; do not let it leak in.
        for name in [name for name in os.environ if name.startswith(("DCMS_", "COMPOSE_"))]:
            del os.environ[name]

    def compose(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return run(
            "docker",
            "compose",
            "-p",
            self.project,
            "--env-file",
            str(self.env_file),
            "-f",
            "compose.yaml",
            "-f",
            "compose.test.yaml",
            *args,
            check=check,
        )

    def container(self, service: str) -> str:
        return self.compose("ps", "-a", "-q", service).stdout.strip()

    def inspect(self, service: str) -> dict:
        return json.loads(run("docker", "inspect", self.container(service)).stdout)[0]

    def get(self, path: str, address: str = "127.0.0.1", timeout: float = 20) -> int:
        connection = http.client.HTTPConnection(address, self.port, timeout=timeout)
        try:
            connection.request("GET", path, headers={"Host": f"127.0.0.1:{self.port}"})
            return connection.getresponse().status
        finally:
            connection.close()

    def wait_for(self, path: str, status: int, seconds: float = 60) -> None:
        deadline = time.monotonic() + seconds
        seen: object = None
        while time.monotonic() < deadline:
            try:
                seen = self.get(path)
            except OSError as error:
                seen = type(error).__name__
            if seen == status:
                return
            time.sleep(0.3)
        raise AssertionError(f"{path}: expected {status} within {seconds} s, last result {seen}")

    def check(self, cases: str, action: Callable[["Stack"], str | None]) -> bool:
        name = action.__name__.removeprefix("check_")
        try:
            detail, outcome = action(self) or "", "passed"
        except Exception as error:
            line = traceback.extract_tb(error.__traceback__)[-1]
            detail, outcome = f"line {line.lineno}: {line.line} | {type(error).__name__}: {error}"[:600], "failed"
        for case in cases.split():
            self.checks.setdefault(case, {})[f"run_tests.py::{name}"] = outcome
        print(f"  {outcome.upper():6} {name} [{cases}] {detail}", flush=True)
        return outcome == "passed"

    def owned(self) -> dict[str, list[str]]:
        """This run's resources. Raises if the project name matches anything unlabelled."""
        found = {}
        for kind, command in KINDS.items():

            def names(*filters: str, command: list[str] = command) -> set[str]:
                return set(run(*command, *[part for item in filters for part in ("--filter", item)]).stdout.split())

            in_project = names(f"label=com.docker.compose.project={self.project}")
            labelled = names("label=dcms.owner=test", f"label=dcms.run_id={self.run_id}")
            if in_project != labelled:
                raise RuntimeError(
                    f"ownership of {kind} {sorted(in_project ^ labelled)} is unclear; nothing was removed"
                )
            found[kind] = sorted(labelled)
        return found

    def remove(self, restores: bool = True) -> None:
        """restores=False: nothing was restored in this stack, so nothing is looked for by its name."""
        for path in (ROOT / ".dcms-maintenance").glob(f"{self.project}.*"):
            path.unlink()
        self.owned()
        restored = restore_volumes(self) if restores else []  # compose does not know them, and may be using one
        self.compose("--profile", "tests", "down", "--volumes", "--timeout", "10")
        for name in restored:
            remove_restore(name)
        # After a drill that stopped on a restored volume, compose did not see the original one.
        if restores:
            run("docker", "volume", "rm", f"{self.project}_mysql_data", check=False)
        for image in (f"dcms-app:test-{self.run_id}", f"dcms-tests:test-{self.run_id}"):
            run("docker", "image", "rm", image, check=False)
        shutil.rmtree(self.private)


# --- checks that need the host's point of view


def check_gate_until_migrated(stack: Stack) -> str:
    stack.wait_for(LIVE, 200)
    started = stack.inspect("app")["State"]["StartedAt"]
    assert stack.get(HEALTH) == 503
    assert stack.get("/api/v1/models") == 503 and stack.get("/api/v1/countries") == 503
    for expected in (4, 0):
        output = stack.compose("run", "--rm", "migrate").stdout
        result = json.loads(output.strip().splitlines()[-1])
        assert (result["event"], result["applied"]) == ("schema_up_to_date", expected), output
    stack.wait_for(HEALTH, 200, 10)
    assert stack.get("/api/v1/models") == 200
    assert stack.inspect("app")["State"]["StartedAt"] == started
    return "503 before the migration, 200 after it without a restart; second run changes nothing"


def check_only_app_and_db_run(stack: Stack) -> str:
    services = set(stack.compose("ps", "--services", "--status", "running").stdout.split())
    assert services == {"app", "db"}, services
    assert stack.inspect("app")["State"]["Health"]["Status"] == "healthy"
    return "app, db"


def check_published_ports(stack: Stack) -> str:
    assert not [ports for ports in stack.inspect("db")["NetworkSettings"]["Ports"].values() if ports]
    app = [entry for ports in stack.inspect("app")["NetworkSettings"]["Ports"].values() for entry in ports or []]
    assert app == [{"HostIp": "127.0.0.1", "HostPort": str(stack.port)}], app
    return "app on 127.0.0.1 only, db none"


def check_not_reachable_from_the_network(stack: Stack) -> str:
    address = lan_address()
    assert address, "this computer has no network address to test with"
    try:
        with socket.create_connection((address, stack.port), timeout=3):
            raise AssertionError("the port answered on the network address")
    except OSError:
        return "refused on the LAN address"


def check_networks(stack: Stack) -> str:
    networks = {
        name.removeprefix(f"{stack.project}_"): json.loads(run("docker", "network", "inspect", name).stdout)[0]
        for name in stack.owned()["network"]
    }
    assert set(networks) == {"edge", "data"}
    assert networks["data"]["Internal"] is True and networks["edge"]["Internal"] is False
    assert list(stack.inspect("db")["NetworkSettings"]["Networks"]) == [f"{stack.project}_data"]
    return "db on the internal network only"


def check_container_hardening(stack: Stack) -> str:
    details = stack.inspect("app")
    host = details["HostConfig"]
    assert host["ReadonlyRootfs"] and host["CapDrop"] == ["ALL"] and not host["Privileged"]
    assert "no-new-privileges:true" in host["SecurityOpt"]
    identity = stack.compose(
        "exec", "-T", "app", "sh", "-c", "id -u; touch /srv/x 2>&1; cat /proc/1/status | grep CapEff"
    ).stdout
    assert identity.startswith("10001\n") and "Read-only" in identity and "0000000000000000" in identity, identity
    names = {entry.partition("=")[0] for entry in details["Config"]["Env"]}
    unexpected = {name for name in names if name.startswith(("DCMS_DB_MIGRATOR", "DCMS_DB_ROOT", "MYSQL"))}
    assert not unexpected, unexpected
    return "uid 10001, read-only, no capabilities, no migration or root secret"


def check_single_worker(stack: Stack) -> str:
    script = (
        "import glob;print(sum(open(p,'rb').read().split(b'\\0')[1:3]==[b'-m',b'app'] "
        "for p in glob.glob('/proc/[0-9]*/cmdline')))"
    )
    count = stack.compose("exec", "-T", "app", "python", "-c", script).stdout.strip()
    assert count == "1", count
    return "one process"


def check_fresh_volume(stack: Stack) -> str:
    mounts = [(mount["Type"], mount.get("Name")) for mount in stack.inspect("db")["Mounts"]]
    assert ("volume", f"{stack.project}_mysql_data") in mounts and len(mounts) == 3, mounts
    # Besides tmpfs the app holds only the rebuildable reference cache (V1.1).
    kept = [
        (m["Type"], m.get("Name"), m["Destination"]) for m in stack.inspect("app")["Mounts"] if m["Type"] != "tmpfs"
    ]
    assert kept == [("volume", f"{stack.project}_reference_cache", "/var/lib/dcms-reference")], kept
    return f"{stack.project}_mysql_data"


def check_resolved_configuration(_: Stack) -> str:
    env = {
        "DCMS_DB_NAME": "dcms",
        "DCMS_DB_APP_USER": "a",
        "DCMS_DB_APP_PASSWORD": "x",
        "DCMS_DB_MIGRATOR_USER": "m",
        "DCMS_DB_MIGRATOR_PASSWORD": "x",
        "DCMS_DB_ROOT_PASSWORD": "x",
    }
    result = subprocess.run(
        ["docker", "compose", "--env-file", os.devnull, "-f", "compose.yaml", "config", "--format", "json"],
        cwd=ROOT,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=True,
    )
    config = json.loads(result.stdout)
    assert (config["name"], set(config["services"])) == ("dcms", {"app", "db"})
    assert config["volumes"]["mysql_data"]["name"] == "dcms_mysql_data"
    assert [port["host_ip"] for port in config["services"]["app"]["ports"]] == ["127.0.0.1"]
    assert "ports" not in config["services"]["db"]
    text = result.stdout.replace(json.dumps(str(ROOT))[1:-1], "")  # the folder itself has the legacy name
    found = [
        word for word in ("0.0.0.0", "smart-inventory", "smart_inventory", "redis", "nginx", "kube") if word in text
    ]
    assert not found, found
    return "dcms: app + db, no legacy names"


def check_generated_secrets(stack: Stack) -> str:
    other = dict(line.split("=", 1) for line in render(stack.port, "test").splitlines() if "=" in line)
    fresh = [other[name] for name in other if name.endswith("_PASSWORD")]
    assert len(set(stack.secrets + fresh)) == 6 and min(map(len, stack.secrets + fresh)) >= 32
    content = stack.env_file.read_bytes()
    with contextlib.suppress(FileExistsError):
        write_new(stack.env_file, "overwritten")
    assert stack.env_file.read_bytes() == content, "an existing file was overwritten"
    return "three different random secrets per run, existing file kept"


def check_invalid_configuration_stops_the_app(stack: Stack) -> str:
    result = stack.compose(
        "run", "--rm", "--no-deps", "-e", "DCMS_DB_APP_PASSWORD=CHANGE_ME", "-e", "DCMS_DB_HOST=", "app", check=False
    )
    assert result.returncode == 78, result.returncode
    assert "DCMS_DB_APP_PASSWORD" in result.stdout and "DCMS_DB_HOST" in result.stdout
    assert "CHANGE_ME" not in result.stdout and "Traceback" not in result.stdout + result.stderr
    return "exit code 78, names only"


def api(stack: Stack, method: str, path: str, body: dict | None = None, port: int | None = None) -> tuple[int, bytes]:
    host = f"127.0.0.1:{port or stack.port}"
    connection = http.client.HTTPConnection(host, timeout=30)
    headers = {"Host": host, "Origin": f"http://{host}", "Content-Type": "application/json"}
    try:
        connection.request(method, f"/api/v1{path}", body=None if body is None else json.dumps(body), headers=headers)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def add(stack: Stack, path: str, **body: object) -> dict:
    status, raw = api(stack, "POST", path, body)
    assert status == 201, (status, raw)
    return json.loads(raw)


def stored(stack: Stack) -> list[dict]:
    """The whole collection as the export sees it, without the time of the export."""
    status, raw = api(stack, "GET", "/exports?format=json&sort=model_name&direction=asc")
    assert status == 200, (status, raw)
    return json.loads(raw)["items"]


def numbers(stack: Stack) -> list[dict]:
    """The overview with its distributions, the tuning brands, each of which its own filter must find."""

    def ask(path: str) -> dict:
        status, raw = api(stack, "GET", path)
        assert status == 200, (status, raw)
        return json.loads(raw)

    tuners = ask("/tuners")
    for entry in tuners["items"]:  # B03-R01: a listed brand that its own filter does not find
        found = ask(f"/models?tuner={urllib.parse.quote(entry['name'])}")["pagination"]["total_items"]
        assert found == entry["model_count"], (entry, found)
    return [ask("/overview?include_distributions=true"), tuners]


def picture(shade: int, side: int = 300) -> bytes:
    """A PNG with a pattern of its own. This program has no image library."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + bytes((x * y + shade) % 256 for x in range(side * 3)) for y in range(side))
    head = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)
    parts = chunk(b"IHDR", head), chunk(b"IDAT", zlib.compress(rows)), chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + b"".join(parts)


def pictures(stack: Stack) -> dict[str, str]:
    """The digest of each cover by item, after reading each one over HTTP."""
    status, answer = api(stack, "GET", "/models?page_size=100")
    assert status == 200, (status, answer)
    found = {item["id"]: item["cover"]["digest"] for item in json.loads(answer)["items"] if item["cover"]}
    for item, digest in found.items():
        status, content = api(stack, "GET", f"/models/{item}/cover?v={digest}")
        assert (status, hashlib.sha256(content).hexdigest()) == (200, digest), item
    return found


# Runs the program and ends the process, without any clean-up, when the named method has returned for the n-th time.
# "name:n:first:last" counts only the calls with this first and last argument.
KILL_AFTER = """
import os, sys
sys.path.insert(0, "scripts")
import dcms_backup
path, left, *only = sys.argv.pop(1).split(":")
owner, name = path.split(".")
left = int(left)
owner = getattr(dcms_backup, owner)
real = getattr(owner, name)
def cut(self, *args, **options):
    global left
    result = real(self, *args, **options)
    left -= not only or [args[0], args[-1]] == only
    if not left:
        os._exit(9)
    return result
setattr(owner, name, cut)
sys.exit(dcms_backup.main(sys.argv[1:]))
"""


# The program with a small limit, instead of a dump of more than 12 GiB.
LIMITED = """
import sys
sys.path.insert(0, "scripts")
import dcms_backup
dcms_backup.MAX_DUMP_BYTES = int(sys.argv.pop(1))
sys.exit(dcms_backup.main(sys.argv[1:]))
"""


def tool_command(stack: Stack, *args: str, kill_after: str | None = None, limit: int | None = None) -> list[str]:
    program = ["scripts/dcms_backup.py"] if kill_after is None else ["-c", KILL_AFTER, kill_after]
    if limit is not None:
        program = ["-c", LIMITED, str(limit)]
    files = ["--file", "compose.yaml", "--file", "compose.test.yaml"]
    return [sys.executable, *program, "--env-file", str(stack.env_file), "--project", stack.project, *files, *args]


def tool(stack: Stack, *args: str, expect: int = 0, kill_after: str | None = None, limit: int | None = None) -> str:
    """The backup program, pointed at this run's stack and nothing else."""
    result = run(*tool_command(stack, *args, kill_after=kill_after, limit=limit), check=False)
    expect = 9 if kill_after else expect
    output = result.stdout + result.stderr
    assert result.returncode == expect, f"{args[0]} exited with {result.returncode}: {output[-1500:]}"
    assert not [secret for secret in stack.secrets if secret in output], "a password appears in the output"
    return output


def restore_volumes(stack: Stack) -> list[str]:
    names = run(*KINDS["volume"]).stdout.split()
    return sorted(name for name in names if name.startswith(f"{stack.project}_mysql_restore_"))


def remove_restore(volume: str) -> None:
    """What a killed restore leaves. Its containers and networks carry the ID that ends the volume's name."""
    label = f"label=dcms.restore_id={volume[-8:]}"
    for kind, remove in (("container", ["rm", "-f"]), ("network", ["network", "rm"])):
        for name in run(*KINDS[kind], "--filter", label).stdout.split():
            run("docker", *remove, name, check=False)
    run("docker", "volume", "rm", volume, check=False)


def repackaged(source: Path, target: Path, change: Callable[[bytes], bytes], **facts: object) -> None:
    """A package with another dump and matching checksums: what only loading it can find out."""
    with zipfile.ZipFile(source) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        old = archive.read("dump.sql")
    dump = change(old)
    assert dump != old, "nothing was changed"
    manifest |= facts
    work = target.with_suffix(".sql")
    work.write_bytes(dump)
    manifest["files"]["dump.sql"] = {"size": len(dump), "sha256": hashlib.sha256(dump).hexdigest()}
    manifest["rows"] = dcms_backup.rows_in(work)
    dcms_backup.write_package(target, work, manifest)
    work.unlink()


def check_backup(stack: Stack) -> str:
    brand = add(stack, "/car-brands", name="合成ブランド", origin_country_id=None)["id"]
    maker = add(stack, "/manufacturers", name="Synthetic 'maker'")["id"]
    tag = add(stack, "/tags", name="drill;tag")["id"]
    for number in range(3):
        add(
            stack,
            "/models",
            car_brand_id=brand,
            model_manufacturer_id=maker,
            model_name=f"drill {number}",
            product_code=f"00{number}",
            tuner=(" HKS ", "hks", None)[number],
            tag_ids=[tag],
            collection={"owned_quantity": number, "notes": "line one\nline two -- ; \\! sh"},
        )
        if number:
            path = f"/models/{json.loads(api(stack, 'GET', f'/models?q=drill+{number}')[1])['items'][0]['id']}/cover"
            status, answer = raw(stack, "PUT", f"{path}?expected_revision=1", picture(number), "image/png")
            assert status == 200, (status, answer)
    stack.pictures_at_backup = pictures(stack)
    assert len(stack.pictures_at_backup) == 2
    folder = stack.private / "backups"
    # Neither a dump above the limit nor a program that is killed leaves something that looks like a package.
    assert "uncompressed dump" in tool(stack, "backup", "--output", str(folder), expect=1, limit=5000)
    assert not list(folder.iterdir())
    tool(stack, "backup", "--output", str(folder), kill_after="Compose.dump:1")
    assert not list(folder.glob("*.zip"))
    output = tool(stack, "backup", "--output", str(folder))
    (package,) = folder.glob("dcms-backup-*.zip")
    with zipfile.ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        everything = b"".join(archive.read(name) for name in archive.namelist())
    assert sorted(manifest["files"]) == ["dump.sql"] and manifest["mysql_version"].startswith("8.4")
    # The tests before this one leave their own synthetic items behind.
    assert manifest["schema_version"] == 4 and manifest["rows"]["model_covers"] == 2
    assert manifest["rows"]["diecast_models"] == len(stored(stack))
    assert not [secret for secret in stack.secrets if secret.encode() in everything]
    env = stack.env_file.read_bytes()
    stack.env_file.write_bytes(env + b"\nDCMS_DB_VOLUME=dcms-test-absent\n")
    try:
        assert "volume" in tool(stack, "backup", "--output", str(folder), expect=1)
    finally:
        stack.env_file.write_bytes(env)
    assert "dcms-test-absent" not in run(*KINDS["volume"]).stdout and stack.get(HEALTH) == 200
    refused = tool(stack, "backup", "--output", str(ROOT / "backups"), expect=1)
    assert "outside the project" in refused and "written and checked" in output
    stack.package, stack.at_backup, stack.numbers_at_backup = package, stored(stack), numbers(stack)
    assert {"name": "HKS", "model_count": 2} in stack.numbers_at_backup[1]["items"]
    return f"{sum(manifest['rows'].values())} rows, no password inside"


def raw(stack: Stack, method: str, path: str, body: bytes, content_type: str) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", stack.port, timeout=60)
    host = f"127.0.0.1:{stack.port}"
    headers = {"Host": host, "Origin": f"http://{host}", "Content-Type": content_type}
    try:
        connection.request(method, f"/api/v1{path}", body=body, headers=headers)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def import_into(stack: Stack, filename: str, data: bytes) -> None:
    """Upload, create or confirm every name, and commit every row."""
    boundary = secrets.token_hex(16)
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n")  # fmt: skip
    body = head.encode() + data + f"\r\n--{boundary}--\r\n".encode()
    status, answer = raw(stack, "POST", "/imports/sessions", body, f"multipart/form-data; boundary={boundary}")
    assert status == 201, (status, answer)
    path = f"/imports/sessions/{json.loads(answer)['session_id']}"
    options: dict = {}
    for _ in range(2):
        status, answer = api(stack, "POST", f"{path}/preview", options)
        assert status == 200, (status, answer)
        found = json.loads(answer)
        for kind, entries in found["classifications"].items():
            if options.get(kind):
                continue
            origins = {row["values"]["car_brand"]: row["values"].get("origin_country_code") for row in found["rows"]}
            chosen = []
            for entry in entries:
                if entry["status"] == "suggested":
                    chosen.append({"name": entry["name"], "id": entry["id"]})
                    continue
                choice = {"name": entry["name"], "create": True}
                if kind == "brands":
                    choice["origin_country_code"] = origins.get(entry["name"])
                chosen.append(choice)
            options[kind] = chosen
    rows = [row["row"] for row in found["rows"] if row["status"] == "new"]
    assert len(rows) == len(found["rows"]), [row["reasons"] for row in found["rows"] if row["status"] != "new"][:3]
    status, answer = api(stack, "POST", f"{path}/commit", {"token": found["token"], "rows": rows})
    assert status == 200, (status, answer)


def portable(stack: Stack) -> list[str]:
    items = stored(stack)
    return sorted(json.dumps({**item, "tags": sorted(item["tags"])}, sort_keys=True) for item in items)


def check_cross_database(stack: Stack) -> str:
    """CSV and XLSX of one installation, imported into another one with its own database."""
    japan = json.loads(api(stack, "GET", "/countries")[1])["items"]
    japan = next(country["id"] for country in japan if country["code"] == "JP")
    add(
        stack,
        "/models",
        car_brand_id=add(stack, "/car-brands", name="豊田", origin_country_id=japan)["id"],
        model_manufacturer_id=add(stack, "/manufacturers", name="'quoted maker")["id"],
        model_name="=1+1; 豆腐",
        product_code="007",
        market_country_id=japan,
        scale_denominator=64,
        tag_ids=[add(stack, "/tags", name="a;b")["id"], add(stack, "/tags", name="c\\d")["id"]],
        collection={"owned_quantity": 2, "notes": "@note\n  second line"},
    )
    expected = portable(stack)

    def round_trip(file_format: str) -> None:
        status, data = api(stack, "GET", f"/exports?format={file_format}")
        assert status == 200
        other = Stack(ROOT / "test-evidence")
        try:
            other.compose("up", "-d", "--wait", "--wait-timeout", "180", "db")
            other.compose("run", "--rm", "migrate")
            other.compose("up", "-d", "--wait", "--wait-timeout", "120", "app")
            assert other.project != stack.project and portable(other) == []
            import_into(other, f"export.{file_format}", data)
            assert portable(other) == expected, f"{file_format}: the two databases differ"
            # An import handles a whole collection; none of it, and no password, belongs in the log.
            lines = other.compose("logs", "--no-log-prefix", "app").stdout.splitlines()
            log = json.dumps([json.loads(line) for line in lines if line], ensure_ascii=False)
            assert "/imports/sessions" in log
            assert not [text for text in ("豆腐", "豊田", "quoted maker", "@note", *other.secrets) if text in log]
        finally:
            other.remove()
            shutil.rmtree(other.evidence, ignore_errors=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(round_trip, ("csv", "xlsx")))
    return f"{len(expected)} items equal in a second database, from CSV and from XLSX"


def check_restore_failures_leave_the_original(stack: Stack) -> str:
    folder, before = stack.private / "backups", stored(stack)
    env = stack.env_file.read_bytes()
    damaged = stack.private / "damaged.zip"
    content = bytearray(stack.package.read_bytes())
    content[len(content) // 2] ^= 0xFF
    damaged.write_bytes(content)
    tool(stack, "restore", "--input", str(damaged), "--output", str(folder), expect=1)

    bad_sql, escape = stack.private / "bad-sql.zip", stack.private / "escape.zip"
    repackaged(stack.package, bad_sql, lambda dump: dump.replace(b"INSERT INTO `tags`", b"INSERT INTO `absent`"))
    # A dump may not run a program or create an account, even with valid checksums.
    repackaged(stack.package, escape, lambda dump: b"CREATE USER 'intruder'@'%' IDENTIFIED BY 'x';\n" + dump)
    for package in (bad_sql, escape):
        output = tool(stack, "restore", "--input", str(package), "--output", str(folder), expect=1)
        assert "loading the dump failed" in output, output
        stack.wait_for(HEALTH, 200, 60)

    # One bit of a picture is different, and all checksums of the package fit to it.
    def other_picture(dump: bytes) -> bytes:
        at = dump.index(b"FFD8FF", dump.index(b"INSERT INTO `model_covers`")) + 200
        return dump[:at] + (b"0" if dump[at : at + 1] != b"0" else b"1") + dump[at + 1 :]

    changed = stack.private / "other-picture.zip"
    repackaged(stack.package, changed, other_picture)
    output = tool(stack, "restore", "--input", str(changed), "--output", str(folder), expect=1)
    assert "loaded and compared" in output and "restore failed" in output, output
    stack.wait_for(HEALTH, 200, 60)
    assert stored(stack) == before and stack.env_file.read_bytes() == env and not restore_volumes(stack)
    assert pictures(stack) == stack.pictures_at_backup

    # The package is within the limit; the safety backup of the current data, which has more by now, is not.
    add(stack, "/tags", name="writable again")
    with zipfile.ZipFile(stack.package) as archive:
        size = archive.getinfo("dump.sql").file_size
    packages, before = sorted(folder.iterdir()), stored(stack)
    restore = ("restore", "--input", str(stack.package), "--output", str(folder))
    output = tool(stack, *restore, expect=1, limit=size)
    assert "package checked" in output and "uncompressed dump" in output, output
    assert sorted(folder.iterdir()) == packages and not restore_volumes(stack)
    tool(stack, "resume")
    assert stored(stack) == before and pictures(stack) == stack.pictures_at_backup
    add(stack, "/tags", name="writable once more")
    return "damaged package, broken SQL, a privileged statement, a changed picture: refused, everything unchanged"


def check_package_from_before_the_covers(stack: Stack) -> str:
    """What the program of schema 2 wrote: no table for covers, no last vehicle year, and two migrations. Then a
    volume of that time."""

    def older(dump: bytes) -> bytes:
        start = dump.index(b"-- Table structure for table `model_covers`")
        end = dump.index(b"-- Table structure for table", start + 10)
        dump = dump[:start] + dump[end:]
        # The column of version 4 is the last one of its table: its definition, its check and the last value of rows.
        dump, lines = re.subn(rb"(?m)^.*`vehicle_year_end`.*\n", b"", dump)
        assert lines == 2, lines
        dump = re.sub(rb",(\r?\n\) ENGINE)", rb"\1", dump)
        items = dump.count(b"INSERT INTO `diecast_models` VALUES (")
        dump, cut = re.subn(rb"(?m)^(INSERT INTO `diecast_models` VALUES \(.*),NULL\);(\r?)$", rb"\1);\2", dump)
        assert 0 < cut == items, (cut, items)
        for version in (3, 4):
            row = dump.index(b"INSERT INTO `schema_migrations` VALUES (%d," % version)
            dump = dump[:row] + dump[dump.index(b"\n", row) + 1 :]
        return dump

    folder, package = stack.private / "backups", stack.private / "schema-2.zip"
    repackaged(stack.package, package, older, schema_version=2)
    # The volume in use becomes one of schema 2 as well, as if it had been left by a switch before the upgrade.
    current, original = stored(stack), f"{stack.project}_mysql_data"
    sql = (
        "ALTER TABLE diecast_models DROP CONSTRAINT ck_diecast_models_vehicle_year_end, DROP COLUMN vehicle_year_end; "
        "DROP TABLE model_covers; DELETE FROM schema_migrations WHERE version IN (3, 4);"
    )
    command = f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot dcms -e "{sql}"'
    stack.compose("exec", "-T", "db", "sh", "-c", command)
    stack.wait_for(HEALTH, 503, 20)
    tool(stack, "restore", "--input", str(package), "--output", str(folder))
    (restored,) = restore_volumes(stack)
    tool(stack, "switch", restored, "--confirm")
    assert stored(stack) == stack.at_backup and pictures(stack) == {}
    item = json.loads(api(stack, "GET", "/models")[1])["items"][0]
    path = f"/models/{item['id']}/cover?expected_revision={item['revision']}"
    assert raw(stack, "PUT", path, picture(9), "image/png")[0] == 200 and len(pictures(stack)) == 1

    # The steps of docs/OPERATIONS.md for the old volume: switch says that the application does not start; migrate; resume.
    assert "with resume" in tool(stack, "switch", original, "--confirm", expect=1)
    output = stack.compose("run", "--rm", "migrate").stdout
    assert json.loads(output.strip().splitlines()[-1])["applied"] == 2, output
    tool(stack, "resume")
    assert stored(stack) == current and pictures(stack) == {} and stack.get(HEALTH) == 200
    return "package and volume of schema 2 brought to schema 4, no covers, and take one"


def check_changes_after_the_backup(stack: Stack) -> None:
    add(
        stack,
        "/models",
        car_brand_id=add(stack, "/car-brands", name="later")["id"],
        model_manufacturer_id=add(stack, "/manufacturers", name="later")["id"],
        model_name="added after the backup",
    )


def check_restore_killed_while_loading(stack: Stack) -> str:
    """The program is killed at an arbitrary moment, with its second database running."""
    check_changes_after_the_backup(stack)
    before, env = stored(stack), stack.env_file.read_bytes()
    restore = ("restore", "--input", str(stack.package), "--output", str(stack.private / "backups"))
    process = subprocess.Popen(
        tool_command(stack, *restore), cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    deadline = time.monotonic() + 120
    while (
        not (found := restore_volumes(stack))
        or not run("docker", "ps", "-q", "--filter", f"label=dcms.restore_id={found[0][-8:]}").stdout.strip()
    ):
        assert process.poll() is None and time.monotonic() < deadline, "the restore did not get to its second database"
        time.sleep(0.2)
    process.kill()
    process.communicate()
    (unfinished,) = found
    assert stack.env_file.read_bytes() == env and "not finished" in tool(stack, "status")
    folder = stack.private / "backups"
    assert [path for path in folder.glob("dcms-work-*/*") if path.name == "dump.sql"], "expected the unpacked package"
    assert "not finished" in tool(stack, "switch", unfinished, "--confirm", expect=1)
    assert not list(folder.glob("dcms-work-*")), "the next command left the unpacked package of the killed one"
    tool(stack, "resume")
    assert stored(stack) == before
    add(stack, "/tags", name="writable after the kill")
    remove_restore(unfinished)

    # Killed when the application of the new database is ready. It has a port, and must not accept a write.
    tool(stack, *restore, kill_after="Compose.run:1:up:app")
    (unfinished,) = restore_volumes(stack)
    (container,) = run("docker", "ps", "-q", "--filter", f"label=dcms.restore_id={unfinished[-8:]}",
                       "--filter", "label=dcms.component=app").stdout.split()  # fmt: skip
    port = int(run("docker", "port", container, "8000").stdout.rsplit(":", 1)[1])
    assert api(stack, "GET", "/tags", port=port)[0] == 200
    assert api(stack, "POST", "/tags", {"name": "would be lost"}, port=port)[0] == 503
    tool(stack, "resume")
    remove_restore(unfinished)

    # Killed when the new volume is finished, but its own database still runs on it.
    tool(stack, *restore, kill_after="Compose.close:2")
    (finished,) = restore_volumes(stack)
    assert "in use by" in tool(stack, "switch", finished, "--confirm", expect=1)
    tool(stack, "resume")
    assert stack.env_file.read_bytes() == env
    add(stack, "/tags", name="writable after the second kill")
    remove_restore(finished)

    # A second server on the same volume, started by hand under the same project.
    stack.compose("stop")
    stray = f"{stack.project}-stray"
    stack.compose("run", "-d", "--no-deps", "--name", stray, "db")
    try:
        assert f"in use by {stray}" in tool(stack, "resume", expect=1)
    finally:
        run("docker", "stop", stray)
        run("docker", "rm", stray)
    tool(stack, "resume")
    return "unfinished or still used volume refused, resume gives the unchanged data back"


def merge_drill(stack: Stack, tags: list[str], names: tuple[str, str] = ("drill 1", "drill 2")) -> tuple[str, dict]:
    """A previewed merge of two items, by default two that were there at the backup: the path and the body that commits
    it."""
    items = {item["model_name"]: item for item in json.loads(api(stack, "GET", "/models")[1])["items"]}
    source, target = (items[name] for name in names)
    chosen = {
        "target_id": target["id"],
        "collection": {"owned_quantity": 3, "preorder_quantity": 0, "is_wishlist": False, "notes": None},
        "tag_ids": tags,
    }
    path = f"/models/{source['id']}/merge"
    status, answer = api(stack, "POST", f"{path}/preview", chosen)
    assert status == 200, (status, answer)
    revisions = {"expected_revision": source["revision"], "target_expected_revision": target["revision"]}
    return path, {**chosen, **revisions, "confirm": True, "confirmation": json.loads(answer)["confirmation"]}


def check_restore_switch_and_back(stack: Stack) -> str:
    # Two confirmations from before the restore. The first names a tag that the restored database does not have.
    (kept_tag,) = [tag["id"] for tag in json.loads(api(stack, "GET", "/tags")[1])["items"]]
    late_tag = add(stack, "/tags", name="added after the backup")["id"]
    old_merges = [merge_drill(stack, [kept_tag, late_tag]), merge_drill(stack, [kept_tag])]
    # An item that the package holds and nothing changes afterwards: a page that shows it now is still open later.
    status, answer = api(stack, "GET", f"/models/{old_merges[0][1]['target_id']}")
    assert status == 200, answer
    open_page = json.loads(answer)

    def old_merges_are_refused() -> None:
        before = stored(stack), pictures(stack)
        for path, body in old_merges:
            status, answer = api(stack, "POST", path, body)
            # A restored volume has other revisions, which are compared before the confirmation.
            code = json.loads(answer)["error"]["code"]
            assert status == 409 and code in ("CONFIRMATION_MISMATCH", "STALE_DATA_VERSION"), answer
        assert (stored(stack), pictures(stack)) == before

    # No item of the restored database gets the ID of this one, which has a cover.
    (item,) = json.loads(api(stack, "GET", "/models?q=added+after")[1])["items"]
    path = f"/models/{item['id']}/cover"
    late_cover = raw(stack, "PUT", f"{path}?expected_revision={item['revision']}", picture(77), "image/png")
    late_cover = f"{path}?v={json.loads(late_cover[1])['cover']['digest']}"
    assert api(stack, "GET", late_cover)[0] == 200
    later_pictures = pictures(stack)
    folder, later = stack.private / "backups", stored(stack)
    settings = stack.env_file.read_text(encoding="utf-8")
    original, packages = f"{stack.project}_mysql_data", len(list(folder.glob("*.zip")))
    output = tool(stack, "restore", "--input", str(stack.package), "--output", str(folder))
    (restored,) = restore_volumes(stack)
    assert len(list(folder.glob("*.zip"))) == packages + 1, "no safety backup"
    assert '"identity_mismatches": 0' in output and f"switch {restored} --confirm" in output, output
    assert "app" not in set(stack.compose("ps", "--services", "--status", "running").stdout.split())
    assert "--confirm" in tool(stack, "switch", restored, expect=3)
    assert stack.env_file.read_text(encoding="utf-8") == settings

    # Closed for every account but root, also after a restart of the database.
    stack.compose("restart", "db")
    stack.compose("up", "-d", "--wait", "--wait-timeout", "120", "app")
    assert api(stack, "POST", "/tags", {"name": "too late"})[0] == 503 and stored(stack) == later
    login = 'MYSQL_PWD="$DCMS_DB_MIGRATOR_PASSWORD" mysql -h127.0.0.1 -u"$DCMS_DB_MIGRATOR_USER" dcms'
    write = f'{login} -e "CREATE TABLE x (y INT)"'
    refused = stack.compose("exec", "-T", "db", "sh", "-c", write, check=False)
    assert refused.returncode and "1290" in refused.stderr, refused.stderr

    def uses(volume: str) -> None:
        assert volume in {mount.get("Name") for mount in stack.inspect("db")["Mounts"]}
        expected = [line for line in settings.splitlines() if not line.startswith("DCMS_DB_VOLUME=")]
        assert stack.env_file.read_text(encoding="utf-8").splitlines() == [*expected, f"DCMS_DB_VOLUME={volume}"]

    # Killed while the ID counters are carried over, by the second database that this needs. The original goes on.
    tool(stack, "switch", restored, "--confirm", kill_after="Compose.run:2:up:db")
    tool(stack, "resume")
    uses_before = {mount.get("Name") for mount in stack.inspect("db")["Mounts"]}
    assert original in uses_before and stack.env_file.read_text(encoding="utf-8") == settings
    later_tag = add(stack, "/tags", name="added after the killed switch")["id"]

    # Killed with the containers gone, then with the settings changed; each time the same command goes on.
    tool(stack, "switch", restored, "--confirm", kill_after="Installation.remove_containers:1")
    assert stack.env_file.read_text(encoding="utf-8") == settings and not stack.container("db")
    # Someone starts the old database by hand just before the settings change. The message says what to do.
    stack.compose("up", "-d", "--wait", "--wait-timeout", "120", "db")
    stack.env_file.write_text(f"{settings}DCMS_DB_VOLUME = {restored}\n", encoding="utf-8", newline="\n")
    assert "docker compose down" in tool(stack, "resume", expect=1)
    stack.compose("down")
    assert f"{restored}: in use, closed" in tool(stack, "status")
    stack.env_file.write_text(settings, encoding="utf-8", newline="\n")

    tool(stack, "switch", restored, "--confirm", kill_after="Tool.point_to:1")
    tool(stack, "resume")
    uses(restored)
    assert stored(stack) == stack.at_backup and numbers(stack) == stack.numbers_at_backup
    assert pictures(stack) == stack.pictures_at_backup and api(stack, "GET", late_cover)[0] == 404
    # The open page holds the revision that the package holds too. Its write must not reach the restored data.
    change = {"expected_revision": open_page["revision"], "model_name": "from a page that was left open"}
    status, answer = api(stack, "PATCH", f"/models/{open_page['id']}", change)
    assert (status, json.loads(answer)["error"]["code"]) == (409, "STALE_DATA_VERSION"), answer
    assert stored(stack) == stack.at_backup
    names = json.loads(api(stack, "GET", "/car-brands")[1]), json.loads(api(stack, "GET", "/manufacturers")[1])
    fields = dict(
        zip(("car_brand_id", "model_manufacturer_id"), (found["items"][0]["id"] for found in names), strict=True)
    )
    assert int(add(stack, "/models", model_name="another item", **fields)["id"]) > int(item["id"])
    assert api(stack, "GET", late_cover)[0] == 404
    new_tag = add(stack, "/tags", name="written on the restored database")["id"]
    assert new_tag > later_tag > late_tag, "a tag ID was given out twice"
    old_merges_are_refused()
    old_merges.append(merge_drill(stack, [kept_tag]))
    path, body = merge_drill(stack, [kept_tag, new_tag])
    assert api(stack, "POST", path, body)[0] == 200

    # Back, killed with the original database started but still closed. Two starts before are for closing the other one
    # and for reading its ID counters.
    tool(stack, "switch", original, "--confirm", kill_after="Installation.start_database:3")
    tool(stack, "resume")
    uses(original)
    assert stored(stack) == later and pictures(stack) == later_pictures
    old_merges_are_refused()  # also the one that the restored database confirmed
    add(stack, "/tags", name="original is writable")

    # The application cannot start: its port is taken. The message names the way back, and both volumes are whole.
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        busy = f"DCMS_HOST_PORT={taken.getsockname()[1]}"
        usual = stack.env_file.read_text(encoding="utf-8")
        stack.env_file.write_text(usual.replace(f"DCMS_HOST_PORT={stack.port}", busy), encoding="utf-8", newline="\n")
        assert f"switch {original} --confirm" in tool(stack, "switch", restored, "--confirm", expect=1)
    changed = stack.env_file.read_text(encoding="utf-8")
    stack.env_file.write_text(changed.replace(busy, f"DCMS_HOST_PORT={stack.port}"), encoding="utf-8", newline="\n")
    tool(stack, "resume")
    tags = [tag["name"] for tag in json.loads(api(stack, "GET", "/tags")[1])["items"]]
    assert "written on the restored database" in tags and "original is writable" not in tags
    tool(stack, "switch", original, "--confirm")
    uses(original)
    assert stored(stack) == later and restore_volumes(stack) == [restored]
    assert "kept, can be switched to" in tool(stack, "status")
    assert not list(stack.private.glob(".env.partial*"))
    return "switched and back through three kills and a failed start; both volumes keep their own data"


def check_open_pages_reach_no_other_item(stack: Stack) -> str:
    """Pages stay open across restores and switches, there and back. What they send may not reach an item, a tag or a
    merge that they did not show, also when the new item has the same name and the same revision."""
    folder, original = stack.private / "backups", f"{stack.project}_mysql_data"

    def of_the_package(path: str) -> int:
        # The drill before this one leaves entries named "later" that the package does not hold.
        entries = json.loads(api(stack, "GET", path)[1])["items"]
        return next(entry["id"] for entry in entries if entry["name"] != "later")

    fields = {
        "car_brand_id": of_the_package("/car-brands"),
        "model_manufacturer_id": of_the_package("/manufacturers"),
    }
    given: dict[str, list[int]] = {"/models": [], "/tags": []}
    refused, pages, merges = 0, [], []

    def everything() -> tuple:
        tags = json.loads(api(stack, "GET", "/tags")[1])["items"]
        items = json.loads(api(stack, "GET", "/models?page_size=100")[1])["items"]
        return stored(stack), numbers(stack), pictures(stack), tags, items

    def new(path: str, **body: object) -> dict:
        entry = add(stack, path, **body)
        assert int(entry["id"]) not in given[path], f"{path}: the ID {entry['id']} was given out twice"
        given[path].append(int(entry["id"]))
        return entry

    def new_item(name: str) -> dict:
        return new("/models", model_name=name, collection={"owned_quantity": 5}, **fields)

    def page(name: str) -> dict:
        found = json.loads(api(stack, "GET", "/models?page_size=100")[1])["items"]
        (entry,) = [item for item in found if item["model_name"] == name]
        return json.loads(api(stack, "GET", f"/models/{entry['id']}")[1])

    def delete(item: dict) -> int:
        return api(stack, "DELETE", f"/models/{item['id']}?expected_revision={item['revision']}&confirm=true")[0]

    def open_pages_are_refused() -> None:
        nonlocal refused
        before = everything()
        for item in pages:
            path, seen = f"/models/{item['id']}", {"expected_revision": item["revision"]}
            answers = [
                api(stack, "PATCH", path, {**seen, "model_name": "from an open page"}),
                api(stack, "PATCH", f"{path}/quantities", {**seen, "owned_quantity": 99}),
                api(stack, "POST", f"{path}/purchase", {**seen, "quantity": 1}),
                raw(stack, "PUT", f"{path}/cover?expected_revision={item['revision']}", picture(3), "image/png"),
                (delete(item), b""),
            ]
            assert {status for status, _ in answers} <= {404, 409}, (item["model_name"], answers)
            refused += len(answers)
        for path, body in merges:
            status, answer = api(stack, "POST", path, body)
            assert status in (404, 409), answer
            refused += 1
        assert everything() == before, "an open page changed something"

    def restored_volume() -> str:
        known = set(restore_volumes(stack))
        tool(stack, "restore", "--input", str(stack.package), "--output", str(folder))
        (volume,) = set(restore_volumes(stack)) - known
        return volume

    # After the backup: one item stays, one with the highest ID is deleted again. Only the counter knows that one.
    new_item("late")
    new_item("late and deleted")
    late_tag = new("/tags", name="late")
    pages += [page(name) for name in ("drill 0", "drill 1", "late", "late and deleted")]
    merges += [merge_drill(stack, [], names) for names in (("late", "drill 2"), ("drill 1", "late"))]
    assert delete(pages[-1]) == 204
    later, still_open = everything(), pages[0]

    first = restored_volume()
    stack.compose("restart", "db")  # MySQL then shows the last ID instead of the next one
    tool(stack, "switch", first, "--confirm")
    assert (stored(stack), pictures(stack)) == (stack.at_backup, stack.pictures_at_backup)
    new_item("late")
    new_item("late and deleted")
    tag = new("/tags", name="another tag")
    age = urllib.parse.quote(late_tag["updated_at"])
    old_tag = f"/tags/{late_tag['id']}?expected_updated_at={age}&expected_model_count=0&confirm=true"
    assert api(stack, "DELETE", old_tag)[0] == 404
    assert api(stack, "GET", f"/tags/{tag['id']}")[0] == 200
    open_pages_are_refused()

    # Ordinary work on the restored data. Its pages stay open too.
    item = page("late and deleted")
    change = {"expected_revision": item["revision"], "color": "red"}
    status, answer = api(stack, "PATCH", f"/models/{item['id']}", change)
    assert status == 200 and json.loads(answer)["color"] == "red", answer
    assert delete(item) == 409 and delete(json.loads(answer)) == 204
    of_the_first = [page("late"), page("drill 0"), page("drill 1"), json.loads(answer)]
    of_the_first_merges = [merge_drill(stack, [], ("late", "drill 2"))]

    # Back to the original: its own data, and none of the IDs that the restored one gave out.
    tool(stack, "switch", original, "--confirm")
    assert everything() == later
    for number in range(3):
        new_item(f"on the original {number}")
    pages, merges, of_the_original = of_the_first, of_the_first_merges, (pages, merges)
    open_pages_are_refused()
    # The original did not change for this page, so it is not stale here.
    change = {"expected_revision": still_open["revision"], "color": "blue"}
    assert api(stack, "PATCH", f"/models/{still_open['id']}", change)[0] == 200

    # A second restore, and someone who keeps adding tags until and after the application goes away.
    second, done, answers = restored_volume(), threading.Event(), []

    def keep_adding() -> None:
        while not done.is_set():
            with contextlib.suppress(OSError, http.client.HTTPException):
                status, answer = api(stack, "POST", "/tags", {"name": f"busy {len(answers)} {secrets.token_hex(4)}"})
                if status == 201:
                    answers.append(json.loads(answer)["id"])
            time.sleep(0.01)

    tool(stack, "resume")
    writer = threading.Thread(target=keep_adding)
    writer.start()
    try:
        time.sleep(1)
        assert answers, "nothing was written before the switch"
        tool(stack, "switch", second, "--confirm")
        time.sleep(1)
    finally:
        done.set()
        writer.join()
    given["/tags"] += answers
    assert len(set(given["/tags"])) == len(given["/tags"]), "a tag ID was given out twice"
    in_second = {tag["id"] for tag in json.loads(api(stack, "GET", "/tags")[1])["items"]} & set(answers)
    assert 0 < len(in_second) < len(answers), "the writer did not reach both databases"
    assert stored(stack) == stack.at_backup
    new_item("late")
    pages, merges = [*pages, *of_the_original[0]], [*merges, *of_the_original[1]]
    open_pages_are_refused()

    # The last possible ID of a table. After it nothing is added, here and after a switch, and nothing is replaced.
    last = 2**32 - 1
    command = f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot dcms -e "ALTER TABLE tags AUTO_INCREMENT={last};"'
    stack.compose("exec", "-T", "db", "sh", "-c", command)
    assert new("/tags", name="the last one")["id"] == last
    tool(stack, "switch", original, "--confirm")
    before = everything()
    assert api(stack, "POST", "/tags", {"name": "one too many"})[0] >= 400 and everything() == before
    new_item("items have their own counter")
    return f"{refused} requests of open pages refused in three databases, {len(answers)} tags added during a switch"


def check_database_outage(stack: Stack) -> str:
    restarts = stack.inspect("app")["RestartCount"]
    stack.compose("stop", "--timeout", "30", "db")
    try:
        stack.wait_for(HEALTH, 503, 20)
        assert stack.get(LIVE) == 200
    finally:
        stack.compose("start", "db")
    started = time.monotonic()
    stack.wait_for(HEALTH, 200, 60)
    state = stack.inspect("app")
    assert state["RestartCount"] == restarts and state["State"]["Running"]
    return f"503 while down, live stays 200, ready again after {time.monotonic() - started:.1f} s without a restart"


def check_graceful_shutdown(stack: Stack) -> str:
    def sessions() -> int:
        # Root works over the container's local socket only; the password stays in its environment.
        sql = "SELECT COUNT(*) FROM information_schema.processlist WHERE user = 'dcms_app'"
        command = f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -N -e "{sql}"'
        return int(stack.compose("exec", "-T", "db", "sh", "-c", command).stdout.strip())

    assert sessions() >= 1, "expected a pooled connection before the shutdown"
    started = time.monotonic()
    stack.compose("stop", "app")
    seconds = time.monotonic() - started
    state = stack.inspect("app")["State"]
    logs = stack.compose("logs", "--no-log-prefix", "app").stdout
    assert seconds < 20 and state["ExitCode"] in (0, 143) and not state["OOMKilled"], (seconds, state["ExitCode"])
    assert '"event": "stopped"' in logs
    assert sessions() == 0
    return f"{seconds:.1f} s, exit code {state['ExitCode']}, no database session left"


def check_logs_are_structured_and_clean(stack: Stack) -> str:
    lines = stack.compose("logs", "--no-log-prefix", "app").stdout.splitlines()
    entries = [json.loads(line) for line in lines if line]
    assert {"started", "request", "stopped"} <= {entry["event"] for entry in entries}
    text = "\n".join(lines) + stack.compose("logs", "db").stdout
    assert not [secret for secret in stack.secrets if secret in text], "a secret appears in the logs"
    assert "Traceback" not in "\n".join(lines) and "evil.example" not in "\n".join(lines)
    return f"{len(entries)} JSON lines"


BEFORE_STOP = [
    ("TC-ARC-001 TC-ARC-003", check_only_app_and_db_run),
    ("TC-ARC-004 TC-SEC-008", check_published_ports),
    ("TC-SEC-007", check_not_reachable_from_the_network),
    ("TC-ARC-004", check_networks),
    ("TC-SUP-M201-021 TC-SEC-023", check_container_hardening),
    ("TC-SUP-M201-022", check_single_worker),
    ("TC-ARC-012 TC-ARC-013", check_fresh_volume),
    ("TC-ARC-003 TC-ARC-013 TC-SUP-M201-024", check_resolved_configuration),
    ("TC-SEC-006", check_generated_secrets),
    ("TC-SEC-006 TC-SUP-M201-012", check_invalid_configuration_stops_the_app),
    ("TC-ARC-009", check_database_outage),
    ("TC-ARC-010", check_graceful_shutdown),
    ("TC-ARC-011 TC-SEC-020", check_logs_are_structured_and_clean),
]

# Each list runs in a stack of its own, at the same time as the others. They share nothing.
SEPARATE = [
    [("TC-BAK-001 TC-SEC-020", check_backup), ("TC-EXP-013 TC-EXP-014 TC-ARC-011 TC-SEC-020", check_cross_database)],
    [
        ("TC-BAK-001 TC-BAK-003 TC-BAK-004 TC-BAK-005 AC-01-22 AC-01-16", check_backup),
        (
            "TC-BAK-006 TC-BAK-014 TC-SEC-019 TC-SEC-023 AC-01-12 AC-01-22 AC-01-23",
            check_restore_failures_leave_the_original,
        ),
        ("AC-01-13 AC-01-14 TC-DB-008", check_package_from_before_the_covers),
    ],
    [
        ("TC-BAK-001", check_backup),
        ("TC-BAK-014 TC-BAK-016", check_restore_killed_while_loading),
        ("TC-BAK-013 TC-BAK-015 AC-03-16", check_open_pages_reach_no_other_item),
    ],
    [
        ("TC-BAK-001", check_backup),
        ("TC-BAK-014", check_changes_after_the_backup),
        (
            "TC-BAK-010 TC-BAK-011 TC-BAK-012 TC-BAK-013 TC-BAK-015 TC-BAK-016 AC-03-16 AC-01-12 AC-01-15",
            check_restore_switch_and_back,
        ),
    ],
]


def run_separately(checks: list) -> tuple[dict[str, dict[str, str]], str]:
    """The results and what went wrong outside of them. Removes its stack."""
    stack, problem = Stack(ROOT / "test-evidence"), ""
    try:
        stack.compose("up", "-d", "--wait", "--wait-timeout", "180", "db")
        stack.compose("run", "--rm", "migrate")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "120", "app")
        for cases, action in checks:
            stack.check(cases, action)
    except Exception as error:
        problem = f"{type(error).__name__}: {error}"
    finally:
        try:
            stack.remove()
            shutil.rmtree(stack.evidence, ignore_errors=True)
        except Exception as error:
            problem += f" clean-up of {stack.project}: {error}"
    return stack.checks, problem


TEST_SCRIPT = r"""
part() {  # part <name> <pytest arguments>
  name=$1; shift
  DCMS_TEST_PART=$name COVERAGE_FILE=/tmp/.coverage.$name \
    coverage run -m pytest -q --junitxml=/evidence/junit-$name.xml "$@" > /tmp/$name.txt 2>&1
}
lint() { ruff check --no-cache . && ruff format --no-cache --check -q .; }
migrations=tests/backend/integration/test_migrations.py
if [ $# -gt 0 ]; then
  lint; lint=$?; part selected "$@"; first=$?; second=0
else
  # These two parts share nothing: migration tests create databases of their own.
  { lint > /tmp/lint.txt 2>&1; echo $? > /tmp/lint; part isolated tests/backend/unit $migrations; } & isolated=$!
  part shared tests/backend/integration --ignore=$migrations; second=$?
  wait $isolated; first=$?; lint=$(cat /tmp/lint); cat /tmp/lint.txt
fi
cd /tmp; cat selected.txt isolated.txt shared.txt 2>/dev/null
export COVERAGE_FILE=/tmp/.coverage
coverage combine -q --rcfile=/src/pyproject.toml /tmp/.coverage.*
cd /src; coverage json -q -o /evidence/coverage.json; coverage report > /evidence/coverage.txt
echo "lint=$lint pytest=$first,$second"; exit $((lint || first || second))
"""


def pytest_command(arguments: list[str]) -> list[str]:
    return ["--profile", "tests", "run", "--rm", "--no-deps", "tests", "sh", "-c", TEST_SCRIPT, "pytest", *arguments]


def main() -> int:
    started = datetime.datetime.now(datetime.UTC)
    before = inventory()
    stack = Stack(ROOT / "test-evidence")
    print(f"run {stack.run_id}: project {stack.project}, port {stack.port}", flush=True)
    pytest_exit, cleanup = -1, "not attempted"
    try:
        stack.compose("--profile", "tests", "build")
        stack.compose("up", "-d", "app")  # returns when the database is healthy; the schema is still missing
        if not stack.check("TC-ARC-014 TC-DB-004", check_gate_until_migrated):
            raise RuntimeError("the application is not usable, so the tests were not started")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "60", "app")
        tests = stack.compose(*pytest_command(sys.argv[1:]), check=False)
        pytest_exit = tests.returncode
        (stack.evidence / "pytest.txt").write_text(tests.stdout + tests.stderr, encoding="utf-8")
        print(tests.stdout[-6000:], flush=True)
        # Not at the same time as the tests: six database servers on one disk make those much slower.
        with ThreadPoolExecutor(len(SEPARATE)) as pool:
            others = [pool.submit(run_separately, checks) for checks in SEPARATE]
            for cases, action in BEFORE_STOP:
                stack.check(cases, action)
        for other in others:
            results, problem = other.result()
            for case, found in results.items():
                known = stack.checks.setdefault(case, {})
                # The same check can run in two stacks: one failure is a failure.
                known.update({name: result for name, result in found.items() if known.get(name) != "failed"})
            if problem:
                raise RuntimeError(f"a separate stack failed: {problem}")
    except Exception as error:
        print(f"ERROR {error}", file=sys.stderr)
        print(stack.compose("logs", "--tail", "40", check=False).stdout, file=sys.stderr)
    finally:
        try:
            stack.remove()
            after = inventory()
            changed = {kind: sorted(before[kind] ^ after[kind]) for kind in before if before[kind] != after[kind]}
            cleanup = f"unexpected difference {changed}" if changed else "all other resources unchanged"
        except Exception as error:
            cleanup = f"FAILED: {error}"
    clean = cleanup.startswith("all")
    stack.checks["TC-SEC-024"] = {"run_tests.py::cleanup": "passed" if clean else "failed"}
    print(f"cleanup: {cleanup}")
    failed = [case for case, results in stack.checks.items() if "failed" in results.values()]
    complete = len(stack.checks) > 1
    report = {
        "run_id": stack.run_id,
        "started": started.isoformat(timespec="seconds"),
        "finished": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "commit": run("git", "rev-parse", "HEAD").stdout.strip(),
        "uncommitted_files": len(run("git", "status", "--porcelain", "-uall").stdout.splitlines()),
        "docker": run("docker", "version", "--format", "{{.Server.Version}}").stdout.strip(),
        "pytest_exit_code": pytest_exit,
        "cleanup": cleanup,
    }
    (stack.evidence / "run.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (stack.evidence / "cases-host.json").write_text(
        json.dumps(stack.checks, indent=1, sort_keys=True), encoding="utf-8"
    )
    ok = pytest_exit == 0 and complete and not failed
    print(f"{'PASSED' if ok else 'FAILED'} - evidence in {stack.evidence}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
