"""Regenerate the hashed lockfiles for the Python 3.12 container.

    python scripts/lock_deps.py

Needs uv on the host; it resolves metadata only and installs nothing. EXCLUDE_NEWER
keeps the result reproducible and leaves new releases a two-week cooling-off
period. Move it forward deliberately, then review the diff and the advisories.
"""

import subprocess
import sys
from pathlib import Path

EXCLUDE_NEWER = "2026-12-08T00:00:00Z"
REQUIREMENTS = Path(__file__).resolve().parent.parent / "backend" / "requirements"


def main() -> int:
    for name in ("runtime", "dev"):
        command = [
            "uv",
            "pip",
            "compile",
            f"{name}.in",
            "--output-file",
            f"{name}.lock.txt",
            "--generate-hashes",
            "--no-annotate",
            "--quiet",
            "--upgrade",
            "--python-version",
            "3.12",
            "--python-platform",
            "x86_64-manylinux_2_28",
            "--exclude-newer",
            EXCLUDE_NEWER,
            "--custom-compile-command",
            "python scripts/lock_deps.py",
        ]
        result = subprocess.run(command, cwd=REQUIREMENTS)
        if result.returncode:
            return result.returncode
        print(f"locked {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
