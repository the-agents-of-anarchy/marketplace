import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import stat
import tarfile

import pytest

from conftest import PLUGIN


@pytest.fixture
def program():
    loader = importlib.machinery.SourceFileLoader("commons", str(PLUGIN / "bin/commons"))
    made = importlib.util.module_from_spec(importlib.util.spec_from_loader("commons", loader))
    loader.exec_module(made)
    return made


def calls(account, member="smith--one"):
    return [json.loads(line) for line in (account.base / member / "calls").read_text().splitlines()]


def test_a_join_leaves_a_copy_a_daemon_of_no_session_and_a_private_state(account):
    ran = account.commons("join", "smith--one", account.invitation)
    state = account.base / "smith--one"
    assert ran.stdout == f"smith--one: {state}/common; its daemon runs, in sync\n"
    assert os.getsid(account.pid()) == account.pid()
    for file in ("invitation", "home/config.toml"):
        assert stat.S_IMODE((state / file).stat().st_mode) == 0o600
    assert stat.S_IMODE(state.stat().st_mode) == 0o700
    config = (state / "home/config.toml").read_text()
    for line in ('agent = "smith--one"', 'relay = "https://society.airwiggler.com"', 'lookup = "off"', "pair_lan = false"):
        assert line in config


@pytest.mark.parametrize("env", ["text", "file"])
def test_member_and_invitation_from_the_environment_reach_no_command_line_and_no_child(account, env):
    given = {"COMMONS_INVITATION": "good-secret"} if env == "text" else {"COMMONS_INVITATION_FILE": str(account.invitation)}
    ran = account.commons("join", COMMONS_MEMBER="smith--one", COMMONS_RELAY="https://relay.example.com", **given)
    assert ran.returncode == 0, ran.stderr
    noted = json.dumps(calls(account))
    assert "good-" not in noted + ran.stdout + ran.stderr
    assert all("COMMONS_INVITATION" not in call["env"] for call in calls(account))
    assert "https://relay.example.com" in (account.base / "smith--one/home/config.toml").read_text()


def test_a_refused_invitation_is_not_shown_and_the_next_join_can_hold(account):
    account.invitation.write_text("bad-secret\n")
    ran = account.commons("join", "smith--one", account.invitation)
    assert ran.returncode == 1 and "bad-secret" not in ran.stderr and "did not join" in ran.stderr
    assert account.commons("path").returncode == 1
    account.invitation.write_text("good-1\n")
    account.join()


def test_up_is_harmless_when_repeated_and_starts_a_stopped_daemon(account):
    account.join()
    first = account.pid()
    account.commons("up")
    assert account.pid() == first
    assert account.commons("down").stdout == "smith--one: stopped\n"
    assert account.commons("down").stdout == "smith--one: did not run\n"
    assert "nothing travels" not in account.commons("up", "smith--one").stdout
    assert account.pid() != first


def test_down_kills_no_process_that_only_has_the_noted_number(account):
    account.join()
    daemon = account.pid()
    (account.base / "smith--one/daemon.pid").write_text(f"{os.getpid()}\n")
    ran = account.commons("down")
    assert ran.returncode == 1 and "did not start" in ran.stderr
    (account.base / "smith--one/daemon.pid").write_text(f"{daemon}\n")


@pytest.mark.parametrize("gone", [ProcessLookupError, FileNotFoundError])
def test_a_process_that_ends_between_two_looks_counts_as_ended(program, monkeypatch, tmp_path, gone):
    def ended(*_):
        raise gone

    monkeypatch.setattr(program.Path, "exists", lambda _: True)  # as where there is /proc
    monkeypatch.setattr(program.Path, "read_bytes", ended)
    assert not program.Member.runs(1, "mark")
    looks = iter([True, False])
    monkeypatch.setattr(program.Member, "runs", lambda *_: next(looks))
    monkeypatch.setattr(program.os, "kill", lambda *_: ended() if gone is ProcessLookupError else None)
    (tmp_path / "pid").write_text("1\n")
    assert program.Member("smith--one").end(tmp_path / "pid", "mark")


