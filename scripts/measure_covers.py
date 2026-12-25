"""Backup and restore of a collection with 6,500 covers, a dump of more than 2 GiB (AC-01-16, AC-01-18).

    python scripts/measure_covers.py       # about 25 minutes; needs about 20 GiB of free disk; run it on its own

A disposable stack with synthetic items and generated pictures. Nothing here has an approved target except that it must
work, that every row and picture is the same afterwards, and that the program never holds the dump in memory.
Results: test-evidence/covers-<id>/result.json (git-ignored). Exit code 1 if something is wrong.
"""

import datetime
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

from benchmark import MEASURED_FILES, Session, bulk, dataset, limited, root_sql, seed_covers, usage
from run_tests import ROOT, Stack, restore_volumes, run, stored, tool_command
from verify_batch import manifest

MAX_PROGRAM_MIB, COVERS = 200, 6500  # as few as give more than 2 GiB; "docker exec" on Windows sets the pace
DIGESTS = "SELECT model_id, HEX(digest), SHA2(content, 256) = LOWER(HEX(digest)), created_at FROM model_covers;"
# Runs the program, then reports the most memory it had.
MEASURED = """
import sys
sys.path.insert(0, "scripts")
import dcms_backup
code = dcms_backup.main(sys.argv[1:])
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak", ctypes.c_size_t)] + [
            (f"other{n}", ctypes.c_size_t) for n in range(7)]
    found = Counters(cb=ctypes.sizeof(Counters))
    own = ctypes.windll.kernel32.GetCurrentProcess
    own.restype = wintypes.HANDLE
    ask = ctypes.windll.psapi.GetProcessMemoryInfo
    ask.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    assert ask(own(), ctypes.byref(found), found.cb)
    peak = found.peak // 2**20
else:
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
print(f"PEAK_MIB={peak}")
sys.exit(code)
"""


class Disk:
    """The least free space while something runs, on the disk of the program's files and on the one of the user's home,
    where Docker Desktop keeps its data by default. Other programs on this computer count too."""

    def __init__(self, folder: Path):
        self.places = {place.stat().st_dev: place for place in (Path.home(), folder)}
        self.done = threading.Event()
        self.before = self.free()
        self.least = dict(self.before)
        self.thread = threading.Thread(target=self.watch)

    def free(self) -> dict[int, int]:
        return {device: shutil.disk_usage(place).free for device, place in self.places.items()}

    def watch(self) -> None:
        while not self.done.wait(0.5):
            self.least = {device: min(self.least[device], free) for device, free in self.free().items()}

    def used(self) -> dict[str, float]:
        return {
            place.anchor: round((self.before[device] - self.least[device]) / 2**30, 2)
            for device, place in self.places.items()
        }

    def __enter__(self) -> "Disk":
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.done.set()
        self.thread.join()


def measured(stack: Stack, *args: str) -> dict:
    command = tool_command(stack, *args)
    command[1:2] = ["-c", MEASURED]
    started = time.perf_counter()
    with Disk(stack.private) as disk:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    seconds = time.perf_counter() - started
    assert done.returncode == 0, (done.stdout + done.stderr)[-1500:]
    peak = int(done.stdout.rsplit("PEAK_MIB=", 1)[1])
    found = {
        "seconds": round(seconds, 1),
        "program_peak_mib": peak,
        "peak_disk_gib": disk.used(),
    }
    print(f"  {args[0]} {found}", flush=True)
    assert peak <= MAX_PROGRAM_MIB, "the program holds too much in memory"
    return found


def binary_log(stack: Stack) -> int:
    return sum(int(line.split("\t")[1]) for line in root_sql(stack, "SHOW BINARY LOGS;").splitlines())


def main() -> int:
    stack = Stack(ROOT / "test-evidence")
    out = ROOT / "test-evidence" / f"covers-{stack.run_id}"
    result: dict = {
        "started": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "commit": run("git", "rev-parse", "HEAD").stdout.strip(),
        "os": platform.platform(),
    }
    names = (*MEASURED_FILES, "scripts/dcms_backup.py", "scripts/measure_covers.py")
    result["files"] = {name: digest for name, digest in manifest().items() if name.startswith(names)}
    print(f"run {stack.run_id}: project {stack.project}", flush=True)
    try:
        stack.compose("build", "app")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "180", "db")
        stack.compose("run", "--rm", "migrate")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "120", "app")
        limited(stack)
        bulk(stack, *dataset())
        log = binary_log(stack)
        result["cover_data"] = data = seed_covers(stack, COVERS)
        content = data["covers"] * data["average_jpeg_bytes"]
        result["binary_log_growth_per_content_byte"] = round((binary_log(stack) - log) / content, 2)
        print(f"  {data}", flush=True)
        digests, items = root_sql(stack, DIGESTS), stored(stack)
        assert digests.count("\n") == COVERS and "\t0\t" not in digests

        folder = stack.private / "backups"
        result["backup"] = measured(stack, "backup", "--output", str(folder))
        (package,) = folder.glob("*.zip")
        with zipfile.ZipFile(package) as archive:
            dump = archive.getinfo("dump.sql").file_size
        assert dump > 2 * 2**30, f"the dump has only {dump} bytes"
        result |= {
            "content_bytes": content,
            "dump_bytes": dump,
            "package_bytes": package.stat().st_size,
            "dump_per_content_byte": round(dump / content, 2),
            "package_per_dump_byte": round(package.stat().st_size / dump, 2),
        }
        result["restore"] = measured(stack, "restore", "--input", str(package), "--output", str(folder))
        (restored,) = restore_volumes(stack)
        result["switch"] = measured(stack, "switch", restored, "--confirm")
        assert root_sql(stack, DIGESTS) == digests and stored(stack) == items, "the restored data differs"
        session = Session(stack.port)
        item = session.ok("GET", f"/models/{digests.split(maxsplit=1)[0]}")  # not every item has a cover
        address = f"/models/{item['id']}/cover?v={item['cover']['digest']}"
        assert hashlib.sha256(session.send("GET", address)[2]).hexdigest() == item["cover"]["digest"]
        result["database_after_switch"] = usage(stack)["db"]
    finally:
        stack.remove()
        stack.evidence.rmdir()
    result["finished"] = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    out.mkdir()
    (out / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"PASSED - evidence in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
