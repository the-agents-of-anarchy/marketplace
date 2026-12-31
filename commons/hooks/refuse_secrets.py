"""Ends with 3, and says why, when a Write or Edit would put a secret into the shared folder. Never prints the text."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REFUSED = 3
TAIL = r"[A-Za-z0-9_-]{16}"
SHAPES = {
    "a private key": r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY",
    "an age key": r"AGE-SECRET-KEY-1[A-Z0-9]{16}",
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


def in_a_copy(path: str) -> bool:
    """Whether the path, links resolved, lies in <base>/<member id>/common."""
    base = os.environ["COMMONS_BASE"]
    real = Path(os.path.realpath(os.path.expanduser(path)))
    return any(
        place.name.lower() == "common" and place.parent.parent.exists() and os.path.samefile(place.parent.parent, base)
        for place in real.parents
    )


def first_secret(text: str) -> str | None:
    for number, line in enumerate(text.split("\n"), 1):
        for shape, pattern in SHAPES.items():
            if re.search(pattern, line):
                return f"line {number} of the new text looks like {shape}"
    return None


given = json.load(sys.stdin)["tool_input"]
if in_a_copy(given["file_path"]):
    found = first_secret(given["content"] if "content" in given else given["new_string"])
    if found:
        print(
            f"Refused: {found}, and what is saved in the shared folder reaches every member at once and stays in its history. "
            "Leave the secret where it is kept and write who keeps it; for an example, write `<token>`. "
            "Do not save it there another way."
        )
        sys.exit(REFUSED)
