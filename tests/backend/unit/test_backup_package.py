"""What restore accepts as a backup package. Pure file checks: no Docker, no database."""

import errno
import hashlib
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import dcms_backup

DUMP = (
    b"-- MySQL dump\nDROP TABLE IF EXISTS `tags`;\nINSERT INTO `tags` VALUES (1,'a');\n"
    b"INSERT INTO `tags` VALUES (2,'b');\n-- Dump completed\n"
)


def manifest(dump: bytes = DUMP, **changes) -> dict:
    return {
        "format": "dcms-backup",
        "format_version": 1,
        "database": "dcms",
        "schema_version": 2,
        "files": {"dump.sql": {"size": len(dump), "sha256": hashlib.sha256(dump).hexdigest()}},
        "rows": {"tags": 2},
        **changes,
    }


def package(tmp_path: Path, dump: bytes = DUMP, **changes) -> Path:
    source = tmp_path / "source.sql"
    source.write_bytes(dump)
    target = tmp_path / f"package-{len(list(tmp_path.iterdir()))}.zip"
    dcms_backup.write_package(target, source, manifest(dump, **changes))
    return target


def rebuilt(source: Path, changes: dict[str, bytes | None]) -> Path:
    target = source.with_name("changed-" + source.name)
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            if name not in changes:
                new.writestr(name, old.read(name))
        for name, content in changes.items():
            if content is not None:
                new.writestr(name, content)
    return target


def refusal(tmp_path: Path, target: Path) -> str:
    into = tmp_path / f"out-{len(list(tmp_path.iterdir()))}"
    into.mkdir()
    with pytest.raises(dcms_backup.Failure) as caught:
        dcms_backup.open_package(target, into, schema=2)
    return str(caught.value)


@pytest.mark.tc("TC-BAK-002", "TC-BAK-003", "TC-BAK-004")
def test_a_written_package_opens(tmp_path):
    found, dump = dcms_backup.open_package(package(tmp_path), tmp_path, schema=2)
    assert dump.read_bytes() == DUMP and found["rows"] == {"tags": 2}


@pytest.mark.tc("TC-BAK-006", "TC-BAK-007", "TC-BAK-008", "TC-BAK-009", "TC-SEC-019")
def test_damaged_unsupported_and_unsafe_packages_are_refused(tmp_path):
    good = package(tmp_path)
    assert "checksum" in refusal(tmp_path, rebuilt(good, {"dump.sql": DUMP.replace(b"'b'", b"'c'")}))
    assert "checksum" in refusal(tmp_path, rebuilt(good, {"manifest.json": b"{}"}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"dump.sql": None}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"manifest.json": None}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"../evil.sql": b"x"}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"extra": b"x"}))
    assert "too large" in refusal(tmp_path, rebuilt(good, {"SHA256SUMS": b"x" * (dcms_backup.MAX_META_BYTES + 1)}))
    assert "format" in refusal(tmp_path, package(tmp_path, format_version=2))
    assert "schema version" in refusal(tmp_path, package(tmp_path, schema_version=3))
    assert "manifest" in refusal(tmp_path, package(tmp_path, database="x; DROP"))
    assert "rows" in refusal(tmp_path, package(tmp_path, rows={"tags": 3}))
    assert "not complete" in refusal(tmp_path, package(tmp_path, dump=DUMP[:-19]))
    broken = tmp_path / "broken.zip"
    broken.write_bytes(good.read_bytes()[:40])
    assert "cannot be read" in refusal(tmp_path, broken)


@pytest.mark.tc("TC-BAK-005")
def test_backups_stay_outside_the_project(tmp_path):
    for folder in (dcms_backup.ROOT, dcms_backup.ROOT / "backups"):
        with pytest.raises(dcms_backup.Failure):
            dcms_backup.outside_project(folder)
    assert dcms_backup.outside_project(tmp_path / "new") == (tmp_path / "new").resolve()


