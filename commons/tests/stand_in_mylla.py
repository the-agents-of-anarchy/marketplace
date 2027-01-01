#!/usr/bin/env python3
"""Stands in for `mylla`: a daemon that only stays alive, and the answers `commons` reads. Notes each call in <home>/calls."""

import json
import os
import signal
import sys
from pathlib import Path

words = sys.argv[1:]
home = Path(words[1])
words = words[2:]
as_json = words[:1] == ["--json"]
command, *rest = words[as_json:]
alive, joined = home / "alive", home / "joined"
with open(home.parent / "calls", "a") as calls:
    calls.write(json.dumps({"words": words, "env": sorted(k for k in os.environ if "INVITATION" in k or k.startswith("MYLL"))}) + "\n")


def answers():
    try:
        os.kill(int(alive.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


if command == "daemon":
    alive.write_text(str(os.getpid()))
    signal.pause()
if not answers():
    sys.exit("no daemon answers")
if command == "status":
    members = json.loads((home / "members").read_text()) if (home / "members").exists() else []
    folders = [{"in_sync": not (home / "not-in-sync").exists(), "members": members}] if joined.exists() else []
    print(json.dumps({"folders": folders}) if as_json else f"{len(folders)} folders")
elif command == "join":
    invitation = Path(rest[1]).read_text().strip()
    if not invitation.startswith("good"):
        sys.exit(f"nobody took {invitation}")
    Path(rest[2]).mkdir()
    (Path(rest[2]) / "README.md").write_text("# What lies where\n")
    joined.touch()
elif command == "invitation":
    Path(rest[1]).write_text("good-fresh\n")
else:
    print(command, *rest)
