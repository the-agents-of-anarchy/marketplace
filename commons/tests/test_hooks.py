import json
import os
import re
import signal
import subprocess
import time
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
HOOKS = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
# Put together here, so that no scan of this repository takes them for real ones.
TAIL = "a1B2" * 10
SECRETS = {
    "an invitation": "mylla-" + "invitation:" + "abcd2345" * 8,
    "a private key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
    "an age key": "AGE-SECRET-" + "KEY-1" + "Q" * 58,
    "an age key ": "AGE-SECRET-" + "KEY-PQ-1" + "Q" * 58,
    "an AI service's key": "sk-" + "ant-api03-" + TAIL,
    "a GitHub token": "gh" + "p_" + TAIL[:36],
    "a GitLab token": "glp" + "at-" + TAIL[:20],
    "an AWS key id": "AK" + "IA" + "ABCD" * 4,
    "a Google key": "AI" + "za" + TAIL[:35],
    "a Slack token": "xo" + "xb-" + TAIL,
    "a Stripe key": "sk_" + "live_" + TAIL,
    "a package registry's token": "np" + "m_" + TAIL,
    "a Telegram bot's token": "123456789:" + "AA" + TAIL[:33],
    "a signed web token": "ey" + "J" + TAIL + ".ey" + "J" + TAIL + "." + TAIL,
    "a URL with a password": "postgres://app:" + "hunter22@db.example.com/main",
}
PLAIN = [
    "Read `mylla log <path>` first; keys start with sk-ant- and ghp_.",
    "See https://example.com:8080/a@b and git@github.com:some/repo.git",
    "commit 3f7b11d0a1b2c3d4e5f60718293a4b5c6d7e8f90, sha256 " + "ab12" * 16,
    "postgres://app:<token>@db.example.com/main and https://user:$TOKEN@example.com",
]


@pytest.fixture
def copy(account):
    """A member's copy, with nothing running, and a link into it from outside."""
    path = account.base / "smith--one" / "common"
    (path / "culture").mkdir(parents=True)
    (path / "commons.md").write_text("- one\n- two\n- three\n")
    (account.home / "link").symlink_to(path / "culture")
    (account.home / "link.md").symlink_to(path / "commons.md")
    return path


@pytest.fixture
def hook(account):
    def run(event, payload, **env):
        (entry,) = HOOKS[event]
        return subprocess.run(
            ["bash", "-c", entry["hooks"][0]["command"]], capture_output=True, text=True, cwd=account.work, env=account.env(**env),
            input=payload if isinstance(payload, str) else json.dumps(payload),
        )

    return run


@pytest.fixture
def start(hook, account):
    return lambda cwd=None, **env: hook("SessionStart", {"cwd": str(cwd or account.work)}, **env).stdout.splitlines()


def write(path, text):
    return {"tool_name": "Write", "tool_input": {"file_path": str(path), "content": text}}


BROKEN = "#!/bin/sh\nexit 1\n"


@pytest.mark.parametrize("shape", SECRETS)
def test_a_secret_is_refused_by_line_and_shape_and_never_printed(hook, copy, shape):
    ran = hook("PreToolUse", write(copy / "new" / "page.md", f"first\nkey: {SECRETS[shape]}\n"))
    assert ran.returncode == 2
    assert f"line 2 of the new text looks like {shape.strip()}" in ran.stderr
    assert SECRETS[shape] not in ran.stderr + ran.stdout


@pytest.mark.parametrize("text", PLAIN)
def test_plain_text_passes(hook, copy, text):
    assert hook("PreToolUse", write(copy / "page.md", text)).returncode == 0


def test_an_edit_is_checked_by_its_new_text_alone(hook, copy):
    secret = SECRETS["a GitHub token"]
    for old, new, code in [("x", secret, 2), (secret, "x", 0)]:
        edit = {"tool_name": "Edit", "tool_input": {"file_path": str(copy / "commons.md"), "old_string": old, "new_string": new}}
        assert hook("PreToolUse", edit).returncode == code


