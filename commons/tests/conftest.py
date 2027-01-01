import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
MODE = 0o755


class Account:
    """An account of its own on a machine: a home, a folder to stand in, a stand-in `mylla`, and nobody's copy yet."""

    def __init__(self, tmp_path):
        self.home = tmp_path / "home"
        self.work = tmp_path / "work"
        self.stubs = tmp_path / "stubs"
        for folder in (self.home, self.work, self.stubs):
            folder.mkdir()
        self.mylla = tmp_path / "mylla"
        self.mylla.write_text(f"#!{sys.executable}\n" + (PLUGIN / "tests" / "stand_in_mylla.py").read_text())
        self.mylla.chmod(MODE)
        self.base = self.home / ".local/state/commons"
        self.bases = [self.base]  # one for each machine that a test makes
        programs = self.home / ".local/share/commons/bin" / json.loads((PLUGIN / "age-release.json").read_text())["version"]
        programs.mkdir(parents=True)
        for name in ("age", "age-keygen"):
            (programs / name).write_text(f"#!{sys.executable}\n" + (PLUGIN / "tests" / "stand_in_age.py").read_text())
            (programs / name).chmod(MODE)
        self.invitation = tmp_path / "invitation"
        self.invitation.write_text("good-1\n")

    def env(self, **more):
        own = {"HOME": str(self.home), "PATH": f"{self.stubs}:{os.environ['PATH']}", "COMMONS_MYLLA": str(self.mylla),
               "CLAUDE_PLUGIN_ROOT": str(PLUGIN), **more}
        return {k: v for k, v in own.items() if v}

    def commons(self, *words, cwd=None, program=PLUGIN / "bin/commons", **env):
        return subprocess.run([str(program), *map(str, words)], capture_output=True, text=True, cwd=cwd or self.work, env=self.env(**env))

    def join(self, member="smith--one", **more):
        ran = self.commons("join", member, self.invitation, **more)
        assert ran.returncode == 0, ran.stderr
        return self.base / member / "common"

    def pid(self, member="smith--one", noted="daemon.pid"):
        return int((self.base / member / noted).read_text())

    def watches(self, member="smith--one"):
        """The number of the process that watches over the member's box, if it runs."""
        noted = self.base / member / "box/watch.pid"
        shown = subprocess.run(["ps", "-ww", "-p", noted.read_text().strip(), "-o", "command="], capture_output=True, text=True).stdout if noted.is_file() else ""
        return self.pid(member, "box/watch.pid") if f"box watch {self.base / member}" in shown else None

    @staticmethod
    def until(holds, seconds=20):
        end = time.monotonic() + seconds
        while not holds():
            assert time.monotonic() < end, "it did not come to hold"
            time.sleep(0.05)

    def stub(self, name, script):
        (self.stubs / name).write_text(script)
        (self.stubs / name).chmod(MODE)


@pytest.fixture
def account(tmp_path):
    made = Account(tmp_path)
    yield made
    for noted in [found for base in made.bases for shape in ("*/box/watch.pid", "*/daemon.pid") for found in base.glob(shape)]:
        shown = subprocess.run(["ps", "-ww", "-p", noted.read_text().strip(), "-o", "command="], capture_output=True, text=True).stdout
        if str(tmp_path) in shown:
            os.kill(int(noted.read_text()), signal.SIGTERM)
