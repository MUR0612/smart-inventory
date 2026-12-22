"""The choices of one preview."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from .planner import Choice, Decision


@dataclass(frozen=True)
class Options:
    sheet: str | None = None
    header_row: int = 1
    mapping: Mapping[str, int] | None = None  # field to column index; None: by header name
    strategy: str = "skip"
    choices: Mapping[str, Mapping[str, Choice]] = field(default_factory=dict)  # per kind, keyed by name as written
    rows: Mapping[int, Decision] = field(default_factory=dict)

    def canonical(self) -> dict[str, Any]:
        return {
            "sheet": self.sheet,
            "header_row": self.header_row,
            "mapping": None if self.mapping is None else dict(self.mapping),
            "strategy": self.strategy,
            "choices": {
                kind: {name: asdict(choice) for name, choice in found.items()} for kind, found in self.choices.items()
            },
            "rows": {str(number): {**asdict(item), "values": dict(item.values)} for number, item in self.rows.items()},
        }
