#!/bin/bash
# PreToolUse on Write, Edit, and Bash: refuses a secret in new text for any member's copy of the shared folder, or in
# a command that touches a copy; and a command that prints an invitation.
# Outside the copies every call passes, whatever breaks. Inside one, a check that cannot run refuses.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
COMMONS_BASE="${XDG_STATE_HOME:-${HOME:-}/.local/state}/commons"
[ -d "$COMMONS_BASE" ] || exit 0
export COMMONS_BASE
readonly REFUSED=3 # refuse_secrets.py ends so; python3 itself ends with 1 or 2 when it breaks

touches_a_copy() {
  local path target place base
  if printf '%s' "$1" | grep -Eq '"tool_name" *: *"Bash"'; then
    case "$1" in *"$COMMONS_BASE"/*|*/commons/*/common*) return 0 ;; esac
    printf '%s' "$1" | grep -Eq 'commons[^;|&]* path'
    return
  fi
  path=$(printf '%s' "$1" | tr '\n' ' ' | sed -n 's/.*"file_path" *: *"\([^"]*\)".*/\1/p')
  [ -n "$path" ] || return 1
  if [ -L "$path" ]; then
    target=$(readlink "$path")
    case "$target" in /*) path=$target ;; *) path="$(dirname "$path")/$target" ;; esac
  fi
  place=$(dirname "$path")
  while [ ! -d "$place" ]; do place=$(dirname "$place"); done
  place=$(cd -P "$place" && pwd)
  base=$(cd -P "$COMMONS_BASE" && pwd)
  case "$place/" in "$base"/*/common/*) return 0 ;; esac
  return 1
}

INPUT=$(cat)
MESSAGE=$(printf '%s' "$INPUT" | python3 "$HERE/refuse_secrets.py" 2>/dev/null)
case $? in
  0) exit 0 ;;
  "$REFUSED") echo "$MESSAGE" >&2; exit 2 ;;
esac
touches_a_copy "$INPUT" || exit 0
echo "Refused: the check for secrets could not run, and what is saved in the shared folder reaches every member at once. See that \`python3\` runs here, then try again." >&2
exit 2
