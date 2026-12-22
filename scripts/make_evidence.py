"""Write docs/TEST_EVIDENCE.md from the raw results of one verify_batch.py run.

    python scripts/make_evidence.py test-evidence/verify-<id>

A planned case is PASS only if checks linked to it ran and passed. A case with no
linked check stays NOT RUN. PARTIAL below lists what a check does not yet cover;
such a case is PARTIAL at best.
"""

import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCUMENT = ROOT / "docs" / "TEST_EVIDENCE.md"
# Cases that a verify_batch.py step shows, not a pytest marker or a host check.
STEP_CASES = {
    "TC-SEC-001": ["secret-scan"],
    "TC-SEC-002": ["secret-scan-history"],
    "TC-SEC-003": ["repo-protection"],
    "TC-SEC-004": ["repo-protection"],
    "TC-SEC-005": ["data-files"],
    "TC-ARC-006": ["clean-install"],
    "TC-ARC-015": ["dependency-audit"],
    "TC-GATE-003": ["pinned-dependencies"],
    "TC-GATE-004": ["adr-ranges"],
    "TC-GATE-005": ["coverage-thresholds"],
}
PARTIAL = {
    "TC-SEC-005": "only Git-delivered files by type and path, plus SQL read; other repo and static paths not checked",
    "TC-ARC-006": "backend lockfiles only; there is no frontend lockfile yet",
    "TC-ARC-015": "Python packages only; container images, their OS packages and frontend tooling not reviewed",
    "TC-GATE-003": "exact versions and hashes checked by script; architecture review is the reviewer's",
    "TC-GATE-004": "ADR links in the BATCH1 and BATCH2 traceability documents by the implementer; later batches open",
    "TC-BAK-002": "on Linux only the package checks ran, in a container; no end-to-end run of the program",
    "TC-GATE-005": "thresholds checked; the implementer's critical lists still name unverified paths",
    "TC-ARC-007": "import rules automated; Codex reports an architecture check in DCMS-B1-IR-01, re-review open",
}
# Notes of an earlier batch whose missing part has been built since.
CLOSED = ("TC-CRUD-011", "TC-CAT-009", "TC-SEC-015", "TC-CON-006", "TC-CON-007")
SUPPLEMENT = re.compile(r"^\| (TC-SUP-\S+) \| (.*?) \|", re.M)
ROW = re.compile(r"^\| (TC-[A-Z0-9]+-\d{3}) \| (.*?) \| NOT RUN \|$", re.M)


def old_partial_notes(text: str) -> dict[str, str]:
    rows = re.findall(r"^\| (TC-[A-Z0-9]+-\d{3}) \| [^|]* \| PARTIAL \| [^|]* \| (.*?) \|$", text, re.M)
    return dict(rows)


def expand(ranges: str, planned: dict[str, str]) -> list[str]:
    cases = []
    for prefix, first, last in re.findall(r"TC-([A-Z0-9]+)-(\d{3})(?:\s*[\u2013-]\s*(\d{3}))?", ranges):
        cases += [f"TC-{prefix}-{n:03}" for n in range(int(first), int(last or first) + 1)]
    return [case for case in cases if case in planned]


