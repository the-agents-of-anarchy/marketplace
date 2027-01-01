"""Starts the copy and the box of the member that this session is, and says where the copy is, how both stand, and what waits."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROGRAM = Path(__file__).resolve().parent.parent / "bin" / "commons"
CONFLICTS_NAMED = 3
BOX_TROUBLES_NAMED = 3

sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("commons", str(PROGRAM))
commons = importlib.util.module_from_spec(importlib.util.spec_from_loader("commons", loader))
loader.exec_module(commons)


def in_the_background(member: commons.Member, *words: str) -> None:
    member.state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(member.state / "join.log", "a") as log:
        subprocess.Popen([sys.executable, str(PROGRAM), "--as", member.id, *words], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


def cards() -> Path:
    root = os.environ.get("AGENTS_OF_ANARCHY_ROOT") or commons.xdg("XDG_DATA_HOME", "~/.local/share") / "agents-of-anarchy"
    return Path(root) / "members"


def a_card_names(folder: Path) -> bool:
    """Whether some member's card has this folder as its own; a session elsewhere is no member's and hears nothing."""
    return any(
        Path(place.strip("\"'")).resolve() == folder
        for card in cards().glob("*.yaml")
        for place in re.findall(r"^(?:checkout|start_dir|project): *(.+?) *$", card.read_text(errors="replace"), re.M)
    )


def unread(member: commons.Member) -> str | None:
    intake = member.copy / "commons.md"
    if not intake.is_file():
        return None
    lines = len(intake.read_text(errors="replace").splitlines())
    card = cards() / f"{member.id}.yaml"
    found = re.search(r"^commons_read: *(\d+)", card.read_text(errors="replace"), re.M) if card.is_file() else None
    if not found:
        return f"commons.md has {lines} lines."
    read = int(found[1])
    if read > lines:
        return f"commons.md has {lines} lines, fewer than your card's commons_read ({read}): read it from the top."
    return f"commons.md has {lines - read} lines past your card's commons_read ({read})." if lines > read else None


def conflicts(member: commons.Member) -> str | None:
    names = sorted(
        os.path.relpath(os.path.join(folder, name), member.copy)
        for folder, _, files in os.walk(member.copy) for name in files if ".conflict-" in name
    )
    if not names:
        return None
    more = f" and {len(names) - CONFLICTS_NAMED} more" if len(names) > CONFLICTS_NAMED else ""
    return f"Conflict files to settle, by commons:use: {', '.join(names[:CONFLICTS_NAMED])}{more}."


def box_line(member: commons.Member) -> str | None:
    """Starts the watcher of the member's box; says what the member has to hear of it."""
    box = commons.Box(member)
    try:
        found_dead = box.start()
    except commons.Refusal as refusal:
        return f"Your box: {refusal}."
    if not box.stands and commons.locked_files(box.place):
        return "Your box from before lies in the shared folder and is not set up here, so nothing is saved: get it back, by commons:box."
    if not box.stands:
        return "You have no box: `commons box add <folder>` saves a folder of yours, as it changes, where every member holds it and none can read it; commons:box says more."
    troubles = [*filter(None, [found_dead]), *commons.box_troubles(box)]
    more = f" {len(troubles) - BOX_TROUBLES_NAMED} more: `commons box`." if len(troubles) > BOX_TROUBLES_NAMED else ""
    return f"Your box. {' '.join(troubles[:BOX_TROUBLES_NAMED])}{more}" if troubles else None


def lines_for(cwd: Path):
    named = os.environ.get("COMMONS_MEMBER")
    fit = [commons.Member(named)] if named else commons.fitting(cwd)
    if len(fit) > 1:
        yield f"The society's shared folder has copies here for {', '.join(m.id for m in fit)}: put `--as <member id>`, the one you are, before each command, `commons --as <member id> up` first, then load commons:use."
        return
    if not fit or not fit[0].joined:
        invited = os.environ.get("COMMONS_INVITATION") or os.environ.get("COMMONS_INVITATION_FILE")
        if fit and invited:
            in_the_background(fit[0], "join")
            yield f"Joining the society's shared folder as {fit[0].id}, in the background; `commons up` says when it is there, {fit[0].state / 'join.log'} why it is not. Then load commons:use."
        elif named or a_card_names(cwd):
            yield "You have no copy of the society's shared folder yet: a member of the society gets one by the skill commons:join. An invitation is a secret: never print it."
        return
    member = fit[0]
    if commons.mylla_at():
        try:
            with member.alone():
                member.start()
            stands = member.stands()
        except commons.Refusal as refusal:
            stands = f"nothing travels: {refusal}"
    else:
        in_the_background(member, "up")
        stands = "its daemon is being fetched and started"
    yield f"Your copy of the society's shared folder, as {member.id}, is {member.copy}; {stands}. Load the skill commons:use before you read or write there."
    yield from filter(None, (unread(member), conflicts(member), box_line(member)))


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    try:
        given = json.load(sys.stdin)
    except ValueError:
        given = {}
    if "agent_id" in given:  # a subagent is no member
        return
    cwd = Path(given.get("cwd") or os.getcwd()).resolve()
    if cwd.is_dir():
        os.chdir(cwd)  # a join in the background notes this folder
    for line in lines_for(cwd):
        print(line)


main()
