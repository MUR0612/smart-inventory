"""Run every Batch 1 check against one exact working tree and keep the raw results.

    python scripts/verify_batch.py

Records the baseline commit and a SHA-256 of every file Git would deliver before and
after the checks; a tree that changed in between fails the run. The generated
documents (docs/TEST_EVIDENCE.md, docs/reviews/) are outside the fingerprint.
Results go to test-evidence/verify-<id>/ (git-ignored, contains no secrets).
"""

import datetime
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import budget

ROOT = Path(__file__).resolve().parent.parent
GENERATED = ("docs/TEST_EVIDENCE.md", "docs/reviews/")
# File types that can carry a collection, and the only places where one may be.
DATA_TYPES = re.compile(r"\.(sql|csv|tsv|xlsx?|xls[mb]|ods|db|sqlite3?|dump|bak|zip|gz|7z|tar|rar)$", re.I)
SYNTHETIC = re.compile(
    r"db/migrations/\d{3}_\w+\.sql|tests/upgrade/legacy_(compose|k8s)\.sql|tests/fixtures/synthetic_.+"
)
THRESHOLDS = {
    "backend overall": ("", 85),
    "services": ("services/", 95),
    "identity": ("services/identity.py", 100),
    "import and export": ("services/exchange/", 90),
}


def git(*arguments: str) -> list[str]:
    output = subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout
    return [part for part in output.decode("utf-8").split("\0") if part]


def manifest() -> dict[str, str]:
    names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() if (ROOT / name).is_file() else "DELETED"
        for name in sorted(set(names))
        if not name.startswith(GENERATED)
    }


def fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha256("".join(f"{digest}  {name}\n" for name, digest in files.items()).encode()).hexdigest()


def bash() -> str:
    """On Windows the first 'bash' on PATH may be WSL; the scripts need the one that ships with Git."""
    if os.name != "nt":
        return shutil.which("bash") or "bash"
    git_exe = Path(shutil.which("git") or "git").resolve()
    return str(next(p / "bin" / "bash.exe" for p in git_exe.parents if (p / "bin" / "bash.exe").is_file()))


def unpinned(folder: Path) -> tuple[list[str], list[str]]:
    """The direct dependencies, and what is wrong with how any of them is fixed."""
    direct, problems = [], []
    for source in sorted(folder.glob("*.in")):
        lock = (folder / f"{source.stem}.lock.txt").read_text(encoding="utf-8")
        locked = dict(re.findall(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+) \\\n\s+--hash=sha256:", lock, re.M))
        locked = {name.lower(): version for name, version in locked.items()}
        for line in source.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", "-c ")):
                continue
            found = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)", line)
            if not found:
                problems.append(f"{source.name}: not an exact version: {line}")
                continue
            direct.append(line)
            if locked.get(found[1].lower()) != found[2]:
                problems.append(f"{source.name}: {line} is not locked with a hash")
    return direct, problems


