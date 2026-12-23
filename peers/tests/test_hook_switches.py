import json
import subprocess
from pathlib import Path

import pytest

HOOKS_DIR = Path(__file__).resolve().parent.parent / "hooks"
PEER_JOIN = HOOKS_DIR / "peer-join.sh"


def run_peer_join(tmp_path, **env_extra):
    home = tmp_path / "home"
    (home / ".local" / "share" / "agents-of-anarchy").mkdir(parents=True)
    completed = subprocess.run(
        ["bash", str(PEER_JOIN), "join"],
        input=json.dumps({"hook_event_name": "SessionStart", "source": "startup"}),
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
