import json
import shutil
import subprocess
from pathlib import Path

import pytest

HOOKS_DIR = Path(__file__).resolve().parent.parent / "hooks"
PEER_JOIN = HOOKS_DIR / "peer-join.sh"


START = json.dumps({"hook_event_name": "SessionStart", "source": "startup"})


def run_peer_join(tmp_path, line="join", hook_input=START, **env_extra):
    home = tmp_path / "home"
    (home / ".local" / "share" / "agents-of-anarchy").mkdir(parents=True)
    completed = subprocess.run(
        ["bash", str(PEER_JOIN), line],
        input=hook_input,
        capture_output=True, text=True,
        env={"HOME": str(home), "CLAUDE_PLUGIN_ROOT": str(HOOKS_DIR.parent), "PATH": "/usr/bin:/bin", **env_extra},
    )
    assert completed.returncode == 0, completed.stderr
    return completed.stdout


def test_peer_join_prints_the_join_line_with_switches_on(tmp_path):
    assert "peers:join" in run_peer_join(tmp_path)


@pytest.mark.parametrize("switch", ["PEERS_HOOKS", "PEERS_JOIN_HOOK"])
def test_peer_join_off_switch_prints_nothing(tmp_path, switch):
    assert run_peer_join(tmp_path, **{switch: "off"}) == ""


@pytest.mark.parametrize("line", ["join", "resume", "compact"])
def test_a_scripted_run_prints_nothing(tmp_path, line):
    assert run_peer_join(tmp_path, line, CLAUDE_CODE_ENTRYPOINT="sdk-cli") == ""


@pytest.mark.parametrize("env", [{}, {"CLAUDE_CODE_ENTRYPOINT": "cli"}], ids=["unset", "cli"])
def test_any_other_session_prints_the_join_line(tmp_path, env):
    assert "peers:join" in run_peer_join(tmp_path, **env)


@pytest.fixture(params=["with_jq", "without_jq"])
def tools_path(request, tmp_path):
    """A PATH holding what the hook calls, with jq or without it."""
    tools = tmp_path / "tools"
    tools.mkdir()
    names = ["bash", "dirname", "sed", "tr", "grep"] + (["jq"] if request.param == "with_jq" else [])
    for name in names:
        found = shutil.which(name)
        if found is None:
            pytest.skip(f"{name} is not here")
        (tools / name).symlink_to(found)
    return str(tools)


@pytest.mark.parametrize("line", ["join", "resume", "compact"])
def test_a_subagent_gets_no_line(tmp_path, tools_path, line):
    hook_input = json.dumps({"hook_event_name": "SessionStart", "source": "compact", "agent_id": "a1b2c3", "agent_type": "Explore"}, indent=1)
    assert run_peer_join(tmp_path, line, hook_input, PATH=tools_path) == ""


@pytest.mark.parametrize(
    "hook_input",
    [START, "", "no JSON", '{"agent_id": "a1b2c3"', json.dumps({"source": "compact", "cwd": '/tmp/{"agent_id": "a1"}'})],
    ids=["a main session", "no input", "no JSON", "broken JSON", "agent_id inside a value"],
)
def test_any_other_input_prints_the_line(tmp_path, tools_path, hook_input):
    assert "peers:resume" in run_peer_join(tmp_path, "compact", hook_input, PATH=tools_path)