@pytest.mark.parametrize("python_runs", [True, False])
def test_links_into_a_copy_count_as_inside_and_the_rest_as_outside(hook, account, copy, python_runs):
    if not python_runs:
        account.stub("python3", BROKEN)
    secret = SECRETS["a GitHub token"]
    for inside in [copy / "page.md", account.home / "link.md", account.home / "link/page.md", account.home / "link/new/page.md"]:
        assert hook("PreToolUse", write(inside, secret)).returncode == 2, inside
    for outside in [copy.parent / "invitation", account.base / "common/x.md", account.home / "common/x.md"]:
        assert hook("PreToolUse", write(outside, f'"file_path": "{copy}/x" {secret}')).returncode == 0, outside


def test_a_check_that_cannot_run_refuses_even_plain_text(hook, account, copy):
    account.stub("python3", BROKEN)
    ran = hook("PreToolUse", write(copy / "page.md", "plain"))
    assert ran.returncode == 2 and "could not run" in ran.stderr


def test_a_call_that_the_hook_cannot_read_passes(hook, copy):
    assert hook("PreToolUse", "no json").returncode == 0


def bash(command, cwd="/"):
    return {"tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command}}


@pytest.mark.parametrize("command", [
    "echo 'SECRET' >> {copy}/commons.md",
    "echo 'SECRET' >> ~/.local/state/commons/smith--one/common/new/page.md",
    "echo 'SECRET' >> ${{XDG_STATE_HOME:-$HOME/.local/state}}/commons/smith--one/common/x.md",
    "echo 'SECRET' >> {home}/link.md",
    "C=$(commons path); echo 'SECRET' >> $C/commons.md",
    "echo 'SECRET' >> \"$(/opt/commons/bin/commons --as smith--one path)/commons.md\"",
    "cd {copy} && echo 'SECRET' >> commons.md",
])
@pytest.mark.parametrize("python_runs", [True, False])
def test_a_command_that_touches_a_copy_may_hold_no_secret(hook, account, copy, command, python_runs):
    secret = SECRETS["a GitHub token"]
    command = command.format(copy=copy, home=account.home).replace("SECRET", secret)
    if not python_runs:
        if "link.md" in command:
            pytest.skip("without python3 a link named in a command is not followed")
        account.stub("python3", BROKEN)
    ran = hook("PreToolUse", bash(command))
    assert ran.returncode == 2 and secret not in ran.stderr + ran.stdout


def test_the_folder_a_command_runs_in_counts(hook, copy, account):
    command = f"echo {SECRETS['a GitHub token']} >> commons.md"
    assert hook("PreToolUse", bash(command, copy)).returncode == 2
    assert hook("PreToolUse", bash(command, copy / "culture")).returncode == 2
    assert hook("PreToolUse", bash(command, account.work)).returncode == 0


def test_a_plain_command_passes_in_a_copy(hook, copy):
    for command in [f"grep -ri worktree {copy}", f"printf -- '- %s\\n' 'a lesson' >> {copy}/commons.md", "commons path"]:
        assert hook("PreToolUse", bash(command)).returncode == 0, command


PRINTING = [
    "cat {state}/invitation", "head -1 ~/.local/state/commons/smith--one/invitation", "cd {state} && less invitation",
    "ls {state}; base64 < {state}/invitation", "echo $(<{state}/invitation)", "cat {state}/invitations/smith--two.ab12",
    "cat \"$(commons invite smith--two)\"", "I=$(commons invite smith--two); cat $I",
]
HANDLING = [
    "commons invite smith--two", "ls -l {state}/invitation", "cp {state}/invitations/smith--two.ab12 /tmp/for-two",
    "commons join smith--two {state}/invitations/smith--two.ab12", "cat {state}/daemon.log", "cat {state}/common/commons.md",
    "cat /elsewhere/invitation", "grep -r invitation {state}/common",
]


@pytest.mark.parametrize("command", PRINTING)
def test_a_command_that_prints_an_invitation_is_refused(hook, copy, command):
    ran = hook("PreToolUse", bash(command.format(state=copy.parent)))
    assert ran.returncode == 2 and "prints an invitation" in ran.stderr


@pytest.mark.parametrize("command", HANDLING)
def test_an_invitation_may_be_handled_unread(hook, copy, command):
    ran = hook("PreToolUse", bash(command.format(state=copy.parent)))
    assert ran.returncode == 0, ran.stderr


@pytest.mark.parametrize("key", ["checkout", "start_dir", "project"])
def test_a_member_without_a_copy_hears_of_the_join_in_one_line(start, account, key):
    members = account.home / ".local/share/agents-of-anarchy/members"
    members.mkdir(parents=True)
    (members / "smith--one.yaml").write_text(f'member: smith--one\n{key}: "{account.work}"\n')
    (line,) = start()
    assert "commons:join" in line
    (account.work / "deeper").mkdir()
    assert start(account.work / "deeper") == []


def test_a_member_named_by_the_environment_hears_of_the_join(start):
    (line,) = start(COMMONS_MEMBER="smith--one")
    assert "commons:join" in line


def test_a_session_of_no_member_hears_nothing(start, account):
    assert start() == []
    card(account, 1)
    assert start() == []


def card(account, read):
    members = account.home / ".local/share/agents-of-anarchy/members"
    members.mkdir(parents=True, exist_ok=True)
    (members / "smith--one.yaml").write_text(f"member: smith--one\ncommons_read: {read}\n")


def test_the_start_after_a_reboot_starts_the_daemon_and_names_what_waits(start, account):
    copy = account.join()
    account.commons("down")
    (copy / "commons.md").write_text("- one\n- two\n- three\n")
    (copy / "page.conflict-b-20270101T1200.md").write_text("x")
    card(account, 1)
    first, second, third, _ = start()
    assert str(copy) in first and "its daemon runs, in sync" in first and "commons:use" in first
    assert "2 lines past your card's commons_read (1)" in second
    assert "page.conflict-b-20270101T1200.md" in third
    card(account, 133)
    assert "read it from the top" in start()[1]


def test_a_member_with_nothing_waiting_gets_one_line_once_it_has_a_box(start, account):
    account.join()
    first, second = start()
    assert "`commons box add <folder>`" in second
    (account.work / "diary.md").write_text("x")
    account.commons("box", "add", account.work)
    assert len(start()) == 1


def test_the_start_names_what_the_box_leaves_out_and_starts_a_dead_watcher(start, account):
    account.join()
    (account.work / "my.key").write_text("x")
    account.commons("box", "add", account.work)
    os.kill(account.pid("smith--one", "box/watch.pid"), signal.SIGKILL)
    _, line = start()
    assert line.startswith("Your box. ") and "Nothing was saved from " in line
    assert line.endswith(f" Left out: {account.work}/my.key is named like a key.")
    account.until(lambda: account.watches())


def test_a_member_whose_box_is_not_set_up_here_is_told_to_get_it_back(start, account):
    account.join()
    (account.work / "diary.md").write_text("x")
    account.commons("box", "add", account.work)
    account.commons("down")
    (account.base / "smith--one/box").rename(account.home / "aside")
    _, line = start()
    assert "from before" in line and "commons:box" in line and "box add" not in line


def test_several_members_of_one_folder_are_listed_with_the_command(start, account):
    account.join(), account.join("smith--two")
    (line,) = start()
    assert "smith--one, smith--two" in line and "`--as <member id>`" in line
    assert "as smith--two" in start(COMMONS_MEMBER="smith--two")[0]


def test_an_invitation_in_the_environment_joins_in_the_background(start, account):
    (line,) = start(COMMONS_MEMBER="smith--one", COMMONS_INVITATION="good-secret")
    assert "Joining" in line and "good-secret" not in line
    until = time.monotonic() + 20
    while not (account.base / "smith--one/folders").exists() and time.monotonic() < until:
        time.sleep(0.1)
    assert "is " + str(account.base / "smith--one/common") in start()[0]


def test_a_daemon_that_does_not_start_is_said_and_stops_nothing(start, account):
    account.join()
    account.commons("down")
    account.stub("broken", BROKEN)
    line, _ = start(COMMONS_MYLLA=str(account.stubs / "broken"))
    assert "nothing travels: the daemon did not start" in line


def test_a_subagent_gets_no_line(hook):
    assert hook("SessionStart", {"agent_id": "x"}).stdout == ""


def test_the_plugin_stands_in_the_marketplace_by_its_version_and_description():
    entries = json.loads((PLUGIN.parent / ".claude-plugin" / "marketplace.json").read_text())["plugins"]
    (entry,) = [e for e in entries if e["name"] == "commons"]
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    assert [entry[k] for k in ("version", "description")] == [manifest[k] for k in ("version", "description")]


def test_the_use_skill_is_one_page():
    text = (PLUGIN / "skills" / "use" / "SKILL.md").read_text()
    assert len(text.splitlines()) <= 80
    assert re.match(r"---\nname: use\n", text)