def main() -> int:
    verify = Path(sys.argv[1]).resolve()
    evidence = json.loads((verify / "evidence.json").read_text(encoding="utf-8"))
    run = ROOT / "test-evidence" / evidence["test_run"]
    plan = (ROOT / "docs" / "TEST_PLAN.md").read_text(encoding="utf-8")
    previous = DOCUMENT.read_text(encoding="utf-8")
    planned = dict(ROW.findall(plan))
    supplements = dict(SUPPLEMENT.findall(previous))
    partial = {**{c: n for c, n in old_partial_notes(previous).items() if c not in CLOSED}, **PARTIAL}

    checks: dict[str, dict[str, str]] = defaultdict(dict)
    for path in run.glob("cases-*.json"):
        for case, results in json.loads(path.read_text(encoding="utf-8")).items():
            checks[case].update(results)
    for case, steps in STEP_CASES.items():
        for name in steps:
            if name in evidence["steps"]:
                checks[case][f"verify_batch.py::{name}"] = "passed" if evidence["steps"][name]["passed"] else "failed"

    adr = {}
    for number, requirements, ranges in re.findall(r"^\| (ADR-\d{3}) \| ([^|]*?) \| ([^|]*?) \|$", plan, re.M):
        cases = expand(ranges, planned)
        if cases:
            adr[number] = {"requirements": requirements, "cases": len(cases), "run": sum(c in checks for c in cases),
                           "not_run": [c for c in cases if c not in checks]}  # fmt: skip
    (verify / "adr-rtm.json").write_text(json.dumps(adr, indent=1), encoding="utf-8")
    checks["TC-GATE-004"]["make_evidence.py::adr-ranges"] = "passed" if adr else "failed"

    def status(case: str) -> str:
        results = checks.get(case, {}).values()
        if not results:
            return "NOT RUN"
        if "failed" in results:
            return "FAIL"
        if "skipped" in results:
            return "SKIPPED"
        return "PARTIAL" if case in partial else "PASS"

    totals = defaultdict(int)
    for case in planned:
        totals[status(case)] += 1
    counts = defaultdict(int)
    for path in run.glob("junit-*.xml"):
        for suite in ET.parse(path).getroot().iter("testsuite"):  # noqa: S314 - our own report
            for key in ("tests", "failures", "errors", "skipped"):
                counts[key] += int(suite.get(key, 0))
    host = json.loads((run / "cases-host.json").read_text(encoding="utf-8"))
    host_checks = {name for results in host.values() for name in results}
    coverage = json.loads((run / "coverage.json").read_text(encoding="utf-8"))["files"]
    modules = defaultdict(lambda: [0, 0, 0, 0])
    for name, data in coverage.items():
        parts = name.replace("\\", "/").split("app/", 1)[-1].split("/")
        entry, summary = modules[parts[0] if len(parts) > 1 else "(top level)"], data["summary"]
        for index, key in enumerate(("covered_lines", "num_statements", "covered_branches", "num_branches")):
            entry[index] += summary[key]

    steps = evidence["steps"]
    environment = evidence["environment"]
    excluded = ", ".join(f"`{name}`" for name in evidence["excluded_from_fingerprint"])
    facts = [
        ("Command", f"`python scripts/verify_batch.py`, {'all steps passed' if evidence['passed'] else '**FAILED**'}"),
        ("Evidence", f"`test-evidence/{verify.name}/` (git-ignored, on the machine that ran it)"),
        ("Baseline", f"`{evidence['head']}`, branch `{evidence['branch']}`, uncommitted"),
        ("Tree fingerprint", f"`{evidence['fingerprint']}` over {evidence['files']} files, same before and after"),
        ("Not fingerprinted", f"{excluded} (generated afterwards)"),
        ("Time (UTC)", f"{evidence['started']} to {evidence['finished']}"),
        ("Environment", f"{environment['os']}, Docker {environment['docker']}, MySQL 8.4.13, Python 3.12.16"),
        ("pytest", f"{counts['tests']} run, {counts['failures']} failed, {counts['errors']} errors, "
                   f"{counts['skipped']} skipped (run `{evidence['test_run']}`)"),
        ("Host checks", str(len(host_checks))),
    ]  # fmt: skip
    lines = [
        "# Test evidence and case-level traceability",
        "",
        "Implementer evidence, not acceptance. TEST_PLAN.md stays as frozen; this file records what has actually run.",
        "A case that is not listed here is **NOT RUN**. Generated by `scripts/make_evidence.py`; do not edit by hand.",
        "TC-SEC-005 is PARTIAL since review DCMS-B1-IR-02.",
        "",
        "## Verified tree",
        "",
        "| | |",
        "|---|---|",
        *[f"| {name} | {value} |" for name, value in facts],
        "",
        "| Step | Command | Exit (expected) |",
        "|---|---|---|",
    ]
    for name, entry in steps.items():
        if "command" in entry:
            command = entry["command"].replace(str(ROOT), ".").replace(sys.executable, "python")
            command = re.sub(r"(dcms\.run_id=|dcms-cleaninstall:)\w+", r"\1<id>", command)
            prefix = "".join(f"{k}={v} " for k, v in entry["environment_override"].items())
            lines.append(f"| {name} | `{prefix}{command}` | {entry['exit_code']} ({entry['expected_exit_code']}) |")
    lines += ["", "## Coverage of the code that exists", "", "| Module | Lines | Branches |", "|---|---|---|"]
    lines += [f"| {name} | {a}/{b} | {c}/{d} |" for name, (a, b, c, d) in sorted(modules.items())]
    thresholds = steps["coverage-thresholds"]["detail"].items()
    summary = ", ".join(f"{totals[k]} {k}" for k in ("PASS", "PARTIAL", "FAIL", "SKIPPED", "NOT RUN") if totals[k])
    lines += [
        "",
        "Thresholds: " + ", ".join(f"{k} {v['percent']} % (minimum {v['minimum']} %)" for k, v in thresholds) + ".",
        "`__main__.py` and `healthcheck.py` count as not covered: they run in the real container, without measurement.",
        "",
        f"## Planned cases: {summary} of {len(planned)}",
        "",
        "PARTIAL: what ran passed, but part of the planned case is not covered. UI behavior has its own TC-UI cases.",
        "",
        "| Case | Planned outcome | Status | Checks | Note or missing part |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {c} | {planned[c]} | {status(c)} | {len(checks[c])} | {partial.get(c, '')} |"
        for c in planned
        if c in checks
    ]
    lines += [
        "",
        "## Supplemental cases",
        "",
        "Additions by the implementer. They do not change the frozen plan. Number M201-020 is not used.",
        "",
        "| Case | Subject | Status | Checks |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {c} | {supplements.get(c, '')} | {status(c)} | {len(checks[c])} |"
        for c in sorted(checks)
        if c.startswith("TC-SUP")
    ]
    DOCUMENT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(summary)
    return 0 if evidence["passed"] and not totals["FAIL"] else 1


if __name__ == "__main__":
    sys.exit(main())
