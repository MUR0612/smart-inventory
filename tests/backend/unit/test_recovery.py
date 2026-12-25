"""Decisions of scripts/dcms_backup.py, cut off before and after every effect.

Docker and MySQL are replaced by a small model of what they keep: volumes with data and a persisted "closed" mark,
one container with one mount. This proves the order of the steps, not the behaviour of Docker or MySQL; the drill in
scripts/run_tests.py does that.
"""

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import dcms_backup

SOURCE, RESTORED = "dcms_mysql_data", "dcms_mysql_restore_0a1b2c3d"
HELPER = {"dcms-switch-db-1"}


class Killed(BaseException):
    """The process is gone: nothing that it would do afterwards happens either."""


class World:
    def __init__(self):
        self.kept = {SOURCE: {"closed": False, "data": "current"}}
        self.mount, self.database_up, self.app_up = SOURCE, True, True
        self.steps, self.kill_at, self.fail = 0, None, None
        self.current = None
        self.others = {}
        self.free = 10**12
        self.last_id = {SOURCE: 5}  # of each volume; the package was made when it was 3
        self.given = []

    def effect(self, name, action):
        """Step numbers 2n (before) and 2n+1 (after) are the two places to cut off effect n."""
        for moment in (0, 1):
            if self.kill_at is not None and self.steps >= self.kill_at:
                raise Killed
            if moment == 0 and self.fail == name:
                raise dcms_backup.Failure(f"{name} failed")
            if moment == 0:
                action()
            self.steps += 1
        if self.kill_at is not None and self.steps >= self.kill_at:
            raise Killed

    def selected(self):
        return dcms_backup.read_env(self.env_file).get("DCMS_DB_VOLUME") or SOURCE

    def volumes(self):
        return set(self.kept)

    def mounted(self):
        return self.mount

    def users(self, volume):
        return self.others.get(volume, set())

    def closed(self, volume):
        return self.kept[volume]["closed"]

    def app_running(self):
        return self.app_up

    def free_space(self, volume):
        return self.free

    def stop_app(self):
        self.effect("stop_app", lambda: setattr(self, "app_up", False))

    def start_database(self):
        def up():
            volume = self.selected()
            self.kept.setdefault(volume, {"closed": False, "data": "EMPTY"})  # what compose does
            self.mount, self.database_up = volume, True

        self.effect("start_database", up)

    def start_app(self):
        self.effect("start_app", lambda: setattr(self, "app_up", True))

    def close(self, yes):
        assert self.database_up
        self.effect("close" if yes else "open", lambda: self.kept[self.mount].update(closed=yes))

    def remove_containers(self):
        def down():
            self.mount, self.database_up, self.app_up = None, False, False

        self.effect("remove_containers", down)

    def fill(self, volume, manifest, dump):
        self.effect("create", lambda: self.kept.update({volume: {"closed": False, "data": "partial"}}))
        self.effect("load", lambda: self.kept[volume].update(data="restored"))
        self.last_id[volume] = 3
        self.effect("finish", lambda: self.kept[volume].update(closed=True))

    def remove_volume(self, volume):
        self.effect("remove_volume", lambda: self.kept.pop(volume))

    def write(self):
        """What a user could do now. A volume that takes a write is remembered."""
        if self.app_up and self.database_up and not self.kept[self.mount]["closed"]:
            self.kept[self.mount]["data"] += "+written"
            self.last_id[self.mount] += 1
            self.given.append(self.last_id[self.mount])

    def counters(self, database):
        assert self.database_up and self.kept[self.mount]["closed"], "an ID could be given out after this"
        return {"items": self.last_id[self.mount]}

    def remove_helper(self, volume):
        if self.others.get(volume) == HELPER:
            del self.others[volume]

    def carry_counters(self, volume, database, issued):
        assert self.kept[volume]["closed"] and volume != self.mount and not self.app_up

        def raise_them():
            self.last_id[volume] = max(self.last_id[volume], issued["items"])

        self.effect("start_helper", lambda: self.others.update({volume: HELPER}))
        self.effect("raise", raise_them)
        self.effect("stop_helper", lambda: self.remove_helper(volume))