def unpinned_frontend(folder: Path) -> tuple[list[str], list[str]]:
    """The same for npm: exact versions, and a lock file in which every package has a hash and one known source."""
    package = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((folder / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    wanted = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
    problems = [f"{name}: not an exact version: {v}" for name, v in wanted.items() if not re.fullmatch(r"\d[\w.-]*", v)]
    for path, entry in lock.items():
        source = entry.get("resolved", "").startswith("https://registry.npmjs.org/")
        if path and not (source and entry.get("integrity", "").startswith("sha512-")):
            problems.append(f"{path}: no hash or an unknown source")
    return [f"{name}@{version}" for name, version in wanted.items()], problems


def now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


def main() -> int:
    try:
        print(budget.take("l3"))  # one full verification of the current authorization
    except budget.Refused as refusal:
        print(f"BUDGET REFUSED: {refusal}", file=sys.stderr)
        return 2
    run_id = secrets.token_hex(4)
    out = ROOT / "test-evidence" / f"verify-{run_id}"
    out.mkdir(parents=True)
    before = manifest()
    (out / "manifest.sha256").write_text("".join(f"{d}  {n}\n" for n, d in before.items()), encoding="utf-8")
    report: dict = {
        "run_id": run_id,
        "started": now(),
        "head": git("rev-parse", "HEAD")[0].strip(),
        "branch": git("branch", "--show-current")[0].strip(),
        "fingerprint": fingerprint(before),
        "files": len(before),
        "excluded_from_fingerprint": list(GENERATED),
        "changed_files": git("status", "--porcelain", "-uall", "-z"),
        "environment": {
            "os": platform.platform(),
            "host_python": platform.python_version(),
            "docker": subprocess.run(
                ["docker", "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True, check=True
            ).stdout.strip(),
        },
        "steps": {},
    }

    def step(name: str, command: list[str], expected: int = 0, env: dict[str, str] | None = None) -> str:
        print(f"== {name}", flush=True)
        started = now()
        result = subprocess.run(
            command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}
        )
        text = result.stdout.decode("utf-8", errors="replace")
        (out / f"{name}.txt").write_text(text, encoding="utf-8")
        report["steps"][name] = {
            "command": " ".join(["bash" if Path(command[0]).stem == "bash" else command[0], *command[1:]]),
            "environment_override": env or {},
            "started": started,
            "finished": now(),
            "exit_code": result.returncode,
            "expected_exit_code": expected,
            "passed": result.returncode == expected,
        }
        print(f"   exit {result.returncode} (expected {expected})", flush=True)
        return text

    def check(name: str, problems: list[str], detail: object) -> None:
        report["steps"][name] = {"passed": not problems, "problems": problems, "detail": detail}
        print(f"== {name}: {problems if problems else 'ok'}", flush=True)

    image = f"dcms-cleaninstall:{run_id}"
    labels = ["--label", "dcms.owner=test", "--label", f"dcms.run_id={run_id}"]
    step("clean-install", ["docker", "build", "--no-cache", "--progress=plain", "--target", "test", *labels,
                           "-t", image, "."])  # fmt: skip
    subprocess.run(["docker", "image", "rm", image], capture_output=True)
    tests = step("tests", [sys.executable, "scripts/run_tests.py"])
    npm = [shutil.which("npm") or "npm", "--prefix", "frontend"]
    step("frontend-install", [*npm, "ci", "--ignore-scripts"])
    for name in ("lint", "typecheck", "test", "build", "api:check"):
        step(f"frontend-{name.replace(':', '-')}", [*npm, "run", name])
    step("frontend-audit", [*npm, "audit"])
    step("frontend-browser", [sys.executable, "scripts/run_frontend_tests.py"])
    step("repo-protection", [bash(), "scripts/check-repo-protection.sh"])
    step("secret-scan", [bash(), "scripts/secret-scan.sh"])
    step("secret-scan-history", [bash(), "scripts/secret-scan.sh", "--history"])
    # A scanner that cannot run must not look like a finding or a success.
    step("secret-scan-unavailable", [bash(), "scripts/secret-scan.sh"], 3, {"DOCKER_HOST": "tcp://127.0.0.1:1"})
    step("dependency-audit", [sys.executable, "scripts/audit_deps.py", str(out / "dependencies.json")])

    data = [name for name in before if DATA_TYPES.search(name)]
    check("data-files", [f"unexpected data file {n}" for n in data if not SYNTHETIC.fullmatch(n)], data)

    # GOVERNANCE 2: no per-package approval, but every version is exact and every locked file has a hash.
    direct, problems = unpinned(ROOT / "backend" / "requirements")
    check("pinned-dependencies", problems, direct)
    direct, problems = unpinned_frontend(ROOT / "frontend")
    check("pinned-dependencies-frontend", problems, direct)

    found = re.search(r"evidence in (.+?)\s*$", tests, re.M)
    if found:
        run_dir = Path(found[1])
        report["test_run"] = run_dir.name
        files = json.loads((run_dir / "coverage.json").read_text(encoding="utf-8"))["files"]
        coverage, problems = {}, []
        for label, (part, minimum) in THRESHOLDS.items():
            chosen = [f["summary"] for n, f in files.items() if part in n.replace("\\", "/")]
            covered = sum(s["covered_lines"] + s["covered_branches"] for s in chosen)
            total = sum(s["num_statements"] + s["num_branches"] for s in chosen)
            percent = 100 * covered / total
            coverage[label] = {"percent": round(percent, 1), "minimum": minimum}
            if percent < minimum:
                problems.append(f"{label} {percent:.1f} < {minimum}")
        check("coverage-thresholds", problems, coverage)
    else:
        check("coverage-thresholds", ["no test run found"], {})

    after = manifest()
    changed = sorted(n for n in before.keys() | after.keys() if before.get(n) != after.get(n))
    check("tree-unchanged", [f"changed during the run: {n}" for n in changed], fingerprint(after))
    report["finished"] = now()
    report["passed"] = all(entry["passed"] for entry in report["steps"].values())
    (out / "evidence.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{'PASSED' if report['passed'] else 'FAILED'} - tree {report['fingerprint']} - evidence in {out}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
