#!/bin/bash
# SessionStart: at most three lines on this member's copy of the shared folder. Never fails the session.
python3 "$(cd "$(dirname "$0")" && pwd)/session_start.py" 2>/dev/null
exit 0
