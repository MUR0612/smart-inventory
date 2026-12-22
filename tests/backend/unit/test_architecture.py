"""Layer rules (ADR-036, ADR-121), checked on the source itself."""

import ast
import re
from pathlib import Path

import pytest

import app
from app.db.schema_version import EXPECTED_SCHEMA_VERSION

ROOT = Path(app.__file__).parent
ALLOWED = {
    "core": {"core"},
    "db": {"core", "db"},
    "repositories": {"core", "db", "repositories"},
    "services": {"core", "db", "repositories", "services"},
    "api": {"core", "services", "api"},
    "web": {"core", "api", "web"},
}
FRAMEWORK = {"fastapi", "starlette", "uvicorn"}


def modules():
    return sorted(ROOT.rglob("*.py"))


def imports(path: Path) -> set[str]:
    package = ["app", *path.relative_to(ROOT).parent.parts]
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = ".".join(package[: len(package) - node.level + 1]) if node.level else ""
            prefix = ".".join(part for part in (base, node.module or "") if part)
            found.update(f"{prefix}.{alias.name}" for alias in node.names)
    return found


@pytest.mark.tc("TC-ARC-007", "TC-SUP-M201-013")
@pytest.mark.parametrize("path", modules(), ids=lambda path: path.relative_to(ROOT).as_posix())
def test_layer_boundaries(path):
    layer = path.relative_to(ROOT).parts[0]
    names = imports(path)
    internal = {
        name.split(".")[1] for name in names if name.startswith("app.") and (ROOT / name.split(".")[1]).is_dir()
    }
    if layer in ALLOWED:
        assert internal <= ALLOWED[layer], f"{layer} must not import {internal - ALLOWED[layer]}"
    external = {name.split(".")[0] for name in names}
    if layer in ("core", "db", "repositories", "services"):
        assert not external & FRAMEWORK, "the web framework belongs to api, web and main"
    if layer in ("core", "services", "api", "web"):
        assert "sqlalchemy" not in external and "pymysql" not in external
    assert not any(name.startswith("sqlalchemy.orm") or name.startswith("sqlalchemy.ext") for name in names)


@pytest.mark.tc("TC-SEC-015", "TC-SUP-M201-013")
@pytest.mark.parametrize("path", modules(), ids=lambda path: path.relative_to(ROOT).as_posix())
def test_only_the_lock_order_takes_row_locks(path):
    names = imports(path)
    if path.relative_to(ROOT).as_posix() != "services/locks.py":
        assert not any("repositories.locking" in name for name in names)
    if path.relative_to(ROOT).as_posix() != "repositories/locking.py":
        assert "with_for_update" not in path.read_text(encoding="utf-8")


@pytest.mark.tc("TC-SEC-015", "TC-SUP-M201-013")
@pytest.mark.parametrize("path", modules(), ids=lambda path: path.relative_to(ROOT).as_posix())
def test_sql_text_is_never_assembled_from_values(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "text":
            assert isinstance(node.args[0], ast.Constant | ast.Name), f"{path.name}:{node.lineno}"


@pytest.mark.tc("TC-SUP-M201-013")
def test_every_migration_is_approved_for_the_image_by_name():
    """The build context names each migration, so that no other SQL file can reach the image."""
    repository = Path(__file__).resolve().parents[3]
    lines = (repository / ".dockerignore").read_text(encoding="utf-8").splitlines()
    sql = [line[1:] for line in lines if line.startswith("!") and ".sql" in line]
    assert all(re.fullmatch(r"db/migrations/\d{3}_[a-z0-9_]+\.sql", line) for line in sql), sql
    present = [f"db/migrations/{path.name}" for path in (repository / "db" / "migrations").glob("*.sql")]
    assert sorted(sql) == sorted(present)
    assert len(sql) == EXPECTED_SCHEMA_VERSION
