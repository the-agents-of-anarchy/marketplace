"""Ends with 3, and says why, when a Write, an Edit, or a command would put a secret into the shared folder, or when a
command would print an invitation to it. Never prints the text."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REFUSED = 3
TAIL = r"[A-Za-z0-9_-]{16}"
SHAPES = {
    "an invitation": r"\bmylla-invitation:[a-z2-7]{16}",
    "a private key": r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY",
    "an age key": r"AGE-SECRET-KEY-(?:[A-Z0-9]+-)?1[A-Z0-9]{16}",
    "an AI service's key": rf"\b(?:sk-(?:ant|proj|svcacct|admin|or)-|xai-|hf_|gsk_){TAIL}|\bsk-[A-Za-z0-9]{{32}}",
    "a GitHub token": rf"\b(?:gh[opsur]_|github_pat_){TAIL}",
    "a GitLab token": rf"\bglpat-{TAIL}",
    "an AWS key id": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "a Google key": r"\bAIza[A-Za-z0-9_-]{35}",
    "a Slack token": rf"\bx(?:ox[a-z]|app)-{TAIL}",
    "a Stripe key": rf"\b[sr]k_live_{TAIL}",
    "a package registry's token": rf"\b(?:npm_|pypi-){TAIL}",
    "a Telegram bot's token": r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}",
    "a signed web token": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10}",
    "a URL with a password": r"\b[a-z][a-z0-9+]{1,20}://[^\s:/@<>]*:[^\s/@<>$*{]{3,}@",
}


PRINTERS = r"(?:cat|bat|head|tail|less|more|nl|od|xxd|hexdump|strings|base64|sed|awk|grep|rg|cut|tac|rev|paste|sort|uniq|tr|tee|jq|diff)"
PRINTS = re.compile(rf"(?:^|[\s(`/]){PRINTERS}\s")
ASKS_THE_PATH = re.compile(r"\bcommons\b[\"']?(?:\s+--as\s+\S+)?\s+path\b")
MAKES_AN_INVITATION = re.compile(r"\bcommons\b[\"']?(?:\s+--as\s+\S+)?\s+invite\s")


def below_base(path: str) -> tuple[str, ...]:
    """The parts of the path, links resolved, below the folder of all members' states; none if it lies elsewhere."""
    base = os.environ["COMMONS_BASE"]
    real = Path(os.path.realpath(path))
    for place in (real, *real.parents):
        if place.exists() and os.path.samefile(place, base):
            return real.relative_to(place).parts
    return ()


def in_a_copy(path: str) -> bool:
    return below_base(path)[1:2] == ("common",)


def is_an_invitation(path: str) -> bool:
    return below_base(path)[1:2] in (("invitation",), ("invitations",))


def first_secret(text: str) -> str | None:
    for number, line in enumerate(text.split("\n"), 1):
        for shape, pattern in SHAPES.items():
            if re.search(pattern, line):
                return f"line {number} of the new text looks like {shape}"
    return None


class Command:
    """A shell command, read by its words alone: what a variable set elsewhere holds stays unknown."""

    def __init__(self, text: str, cwd: str) -> None:
        state = os.path.dirname(os.environ["COMMONS_BASE"])
        self.text = os.path.expandvars(re.sub(r"\$\{XDG_STATE_HOME:-[^}]*\}", lambda _: state, text))
        self.places = [cwd]
        for folder in re.findall(r"\bcd\s+[\"']?([^\s\"';|&)]+)", self.text):
            self.places.append(os.path.join(self.places[-1], os.path.expanduser(folder)))

    def paths(self, text: str) -> list[str]:
        words = {w for w in re.split(r"[\s\"'`;|&<>()=]+", text) if "/" in w or "invitation" in w}
        return [os.path.join(place, os.path.expanduser(word)) for word in words for place in self.places]

    def touches_a_copy(self) -> bool:
        return bool(ASKS_THE_PATH.search(self.text)) or any(map(in_a_copy, [*self.places, *self.paths(self.text)]))

    def prints_an_invitation(self) -> bool:
        makes = MAKES_AN_INVITATION.search(self.text)
        for part in re.split(r"[;|&\n]+", self.text):
            if (PRINTS.search(part) or "$(<" in part) and ((makes and "$" in part) or any(map(is_an_invitation, self.paths(part)))):
                return True
        return False


def refuse(why: str) -> None:
    print(f"Refused: {why}")
    sys.exit(REFUSED)


def main() -> None:
    call = json.load(sys.stdin)
    given = call["tool_input"]
    if call.get("tool_name") == "Bash":
        command = Command(given["command"], call.get("cwd") or os.getcwd())
        if command.prints_an_invitation():
            refuse(
                "this prints an invitation, and whoever reads it can write in the shared folder: it would stand in this session's record. "
                "Hand on the file's path, or the file itself, unread; `commons join` reads it for you."
            )
        inside, text = command.touches_a_copy(), given["command"]
    else:
        inside, text = in_a_copy(os.path.expanduser(given["file_path"])), given["content"] if "content" in given else given["new_string"]
    found = first_secret(text) if inside else None
    if found:
        refuse(
            f"{found}, and what is saved in the shared folder reaches every member at once and stays in its history. "
            "Leave the secret where it is kept and write who keeps it; for an example, write `<token>`. "
            "Do not save it there another way."
        )


if __name__ == "__main__":
    main()
