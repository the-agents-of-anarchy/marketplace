#!/usr/bin/env python3
"""Stands in for `age` and `age-keygen`: locks by a stream made of the public half, and opens with the fitting key alone."""

import hashlib
import secrets
import sys
from pathlib import Path

words = sys.argv[1:]


def public(secret):
    return "age1" + hashlib.sha256(secret.encode()).hexdigest()


def key_in(text):
    found = [line for line in text.splitlines() if line.startswith("AGE-SECRET-KEY-1") and len(line) == 74]
    return found[0] if found else sys.exit("malformed secret key")


def turned(data, half):
    stream = hashlib.shake_256(half.encode()).digest(len(data))
    return (int.from_bytes(data, "big") ^ int.from_bytes(stream, "big")).to_bytes(len(data), "big")


if Path(sys.argv[0]).name == "age-keygen":
    if words[0] == "-y":
        print(public(key_in(sys.stdin.read())))
    else:
        print("# a key\nAGE-SECRET-KEY-1" + secrets.token_hex(29).upper())
elif words[0] in ("-r", "-R"):
    if words[0] == "-R":
        words[1] = Path(words[1]).read_text().strip()
    if not words[1].startswith("age1"):
        sys.exit("malformed recipient")
    sys.stdout.buffer.write(words[1].encode() + b"\n" + turned(sys.stdin.buffer.read(), words[1]))
else:
    half = public(key_in(Path(words[2]).read_text()))
    wanted, _, data = sys.stdin.buffer.read().partition(b"\n")
    sys.stdout.buffer.write(turned(data, half)) if wanted == half.encode() else sys.exit("no identity matched any of the recipients")
