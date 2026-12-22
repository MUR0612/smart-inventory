"""Count the expensive steps of one owner authorization and refuse those beyond it (Workflow V3.0 §6).

    python scripts/budget.py open <authorization> --minutes 110 --limit l3=2 --limit review=2
    python scripts/budget.py status
    python scripts/budget.py stop

Only the owner's new authorization justifies "open"; an authorization can be opened once and is never reset.
scripts/verify_batch.py takes "l3" itself. The PreToolUse hook in .claude/settings.json takes the kind named by a
line "BUDGET-KIND: <kind>" in the prompt of every Codex call that Claude makes through the Agent tool.

This is a counter, not a sandbox: it does not see other commands that do the same work, it does not stop a step
that is already running, and it does not know tokens. State: test-evidence/budget.json, ignored by git.
"""

import argparse
import contextlib
import json
import os
import re
import sys
import time
from collections.abc import Iterator
from pathlib import Path

STATE = Path(__file__).resolve().parent.parent / "test-evidence" / "budget.json"
CODEX = "codex:codex-rescue"


class Refused(RuntimeError):
    pass


@contextlib.contextmanager
def _state(path: Path) -> Iterator[dict]:
    """The state under an exclusive lock; saved only if the block succeeds. Unreadable state is a refusal."""
    path.parent.mkdir(exist_ok=True)
    with open(path.with_suffix(".lock"), "a+b") as handle:
        _lock(handle)
        try:
            state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"current": None, "all": {}}
        except ValueError:
            raise Refused(f"{path} cannot be read") from None
        yield state
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(state, indent=1), encoding="utf-8")
        os.replace(partial, path)


def _lock(handle) -> None:
    """Waits for another process; the system drops the lock when a process ends."""
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX)


def open_budget(name: str, minutes: int, limits: dict[str, int], path: Path = STATE) -> None:
    with _state(path) as state:
        if name in state["all"]:
            raise Refused(f"{name} was opened before; it is not reset")
        state["all"][name] = {"started": time.time(), "minutes": minutes, "limits": limits, "log": [], "stopped": False}
        state["current"] = name


def take(kind: str, path: Path = STATE) -> str:
    """Count one start, before it happens, so that a step that fails is counted too."""
    with _state(path) as state:
        budget = state["all"].get(state["current"])
        if budget is None:
            raise Refused("no authorization is open")
        used = sum(entry["kind"] == kind for entry in budget["log"])
        limit = budget["limits"].get(kind, 0)
        if budget["stopped"]:
            raise Refused(f"{state['current']} was stopped")
        if time.time() > budget["started"] + budget["minutes"] * 60:
            raise Refused(f"the {budget['minutes']} minutes of {state['current']} are over")
        if used >= limit:
            raise Refused(f"{kind}: {used} of {limit} used in {state['current']}")
        budget["log"].append({"kind": kind, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        return f"{kind}: {used + 1} of {limit} used in {state['current']}"


def hook(event: dict, path: Path = STATE) -> None:
    """One PreToolUse event. Only Codex calls are counted; everything else passes."""
    given = event.get("tool_input") or {}
    if given.get("subagent_type") != CODEX:
        return
    found = re.search(r"^BUDGET-KIND: ([a-z0-9_]+)\s*$", given.get("prompt", ""), re.M)
    if not found:
        raise Refused('a Codex call needs a line "BUDGET-KIND: review", "diagnosis" or "post_check"')
    take(found[1], path)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    opening = commands.add_parser("open")
    opening.add_argument("name")
    opening.add_argument("--minutes", type=int, required=True)
    opening.add_argument("--limit", action="append", default=[], metavar="KIND=N")
    commands.add_parser("take").add_argument("kind")
    for name in ("status", "stop", "hook"):
        commands.add_parser(name)
    args = parser.parse_args(arguments)
    try:
        if args.command == "hook":
            hook(json.load(sys.stdin))
        elif args.command == "open":
            limits = {kind: int(number) for kind, number in (item.split("=") for item in args.limit)}
            open_budget(args.name, args.minutes, limits)
        elif args.command == "take":
            print(take(args.kind))
        else:
            with _state(STATE) as state:
                budget = state["all"].get(state["current"])
                if budget and args.command == "stop":
                    budget["stopped"] = True
            if budget:
                left = budget["minutes"] - (time.time() - budget["started"]) / 60
                used = {kind: sum(e["kind"] == kind for e in budget["log"]) for kind in budget["limits"]}
                print(f"{state['current']}: {left:.0f} minutes left, stopped: {budget['stopped']}")
                print(", ".join(f"{kind} {used[kind]}/{limit}" for kind, limit in budget["limits"].items()))
            else:
                print("no authorization is open")
    except Exception as error:  # a hook blocks only with exit code 2, so every failure must end there
        print(f"BUDGET REFUSED: {error or type(error).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