@pytest.fixture
def make(tmp_path, monkeypatch):
    dump = tmp_path / "dump"
    dump.write_bytes(b"x")
    monkeypatch.setattr(dcms_backup, "open_package", lambda *_: ({"database": "dcms", "rows": {}}, dump))
    monkeypatch.setattr(dcms_backup.secrets, "token_hex", lambda _: "0a1b2c3d")
    monkeypatch.setattr(dcms_backup, "make_backup", lambda *_: tmp_path / "safety.zip")
    count = iter(range(10_000))

    def build(restored=False):
        env = tmp_path / f"{next(count)}.env"
        env.write_text("DCMS_DB_NAME=dcms\nDCMS_DB_ROOT_PASSWORD=kept\n", encoding="utf-8")
        world = World()
        tool = dcms_backup.Tool("dcms", env, world, home=tmp_path / "home")
        world.env_file = env
        real = tool.point_to
        monkeypatch.setattr(tool, "point_to", lambda volume: world.effect("settings", lambda: real(volume)))
        if restored:
            tool.restore(tmp_path / "package.zip", tmp_path / "out")
        world.steps = 0
        return tool, world

    return build


def check(tool, world):
    """The rules of the program, asked of what is there."""
    configured = tool.configured()
    assert configured in world.kept, "the settings name a volume that does not exist"
    assert "EMPTY" not in [volume["data"] for volume in world.kept.values()], "an empty database was created"
    assert world.mount in (None, configured), "the container is on another volume than the settings"
    assert SOURCE in world.kept, "the original volume was removed"
    for name, volume in world.kept.items():
        usable = volume["closed"] or name == configured or volume["data"] == "partial"
        assert usable or volume["data"] == "restored", f"{name} is open and not in use"
    if not world.kept[configured]["closed"]:
        assert world.kept[configured]["data"] != "partial", "an unfinished volume is in use"
    assert "DCMS_DB_ROOT_PASSWORD=kept" in tool.env_file.read_text(encoding="utf-8")
    assert not [number for number in world.given if number <= 5] and len(set(world.given)) == len(world.given), (
        f"an ID was given out twice: {world.given}"
    )


def interruptions(make, action, **options):
    """The state after a kill at every step of ``action``, until it runs to its end."""
    for step in range(200):
        tool, world = make(**options)
        world.kill_at = step
        try:
            action(tool)
        except Killed:
            world.kill_at = None
            check(tool, world)
            yield tool, world
            continue
        assert step > 4
        return
    raise AssertionError("the action never ended")


def restore(tool):
    return tool.restore(Path("package.zip"), tool.home.parent / "out")


@pytest.mark.tc("TC-BAK-014", "TC-BAK-016")
def test_restore_cut_off_anywhere_leaves_the_current_data_and_resume_reopens_it(make):
    for tool, world in interruptions(make, restore):
        assert tool.configured() == SOURCE and world.kept[SOURCE]["data"] == "current"
        if RESTORED in world.kept and not world.kept[RESTORED]["closed"]:
            with pytest.raises(dcms_backup.Failure, match="not finished"):
                tool.switch(RESTORED, True)
        tool.resume()
        check(tool, world)
        assert world.app_up and not world.kept[SOURCE]["closed"]


@pytest.mark.tc("TC-BAK-012", "TC-BAK-014", "TC-BAK-016")
@pytest.mark.parametrize("wanted", [RESTORED, SOURCE])
def test_switch_cut_off_anywhere_can_go_forward_or_back_and_loses_nothing(make, wanted):
    for tool, world in interruptions(make, lambda tool: tool.switch(RESTORED, True), restored=True):
        world.write()
        before = {name: volume["data"] for name, volume in world.kept.items()}
        if tool.configured() == wanted:
            tool.resume()
        else:
            tool.switch(wanted, True)
        check(tool, world)
        assert tool.configured() == world.mount == wanted and world.app_up
        assert {name: volume["data"] for name, volume in world.kept.items()} == before
        assert [name for name, volume in world.kept.items() if not volume["closed"]] == [wanted]


@pytest.mark.tc("TC-BAK-013", "TC-BAK-016")
def test_going_back_cut_off_anywhere_keeps_what_was_written_since(make):
    def there_and_back(tool):
        tool.switch(RESTORED, True)
        tool.world.write()
        tool.switch(SOURCE, True)

    for tool, world in interruptions(make, there_and_back, restored=True):
        written = world.kept[RESTORED]["data"]
        if tool.configured() == SOURCE:
            tool.resume()
        else:
            tool.switch(SOURCE, True)
        check(tool, world)
        assert world.kept[RESTORED] == {"closed": True, "data": written}
        assert world.kept[SOURCE] == {"closed": False, "data": "current"}


