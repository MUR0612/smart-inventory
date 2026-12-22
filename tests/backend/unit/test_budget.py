"""scripts/budget.py: what it refuses. A new process is a new call here: all state is in the file."""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import budget


@pytest.fixture
def path(tmp_path):
    found = tmp_path / "budget.json"
    budget.open_budget("A-1", 10, {"l3": 2, "review": 1, "diagnosis": 1}, found)
    return found


def test_starts_are_counted_per_kind_and_refused_beyond_the_limit(path):
    assert budget.take("l3", path) and budget.take("l3", path) and budget.take("review", path)
    for kind in ("l3", "review", "unknown"):
        with pytest.raises(budget.Refused, match="used in A-1"):
            budget.take(kind, path)


def test_an_authorization_cannot_be_opened_again(path):
    budget.take("review", path)
    with pytest.raises(budget.Refused, match="not reset"):
        budget.open_budget("A-1", 10, {"review": 9}, path)
    budget.open_budget("A-2", 10, {"review": 1}, path)
    assert budget.take("review", path)


def test_time_stop_and_unreadable_state_refuse(path, tmp_path, monkeypatch):
    now = time.time()
    with monkeypatch.context() as later:
        later.setattr(budget.time, "time", lambda: now + 11 * 60)
        with pytest.raises(budget.Refused, match="are over"):
            budget.take("l3", path)
    state = json.loads(path.read_text(encoding="utf-8"))
    state["all"]["A-1"]["stopped"] = True
    path.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(budget.Refused, match="stopped"):
        budget.take("l3", path)
    path.write_text("{", encoding="utf-8")
    with pytest.raises(budget.Refused, match="cannot be read"):
        budget.take("l3", path)
    with pytest.raises(budget.Refused, match="no authorization"):
        budget.take("l3", tmp_path / "other.json")


def test_starts_at_the_same_time_do_not_pass_together(path):
    def attempt(_):
        try:
            return bool(budget.take("l3", path))
        except budget.Refused:
            return False

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(attempt, range(8))) == 2


def test_the_hook_counts_codex_calls_and_nothing_else(path):
    def call(prompt, agent="codex:codex-rescue"):
        budget.hook({"tool_name": "Agent", "tool_input": {"subagent_type": agent, "prompt": prompt}}, path)

    call("x", agent="Explore")
    budget.hook({"tool_name": "Bash", "tool_input": {"command": "ls"}}, path)
    call("text\nBUDGET-KIND: review\nmore")
    for prompt in ("no kind", "BUDGET-KIND: review", "BUDGET-KIND: l4"):
        with pytest.raises(budget.Refused):
            call(prompt)
    call("BUDGET-KIND: diagnosis")