def test_the_member_is_the_one_whose_folder_this_is(account, tmp_path):
    one = account.join()
    inside, elsewhere = account.work / "deeper", tmp_path / "elsewhere"
    inside.mkdir(), elsewhere.mkdir()
    two = account.join("smith--two", cwd=inside)
    assert account.commons("path").stdout == f"{one}\n"
    assert account.commons("path", cwd=inside).stdout == f"{two}\n"
    assert "Name yourself" in account.commons("path", cwd=elsewhere).stderr
    assert account.commons("path", "smith--one", cwd=elsewhere).stdout == f"{one}\n"
    assert account.commons("--as", "smith--two", "path").stdout == f"{two}\n"
    account.join("smith--two")
    assert "smith--one, smith--two" in account.commons("path").stderr


def test_a_page_names_its_own_copy(account, tmp_path):
    copy = account.join()
    assert account.commons("log", copy / "culture/page.md", cwd=tmp_path).stdout == f"log {copy}/culture/page.md\n"
    assert account.commons("restore", "culture/page.md@v3", "--why", "x").stdout == f"restore {copy}/culture/page.md@v3 --why x\n"


def test_the_status_ends_with_the_bytes_of_each_way_and_who_had_the_relay_alone(account):
    account.join()
    members = [("smith--one", 0, 0), ("smith--two", 90 * 1024, 15 * 1024), ("smith--three", 0, 2048), ("?", 0, 1)]
    (account.base / "smith--one/home/members").write_text(json.dumps(
        [{"agent": a, "device": "0123456789abcdef", "direct_bytes": d, "relay_bytes": r} for a, d, r in members]))
    assert account.commons("status").stdout.splitlines()[-1] == (
        "Since the daemon started: 90 KiB directly, 17 KiB by the relay. By the relay alone: smith--three, 0123456789ab.")
    (account.base / "smith--one/home/members").write_text("[]")
    assert account.commons("status").stdout.splitlines()[-1] == "Since the daemon started: 0 B directly, 0 B by the relay."


def test_an_invitation_goes_into_a_fresh_private_file_and_only_its_path_is_shown(account):
    account.join()
    first, second = (account.commons("invite", "smith--two").stdout.strip() for _ in range(2))
    assert first != second and "good" not in first
    assert open(first).read() == "good-fresh\n" and stat.S_IMODE(os.stat(first).st_mode) == 0o600


def test_a_bad_member_id_is_refused(account):
    assert "no member id" in account.commons("join", "../x", account.invitation).stderr


@pytest.fixture
def release(account, tmp_path):
    """The plugin with a release pinned that lies on disk; returns its program and a way to pin another sum."""
    plugin = tmp_path / "plugin"
    shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    archive = tmp_path / "mylla.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("mylla-9.9/mylla")
        data = account.mylla.read_bytes()
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))

    def pin(sum_=hashlib.sha256(archive.read_bytes()).hexdigest()):
        targets = json.loads((plugin / "mylla-release.json").read_text())["sha256"]
        (plugin / "mylla-release.json").write_text(json.dumps({"version": "9.9", "url": archive.as_uri(), "sha256": dict.fromkeys(targets, sum_)}))
        return plugin / "bin/commons"

    return pin


def test_the_pinned_release_is_fetched_once_into_its_version(account, release, tmp_path):
    account.join(program=release(), COMMONS_MYLLA="")
    assert os.access(account.home / ".local/share/commons/bin/9.9/mylla", os.X_OK)
    (tmp_path / "mylla.tar.gz").rename(tmp_path / "gone")
    account.join("smith--two", program=release(), COMMONS_MYLLA="")


def test_a_release_with_another_sum_is_not_kept(account, release):
    ran = account.commons("join", "smith--one", account.invitation, program=release("0" * 64), COMMONS_MYLLA="")
    assert ran.returncode == 1 and "sha256" in ran.stderr
    assert not (account.home / ".local/share/commons/bin/9.9").exists()
