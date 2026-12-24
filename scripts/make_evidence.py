"""Write docs/TEST_EVIDENCE.md from the raw results of one verify_batch.py run.

    python scripts/make_evidence.py test-evidence/verify-<id> [test-evidence/benchmark-<id>] [test-evidence/covers-<id>]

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
    "AC-01-26": ["pinned-dependencies", "dependency-audit"],
}
PARTIAL = {
    "TC-SEC-005": "only Git-delivered files by type and path, plus SQL read; ignored files checked once by hand",
    "TC-ARC-006": "backend lockfiles only; there is no frontend lockfile yet",
    "TC-PERF-012": "plans recorded once, at the end; none from the same run to compare them with",
    "TC-ARC-011": "the containers of a restore were not checked; the output of the program was",
    "TC-ARC-015": "Python packages; images scanned once (PROGRESS.md), not in this run; no frontend tooling yet",
    "TC-GATE-003": "exact versions and hashes checked by script; architecture review is the reviewer's",
    "TC-GATE-004": "ADR links in the BATCH1 and BATCH2 traceability documents by the implementer; later batches open",
    "TC-BAK-002": "on Linux only the package checks ran, in a container; no end-to-end run of the program",
    "TC-GATE-005": "thresholds checked; the implementer's critical lists still name unverified paths",
    "AC-02-4": "the API only; the page in three languages needs the frontend",
    "AC-02-6": "the API only; the empty state of the page needs the frontend",
    "AC-01-7": "the API only; that the page reads the item and does not send again needs the frontend",
    "AC-01-11": "without the notice of the export page, which needs the frontend",
    "AC-01-15": "the API only; what a browser shows needs the frontend",
    "AC-01-16": "backup and restore above 2 GiB are real; the refusal ran with a lowered limit, not above 12 GiB",
    "AC-01-18": "the requests of a Garage page without a browser; generated pictures, not photos",
    "TC-ARC-007": "import rules automated; Codex reports an architecture check in DCMS-B1-IR-01, re-review open",
}
# Notes of an earlier batch whose missing part has been built since.
CLOSED = ("TC-CRUD-011", "TC-CAT-009", "TC-SEC-015", "TC-CON-006", "TC-CON-007", "TC-API-013",
          "TC-SEC-016", "TC-SEC-020", "TC-SEC-023")  # fmt: skip
SUPPLEMENT = re.compile(r"^\| (TC-SUP-\S+) \| (.*?) \|", re.M)
AMENDMENT = re.compile(r"^\| (AC-[A-Z0-9]+-\d+) \| (\w+) \| (.*?) \| PLANNED / NOT RUN \|$", re.M)
ROW = re.compile(r"^\| (TC-[A-Z0-9]+-\d{3}) \| (.*?) \| NOT RUN \|$", re.M)


def old_partial_notes(text: str) -> dict[str, str]:
    rows = re.findall(r"^\| (TC-[A-Z0-9]+-\d{3}) \| [^|]* \| PARTIAL \| [^|]* \| (.*?) \|$", text, re.M)
    return dict(rows)


def expand(ranges: str, planned: dict[str, str]) -> list[str]:
    cases = []
    for prefix, first, last in re.findall(r"TC-([A-Z0-9]+)-(\d{3})(?:\s*[\u2013-]\s*(\d{3}))?", ranges):
        cases += [f"TC-{prefix}-{n:03}" for n in range(int(first), int(last or first) + 1)]
    return [case for case in cases if case in planned]


# Named one by one: a measurement that is missing stops the program instead of passing.
OVERVIEW_READS = ("overview with distributions", "overview with distributions, statistics lost")
TUNER_READS = (
    "filter by tuning brand",
    "list by tuning brand, last page",
    "search, tuning and car brand",
    "tuning brand names",
    "filter by tuning brand, statistics lost",
    "tuning brand names, statistics lost",
)


def planned_for_tuners(plans: list[dict]) -> bool:
    """A plan for the page, the count and the list of names."""
    sql = [entry["sql"] for entry in plans if "0900_as_ci" in entry["sql"] and entry["plan"]]
    return all(
        any(text.startswith(start) for text in sql)
        for start in ("SELECT STRAIGHT_JOIN diecast_models.id", "SELECT STRAIGHT_JOIN count(*)", "SELECT min(")
    )


def measurement(folder: Path, evidence: Path) -> dict:
    """Refuses numbers of other code than the verified tree."""
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    tree = dict(line.split("  ", 1)[::-1] for line in (evidence / "manifest.sha256").read_text("utf-8").splitlines())
    if other := [name for name, digest in result["files"].items() if tree.get(name) != digest]:
        raise SystemExit(f"{folder.name} measured other files than the verified tree: {other}")
    return result


def capacity(folder: Path, evidence: Path) -> tuple[dict[str, bool], list[str]]:
    result = measurement(folder, evidence)
    data, steps = result["cover_data"], {name: result[name] for name in ("backup", "restore", "switch")}
    lines = [
        "",
        "## Backup and restore with covers",
        "",
        f"`python scripts/measure_covers.py`, `test-evidence/{folder.name}/`: {data['covers']} covers made from "
        f"40 generated pictures, {data['average_jpeg_bytes']} bytes on average ({data['largest_jpeg_bytes']} at most). "
        "No approved targets.",
        f"Dump {result['dump_bytes']} bytes, {result['dump_per_content_byte']} per byte of cover; package "
        f"{result['package_bytes']} bytes, {result['package_per_dump_byte']} per byte of dump; binary log "
        f"{result['binary_log_growth_per_content_byte']} per byte of cover. Every row and digest was the same after.",
        "",
        "| Step | Seconds | Highest memory of the program, MiB | Disk used at most, GiB |",
        "|---|---|---|---|",
        *[
            f"| {n} | {e['seconds']} | {e['program_peak_mib']} | "
            f"{', '.join(f'{disk} {size}' for disk, size in e['peak_disk_gib'].items())} |"
            for n, e in steps.items()
        ],
    ]
    return {"AC-01-16": result["dump_bytes"] > 2 * 2**30, "AC-01-18": bool(result["finished"])}, lines


def benchmark(folder: Path, evidence: Path) -> tuple[dict[str, bool], list[str]]:
    """What each TC-PERF case found, and its section."""
    result = measurement(folder, evidence)
    reads, writes, bulk = result["reads"], result["writes"], result["bulk"]
    limits = result["bulk_targets_s"]

    def within(*names: str) -> bool:
        return all(row[name] <= limits[name] for row in bulk for name in names)

    lists = [name for name in reads if name.startswith(("list", "item"))]
    exports = [name for name in limits if name.startswith("export")]
    cases = {
        "TC-PERF-001": bool(result["host"] and result["docker"] and result["limits"]),
        "TC-PERF-002": result["data"]["items"] == 10_000,
        "TC-PERF-003": all(reads[name]["met"] for name in lists),
        "TC-PERF-004": all(
            entry["met"] for name, entry in reads.items() if name not in lists and "overview" not in name
        ),
        "TC-PERF-005": all(entry["met"] for entry in writes.values()),
        "TC-PERF-006": reads["overview"]["met"],
        "AC-02-9": all(reads[name]["met"] for name in OVERVIEW_READS),
        "AC-03-18": all(reads[name]["met"] for name in TUNER_READS)
        and within("export_tuner_s")
        and all(planned_for_tuners(result[state]) for state in ("plans", "plans_statistics_lost")),
        "AC-01-18": all(reads[name]["met"] for name in lists)
        and result["cover_data"]["covers"] == 10_000
        and not any(entry["errors"] for entry in result["covers"].values()),
        "TC-PERF-007": within("preview_s"),
        "TC-PERF-008": within("commit_s"),
        "TC-PERF-009": within(*exports),
        "TC-PERF-010": not result["five_sessions"]["errors"],
        "TC-PERF-012": len(result["plans"]) >= 5 and not result["killed_for_memory"] and not result["missed"],
    }
    five, limit, memory = (
        result["five_sessions"],
        result["limits"],
        {
            name: max(result[phase][name]["peak_mib"] for phase in ("usage_after_bulk", "usage_at_the_end"))
            for name in ("app", "db")
        },
    )
    lines = [
        "",
        "## Performance",
        "",
        f"`python scripts/benchmark.py`, `test-evidence/{folder.name}/`: {result['data']['items']} synthetic items, "
        f"seed {result['data']['seed']}, over HTTP from the host.",
        f"Host: {result['host']['os']}, {result['host']['processor']}. Docker: {result['docker']}. "
        f"Limits: app {limit['app']}; db {limit['db']}. Highest memory: app {memory['app']} MiB, "
        f"db {memory['db']} MiB.",
        "20 warm-up and 200 measured requests per operation, one at a time; bulk operations three times.",
        "",
        "| Operation | p50 ms | p95 ms | max ms | Target p95 | Met |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {name} | {e['p50_ms']} | {e['p95_ms']} | {e['max_ms']} | {e['target_p95_ms'] or 'none'} "
        f"| {'yes' if e['met'] else '**no**'} |"
        for name, e in {**reads, **writes}.items()
    ]
    lines += ["", "| Bulk, 10,000 items | Seconds, each run | Target |", "|---|---|---|"]
    lines += [f"| {n[:-2]} | {', '.join(str(row[n]) for row in bulk)} | {limits[n]} |" for n in limits]
    lines += [
        "",
        f"Five sessions at once, observation only: p50 {five['p50_ms']} ms, p95 {five['p95_ms']} ms, "
        f"{five['requests_per_s']} requests per second, {five['errors']} errors.",
        "",
        "Reads, writes and five sessions ran with a cover on every item. Covers, no approved targets; decoding and "
        f"encoding one of 12 megapixels took {result['cover_data']['decode_and_encode_ms']} ms on average:",
        "",
        "| Covers | p50 ms | p95 ms | max ms | Errors |",
        "|---|---|---|---|---|",
        *[
            f"| {n} | {e['p50_ms']} | {e['p95_ms']} | {e['max_ms']} | {e['errors']} |"
            for n, e in result["covers"].items()
        ],
    ]
    return cases, lines


def main() -> int:
    verify = Path(sys.argv[1]).resolve()
    evidence = json.loads((verify / "evidence.json").read_text(encoding="utf-8"))
    run = ROOT / "test-evidence" / evidence["test_run"]
    plan = (ROOT / "docs" / "TEST_PLAN.md").read_text(encoding="utf-8")
    previous = DOCUMENT.read_text(encoding="utf-8")
    planned = dict(ROW.findall(plan))
    amended = {case: f"{outcome} ({level})" for case, level, outcome in AMENDMENT.findall(plan)}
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

    performance: list[str] = []
    for folder in map(Path, sys.argv[2:]):
        covers = folder.name.startswith("covers-")
        found, more = (capacity if covers else benchmark)(folder.resolve(), verify)
        performance += more
        for case, met in found.items():
            checks[case]["measure_covers.py" if covers else "benchmark.py"] = "passed" if met else "failed"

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
        "Phase 3 Batches 02 and 03 have step-by-step evidence only: "
        "TEST_EVIDENCE_P3_BATCH02.md and TEST_EVIDENCE_P3_BATCH03.md.",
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
        *performance,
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
        "## Cases of Phase 3 amendments",
        "",
        f"{len(amended)} cases are planned in TEST_PLAN.md (AC-...). Those not listed here are **NOT RUN**.",
        "",
        "| Case | Planned outcome | Status | Checks | Missing part |",
        "|---|---|---|---|---|",
        *[
            f"| {c} | {amended[c]} | {status(c)} | {len(checks[c])} | {partial.get(c, '')} |"
            for c in amended
            if c in checks
        ],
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
    failed = totals["FAIL"] or any(status(case) == "FAIL" for case in amended)
    return 0 if evidence["passed"] and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