@pytest.mark.tc("TC-BAK-013", "TC-BAK-014", "TC-BAK-016")
def test_no_id_is_given_out_twice_however_often_and_wherever_a_switch_is_cut_off(make):
    """A page that was left open names an entry by its ID. No volume may give that ID to another entry."""

    def back_and_forth(tool):
        for target in (RESTORED, SOURCE, RESTORED, SOURCE):
            tool.switch(target, True)
            tool.world.write()
            tool.world.write()

    for tool, world in interruptions(make, back_and_forth, restored=True):
        tool.resume()
        world.write()
        for _ in range(2):
            tool.switch(RESTORED if tool.configured() == SOURCE else SOURCE, True)
            world.write()
            check(tool, world)


@pytest.mark.tc("TC-BAK-012", "TC-BAK-014")
def test_a_switch_that_cannot_carry_the_ids_over_changes_nothing(make):
    for step in ("start_helper", "raise"):
        tool, world = make(restored=True)
        world.fail = step
        with pytest.raises(dcms_backup.Failure, match=f"still name {SOURCE}. Go on with it: resume"):
            tool.switch(RESTORED, True)
        check(tool, world)
        assert tool.configured() == SOURCE and world.kept[RESTORED] == {"closed": True, "data": "restored"}
        tool.resume()
        assert world.app_up


@pytest.mark.tc("TC-BAK-014", "TC-BAK-016")
def test_the_helper_of_one_volume_is_never_that_of_another(tmp_path):
    installation = dcms_backup.Installation("dcms", tmp_path / "x.env", [])
    helpers = [installation._helper([], volume) for volume in (SOURCE, RESTORED, SOURCE)]
    assert helpers[0].project == helpers[2].project != helpers[1].project
    assert [helper.environment["DCMS_DB_VOLUME"] for helper in helpers] == [SOURCE, RESTORED, SOURCE]


class Counters:
    """The two statements of raise_counters, answered as MySQL does: a lower number is accepted too."""

    def __init__(self, **shown):
        self.shown, self.changes = shown, []

    def sql(self, statements):
        if statements.startswith("SET SESSION information_schema_stats_expiry = 0;"):
            return "".join(f"{name}\t{number}\n" for name, number in self.shown.items())
        for name, number in re.findall(r"ALTER TABLE `dcms`\.`(\w+)` AUTO_INCREMENT = (\d+);", statements):
            self.shown[name] = int(number)
            self.changes.append(name)
        return ""


@pytest.mark.tc("TC-BAK-013")
def test_counters_only_go_up_and_end_above_every_id_that_was_given_out():
    last_int = 2**32 - 1
    target = Counters(items=7, tags=40, brands=1, makers=last_int)
    dcms_backup.raise_counters(target, "dcms", {"items": 7, "tags": 12, "brands": 1, "makers": last_int})
    # 7 can be the last ID as well as the next one, so 8 is the first that is certainly free. A used-up column stays so.
    assert target.shown == {"items": 8, "tags": 40, "brands": 2, "makers": last_int + 1}
    assert "tags" not in target.changes

    deaf = Counters(items=1)
    deaf.changes = None
    deaf.sql = lambda statements, ask=deaf.sql: ask(statements) if statements.startswith("SET") else ""
    with pytest.raises(dcms_backup.Failure, match="did not accept"):
        dcms_backup.raise_counters(deaf, "dcms", {"items": 9})
    for issued in ({}, {"items": 1, "unknown": 1}):
        with pytest.raises(dcms_backup.Failure, match="same tables"):
            dcms_backup.raise_counters(Counters(items=1), "dcms", issued)


@pytest.mark.tc("TC-BAK-014")
def test_a_failed_restore_reopens_the_current_data_and_removes_only_its_own_volume(make, capsys):
    for step in ("close", "create", "load", "finish"):
        tool, world = make()
        world.fail = step
        with pytest.raises(dcms_backup.Failure, match=f"{step} failed"):
            restore(tool)
        check(tool, world)
        assert set(world.kept) == {SOURCE} and world.app_up and not world.kept[SOURCE]["closed"]
    # A clean-up that fails does not keep the owner from working.
    tool, world = make()
    world.fail = "load"
    world.remove_volume = lambda _: (_ for _ in ()).throw(dcms_backup.Failure("volume is in use"))
    with pytest.raises(dcms_backup.Failure, match="in use"):
        restore(tool)
    assert world.app_up and not world.kept[SOURCE]["closed"] and "load failed" in capsys.readouterr().err
    with pytest.raises(dcms_backup.Failure, match="not finished"):
        tool.switch(RESTORED, True)


