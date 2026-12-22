"""Licences and published advisories of the locked Python packages.

    python scripts/audit_deps.py [report.json]

Sends only public package names and versions to api.osv.dev and pypi.org.
"No advisory found" means that this source lists none on this day. It does not
show that a package has no vulnerability. Container images and their operating
system packages are not covered.
"""

import datetime
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REQUIREMENTS = Path(__file__).resolve().parent.parent / "backend" / "requirements"
OSV, PYPI = "https://api.osv.dev/v1", "https://pypi.org/pypi"
# A version with a published advisory: if the source cannot report it, its silence means nothing.
CONTROL = ("pymysql", "1.1.0")
# Cited in runtime.in as the reason for the PyMySQL floor.
CITED = "GHSA-m75w-33c4-7v8q"


def fetch(url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"User-Agent": "dependency-audit", "Content-Type": "application/json"}
    request = urllib.request.Request(url, data, headers)  # noqa: S310 - fixed https addresses
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https addresses
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def advisories(name: str, version: str) -> list[str]:
    status, body = fetch(f"{OSV}/query", {"package": {"name": name, "ecosystem": "PyPI"}, "version": version})
    if status != 200:
        raise RuntimeError(f"OSV answered {status} for {name}")
    return sorted(entry["id"] for entry in body.get("vulns", []))


def metadata(name: str, version: str) -> dict:
    status, body = fetch(f"{PYPI}/{name}/{version}/json")
    if status != 200:
        raise RuntimeError(f"PyPI answered {status} for {name} {version}")
    info = body["info"]
    classifiers = [c.rpartition(" :: ")[2] for c in info.get("classifiers", []) if c.startswith("License ::")]
    declared = info.get("license_expression") or ", ".join(classifiers) or (info.get("license") or "")[:60]
    return {"licence": declared or "NOT DECLARED", "yanked": bool(info.get("yanked"))}


def locked(lock: str) -> list[tuple[str, str]]:
    return re.findall(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)", (REQUIREMENTS / lock).read_text(encoding="utf-8"), re.M)


def main() -> int:
    report: dict = {"checked_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")}
    report["sources"] = {"advisories": OSV, "licences": PYPI}
    try:
        report["control"] = {"package": "==".join(CONTROL), "advisories": advisories(*CONTROL)}
        report["cited_advisory"] = {"id": CITED, "osv_status": fetch(f"{OSV}/vulns/{CITED}")[0]}
        report["packages"] = [
            {"set": lock.split(".")[0], "name": name, "version": version, **metadata(name, version),
             "advisories": advisories(name, version)}
            for lock in ("runtime.lock.txt", "dev.lock.txt")
            for name, version in locked(lock)
        ]  # fmt: skip
    except (OSError, RuntimeError) as error:
        report["error"] = f"source unavailable: {error}"
    text = json.dumps(report, indent=1)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text, encoding="utf-8")
    print(text)
    if "error" in report or not report["control"]["advisories"]:
        return 2
    return 1 if any(entry["advisories"] or entry["yanked"] for entry in report["packages"]) else 0


if __name__ == "__main__":
    sys.exit(main())
