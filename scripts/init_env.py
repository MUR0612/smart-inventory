"""Create a local .env with fresh random database secrets.

    python scripts/init_env.py                                  # writes .env
    python scripts/init_env.py --env-file other.env --host-port 18080

An existing file is never replaced: the passwords in it are the only way into
the matching database volume.
"""

import argparse
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render(host_port: int, environment: str = "local") -> str:
    values = {
        "COMPOSE_FILE": "compose.yaml",
        "DCMS_ENV": environment,
        "DCMS_HOST_PORT": host_port,
        "DCMS_LOG_LEVEL": "INFO",
        "DCMS_DB_NAME": "dcms",
        "DCMS_DB_APP_USER": "dcms_app",
        "DCMS_DB_APP_PASSWORD": secrets.token_urlsafe(32),
        "DCMS_DB_MIGRATOR_USER": "dcms_migrator",
        "DCMS_DB_MIGRATOR_PASSWORD": secrets.token_urlsafe(32),
        "DCMS_DB_ROOT_PASSWORD": secrets.token_urlsafe(32),
    }
    return "".join(f"{name}={value}\n" for name, value in values.items())


def write_new(path: Path, content: str) -> None:
    # "x" fails if the file exists; 0600 applies on POSIX systems.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--host-port", type=int, default=8080)
    args = parser.parse_args()
    if not 1024 <= args.host_port <= 65535:
        parser.error("--host-port must be between 1024 and 65535")
    try:
        write_new(args.env_file, render(args.host_port))
    except FileExistsError:
        print(f"{args.env_file} already exists; it was not changed", file=sys.stderr)
        return 1
    print(f"wrote {args.env_file} (git-ignored, contains secrets)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