@pytest.mark.tc("AC-01-22", "AC-01-23")
def test_no_new_volume_without_a_safety_backup_or_without_space(make, monkeypatch):
    def no_space(*_):
        raise dcms_backup.Failure("not enough free disk space")

    tool, world = make()
    monkeypatch.setattr(dcms_backup, "make_backup", no_space)
    with pytest.raises(dcms_backup.Failure, match="free disk space"):
        restore(tool)
    check(tool, world)
    assert set(world.kept) == {SOURCE} and world.app_up and not world.kept[SOURCE]["closed"]

    tool, world = make()
    world.free = 1000
    with pytest.raises(dcms_backup.Failure, match="new volume"):
        restore(tool)
    assert set(world.kept) == {SOURCE} and world.steps == 0


@pytest.mark.tc("TC-BAK-014")
def test_a_second_restore_that_fails_does_not_reopen_what_was_closed_before(make, monkeypatch):
    tool, world = make(restored=True)
    monkeypatch.setattr(dcms_backup.secrets, "token_hex", lambda _: "ffffffff")
    world.fail = "load"
    with pytest.raises(dcms_backup.Failure):
        restore(tool)
    assert world.kept[SOURCE]["closed"] and not world.app_up and set(world.kept) == {SOURCE, RESTORED}


@pytest.mark.tc("TC-BAK-012", "TC-BAK-014")
def test_a_switch_whose_application_does_not_start_says_how_to_go_back(make):
    tool, world = make(restored=True)
    world.fail = "start_app"
    with pytest.raises(dcms_backup.Failure, match=f"switch {SOURCE} --confirm"):
        tool.switch(RESTORED, True)
    check(tool, world)
    world.fail = None
    tool.switch(SOURCE, True)
    assert world.kept == {SOURCE: {"closed": False, "data": "current"}, RESTORED: {"closed": True, "data": "restored"}}


@pytest.mark.tc("TC-BAK-012", "TC-BAK-014")
def test_nothing_happens_without_confirmation_or_when_the_facts_disagree(make, capsys):
    tool, world = make(restored=True)
    with pytest.raises(SystemExit) as asked:
        tool.switch(RESTORED, False)
    assert asked.value.code == 3 and world.steps == 0
    world.kept["other_mysql_data"] = {"closed": True, "data": "x"}
    for target in ("dcms_mysql_absent", "other_mysql_data", SOURCE):
        with pytest.raises(dcms_backup.Failure):
            tool.switch(target, True)
    world.mount = RESTORED
    actions = [tool.resume, lambda: tool.switch(RESTORED, True), lambda: restore(tool)]
    for action in actions:
        with pytest.raises(dcms_backup.Failure, match="the settings name"):
            action()
    tool.status()
    assert "DIFFERS" in capsys.readouterr().out
    world.kept["owner-named"] = {"closed": False, "data": "x"}
    usual = tool.env_file.read_text(encoding="utf-8")
    tool.env_file.write_text(f"{usual}DCMS_DB_VOLUME=owner-named\n", encoding="utf-8")
    world.mount = "owner-named"
    for action in actions:
        with pytest.raises(dcms_backup.Failure, match="not one of this installation"):
            action()
    tool.env_file.write_text(usual, encoding="utf-8")
    world.mount = SOURCE
    world.others = {RESTORED: {"left-by-a-killed-restore"}}
    with pytest.raises(dcms_backup.Failure, match="in use by left-by"):
        tool.switch(RESTORED, True)
    world.others = {}
    world.mount = None
    del world.kept[SOURCE]
    for action in actions:
        with pytest.raises(dcms_backup.Failure, match="does not exist"):
            action()
    assert world.steps == 0


@pytest.mark.tc("TC-BAK-012", "TC-BAK-014")
def test_a_database_that_starts_on_another_volume_is_neither_opened_nor_saved(make, capsys, monkeypatch):
    tool, world = make(restored=True)
    world.mount = None
    world.start_database = lambda: setattr(world, "mount", RESTORED)
    with pytest.raises(dcms_backup.Failure, match="instead of"):
        tool.resume()
    assert world.kept[SOURCE]["closed"] and world.kept[RESTORED]["closed"] and world.steps == 0

    world.mount, world.kept[SOURCE]["closed"] = None, False
    monkeypatch.setattr(dcms_backup.secrets, "token_hex", lambda _: "ffffffff")
    monkeypatch.setattr(dcms_backup, "make_backup", lambda *_: pytest.fail("a backup of the wrong database"))
    with pytest.raises(dcms_backup.Failure, match="docker compose down"):
        restore(tool)
    assert "instead of" in capsys.readouterr().err
    assert set(world.kept) == {SOURCE, RESTORED} and world.kept[RESTORED]["closed"]


