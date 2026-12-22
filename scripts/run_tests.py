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
import http.client
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from init_env import render, write_new  # noqa: E402

HEALTH, LIVE = "/api/v1/system/health", "/api/v1/system/live"
KINDS = {
    "container": ["docker", "ps", "-a", "--format", "{{.Names}}"],
    "network": ["docker", "network", "ls", "--format", "{{.Name}}"],
    "volume": ["docker", "volume", "ls", "--format", "{{.Name}}"],
}


def run(*command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode:
        raise RuntimeError(
            f"{' '.join(command[:6])} ... exited with {result.returncode}\n{(result.stdout + result.stderr)[-3000:]}"
        )
    return result


def inventory() -> dict[str, set[str]]:
    """Names only. Nothing that belongs to anyone else is inspected."""
    return {kind: set(run(*command).stdout.split()) for kind, command in KINDS.items()}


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

    def remove(self) -> None:
        self.owned()
        self.compose("--profile", "tests", "down", "--volumes", "--timeout", "10")
        for image in (f"dcms-app:test-{self.run_id}", f"dcms-tests:test-{self.run_id}"):
            run("docker", "image", "rm", image, check=False)
        shutil.rmtree(self.private)


# --- checks that need the host's point of view


def check_gate_until_migrated(stack: Stack) -> str:
    stack.wait_for(LIVE, 200)
    started = stack.inspect("app")["State"]["StartedAt"]
    assert stack.get(HEALTH) == 503
    assert stack.get("/api/v1/models") == 503 and stack.get("/api/v1/countries") == 503
    for expected in (2, 0):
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
    assert all(mount["Type"] == "tmpfs" for mount in stack.inspect("app")["Mounts"])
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
        for cases, action in BEFORE_STOP:
            stack.check(cases, action)
    except Exception as error:
        print(f"ERROR {error}", file=sys.stderr)
        print(stack.compose("logs", "--tail", "40", check=False).stdout, file=sys.stderr)
    finally:
        try:
            stack.remove()
            after = inventory()
            changed = {kind: sorted(before[kind] ^ after[kind]) for kind in KINDS if before[kind] != after[kind]}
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
