#!/bin/bash
# SessionStart: at most four lines on this member's copy of the shared folder and its box. Never fails the session.
python3 "$(cd "$(dirname "$0")" && pwd)/session_start.py" 2>/dev/null
exit 0