@pytest.mark.tc("TC-BAK-012")
def test_only_the_volume_line_of_the_settings_changes(make):
    tool, _ = make()
    tool.env_file.write_text("A=1\nDCMS_DB_VOLUME=old\n# note\n export DCMS_DB_VOLUME = x\nB=x=y\n", encoding="utf-8")
    dcms_backup.Tool.point_to(tool, "new")
    assert tool.env_file.read_text(encoding="utf-8") == "A=1\n# note\nB=x=y\nDCMS_DB_VOLUME=new\n"
    assert not list(tool.env_file.parent.glob(".env.partial*"))


@pytest.mark.tc("TC-BAK-012")
@pytest.mark.parametrize(
    ("text", "closed"),
    [
        ("", False),
        (json.dumps({"Version": 2, "mysql_dynamic_variables": {"read_only": {"Value": "ON"}}}), True),
        (json.dumps({"Version": 2, "mysql_dynamic_variables": {"read_only": {"Value": "OFF"}}}), False),
        (json.dumps({"Version": 2}), False),
        ("{", None),
        ("[1]", None),
    ],
)
def test_the_mark_is_read_from_the_volume_and_a_damaged_one_is_not_guessed(monkeypatch, tmp_path, text, closed):
    installation = dcms_backup.Installation("dcms", tmp_path / "x.env", [])
    monkeypatch.setattr(installation.current, "database_service", lambda: {"image": "mysql"})
    monkeypatch.setattr(dcms_backup, "docker", lambda *_: text)
    if closed is None:
        with pytest.raises(dcms_backup.Failure, match="cannot be read"):
            installation.closed(SOURCE)
    else:
        assert installation.closed(SOURCE) is closed


@pytest.mark.tc("TC-BAK-012")
def test_only_the_regular_database_container_may_hold_the_volume(monkeypatch, tmp_path):
    def answer(*args):
        assert args[:2] in (("ps", "-a"), ("ps", "--no-trunc"))
        return "id1\n" if args[1] == "-a" else "id1 dcms-db-1\nid2 dcms-db-run-0a1b\n"

    monkeypatch.setattr(dcms_backup, "docker", answer)
    assert dcms_backup.Installation("dcms", tmp_path / "x.env", []).users(SOURCE) == {"dcms-db-run-0a1b"}


@pytest.mark.tc("TC-BAK-016")
def test_one_maintenance_command_at_a_time_for_an_installation(tmp_path):
    first = dcms_backup.Tool("dcms", tmp_path / "test.env", None, home=tmp_path / "home")
    second = dcms_backup.Tool("dcms", tmp_path / "other.env", None, home=tmp_path / "home")
    with first.exclusive(), pytest.raises(dcms_backup.Failure, match="another maintenance command"), second.exclusive():
        pass
    with second.exclusive():
        pass


@pytest.mark.tc("TC-BAK-014", "AC-01-22")
def test_the_next_command_removes_what_a_killed_one_left_and_nothing_else(tmp_path, capsys, monkeypatch):
    folder = tmp_path / "out"
    of_another = folder / "dcms-work-0123456789abcdef"
    of_another.mkdir(parents=True)
    tool = dcms_backup.Tool("dcms", tmp_path / "test.env", None, home=tmp_path / "home")
    killed = tool.work_folder(folder)
    work = killed.__enter__()  # and never left, as when the process is gone
    (work / "backup-1").mkdir()
    (work / "backup-1" / "dump.sql").write_bytes(b"x")
    assert work.parent == folder

    with monkeypatch.context() as patch:

        def busy(_):
            raise PermissionError

        patch.setattr(dcms_backup.shutil, "rmtree", busy)
        with tool.exclusive(), tool.work_folder(folder) as second:
            assert work.exists() and str(work) in capsys.readouterr().err
        assert tool.noted() == [str(work), str(second)]
    away = folder.rename(tmp_path / "disk not connected")
    with tool.exclusive():
        assert "not there" in capsys.readouterr().err and tool.note.exists()
    away.rename(folder)
    with tool.exclusive():
        assert list(folder.iterdir()) == [of_another] and not tool.note.exists()

    # A damaged note never names anything but a folder of this program.
    tool.write_note([str(folder)])
    with tool.exclusive():
        assert of_another.exists() and not tool.note.exists()
    tool.note.write_bytes(b"\xff\xfe")
    with tool.exclusive():
        assert "cannot be used" in capsys.readouterr().err
    with pytest.raises(ValueError), tool.work_folder(folder):
        raise AssertionError("work began without a note of its folder")
    assert list(folder.iterdir()) == [of_another]
    tool.note.unlink()
    with pytest.raises(KeyError), tool.work_folder(folder) as work:
        raise KeyError
    assert not work.exists()