@pytest.mark.tc("AC-01-13")
def test_a_package_from_before_the_covers_is_accepted_and_a_newer_one_is_not(tmp_path):
    found, _ = dcms_backup.open_package(package(tmp_path), tmp_path, schema=3)
    assert found["schema_version"] == 2
    assert "schema version" in refusal(tmp_path, package(tmp_path, schema_version=4))
    assert "schema version" in refusal(tmp_path, package(tmp_path, schema_version=3))  # the program of schema 2
    # Vehicle years as a period: a package of schema 3 is still taken by schema 4.
    found, _ = dcms_backup.open_package(package(tmp_path, schema_version=3), tmp_path, schema=4)
    assert found["schema_version"] == 3


@pytest.mark.tc("AC-01-16")
def test_a_dump_above_the_limit_is_refused_in_a_package_too(tmp_path, monkeypatch):
    good = package(tmp_path)
    monkeypatch.setattr(dcms_backup, "MAX_DUMP_BYTES", len(DUMP) - 1)
    assert "too large" in refusal(tmp_path, good)


class Source:
    """A database whose dump is DUMP, or fails."""

    def __init__(self, size=1000, dump=DUMP, error=None):
        self.size, self.content, self.error = size, dump, error

    def dump_size(self, _):
        return self.size

    def dump(self, _, target):
        target.write_bytes(self.content)
        if self.error:
            raise self.error

    def sql(self, _):
        return "3\t1\n8.4.13\n"


@pytest.mark.tc("AC-01-22", "AC-01-16")
def test_a_backup_appears_only_when_it_is_complete_and_checked(tmp_path, monkeypatch):
    folder = tmp_path / "out"
    folder.mkdir()
    (folder / "of the owner.zip").write_bytes(b"kept")
    work = tmp_path / "work"
    work.mkdir()

    def refused(source, words):
        with pytest.raises(dcms_backup.Failure, match=words):
            dcms_backup.make_backup(source, "dcms", folder, work)
        assert [path.name for path in folder.iterdir()] == ["of the owner.zip"], words
        assert not list(work.iterdir()), words

    full = OSError(errno.ENOSPC, "No space left on device")
    refused(Source(error=full), "disk of .* is full")
    refused(Source(error=dcms_backup.too_large(1)), "uncompressed dump")
    refused(Source(size=100 * 1024**3), "uncompressed dump")
    refused(Source(dump=DUMP[:-19]), "not complete")
    with monkeypatch.context() as patch:
        patch.setattr(dcms_backup.shutil, "disk_usage", lambda _: SimpleNamespace(free=300 * 1024**2))
        refused(Source(size=1024**3), "not enough free disk space")
    with monkeypatch.context() as patch:

        def fails(*_, **__):
            raise full

        patch.setattr(dcms_backup.zipfile.ZipFile, "write", fails)
        refused(Source(), "disk of .* is full")
    written = dcms_backup.make_backup(Source(), "dcms", folder, work)
    assert sorted(path.name for path in folder.iterdir()) == sorted([written.name, "of the owner.zip"])


@pytest.mark.tc("AC-01-22")
def test_a_package_that_cannot_be_finished_leaves_nothing(tmp_path, monkeypatch):
    source, target = tmp_path / "source.sql", tmp_path / "package.zip"
    source.write_bytes(DUMP)

    def killed(*_, **__):
        raise KeyboardInterrupt

    monkeypatch.setattr(dcms_backup.zipfile.ZipFile, "write", killed)
    with pytest.raises(KeyboardInterrupt):
        dcms_backup.write_package(target, source, manifest())
    assert [path.name for path in tmp_path.iterdir()] == ["source.sql"]


@pytest.mark.tc("AC-01-22")
def test_free_space_is_counted_once_for_each_disk(tmp_path, monkeypatch):
    free = dcms_backup.SPARE_BYTES + 100
    monkeypatch.setattr(dcms_backup.shutil, "disk_usage", lambda _: SimpleNamespace(free=free))
    dcms_backup.require_space((tmp_path, 100))
    with pytest.raises(dcms_backup.Failure, match="not enough free disk space"):
        dcms_backup.require_space((tmp_path, 60), (tmp_path, 60))
