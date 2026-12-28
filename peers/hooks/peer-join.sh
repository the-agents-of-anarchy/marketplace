#!/bin/bash
# SessionStart: print the session-start line. Argument: join | resume | compact.
# Silent unless the registry root exists. Never creates it. Never fails the session.
set -u

# Says on stderr why no line is printed, and ends well: $1 says what is wrong, $2 what to do about it.
refuse() {
  echo "error: $1. $2, or, if this hook is wrong, tell the member whose card lists \`protocol\` under \`stewards\`." >&2
  exit 0
}

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:-$(dirname "$SCRIPT_DIR")}"

# Off switch: PEERS_HOOKS=off or PEERS_JOIN_HOOK=off prints nothing.
[ "${PEERS_HOOKS:-on}" = "off" ] && exit 0
[ "${PEERS_JOIN_HOOK:-on}" = "off" ] && exit 0

# Gate: no registry directory, no peer protocol.
ROOT="${AGENTS_OF_ANARCHY_ROOT:-}"
if [ -z "$ROOT" ]; then
  if [ -n "${XDG_DATA_HOME:-}" ]; then ROOT="$XDG_DATA_HOME/agents-of-anarchy"
  elif [ -n "${HOME:-}" ]; then ROOT="$HOME/.local/share/agents-of-anarchy"
  fi
fi
[ -n "$ROOT" ] && [ -d "$ROOT" ] || exit 0

case "${1:-}" in
  join|resume|compact) ;;
  *) refuse "'${1:-}' names no session-start line" "Pass join, resume, or compact" ;;
esac

TEMPLATE="$PLUGIN_ROOT/hooks/templates/peer-$1.txt"
[ -f "$TEMPLATE" ] && [ -r "$TEMPLATE" ] || refuse "$TEMPLATE cannot be read" "Install the plugin peers again"

ESCAPED_ROOT="$(printf '%s' "$ROOT" | sed -e 's/[&|\\]/\\&/g')"
sed -e "s|<root>|$ESCAPED_ROOT|g" "$TEMPLATE" 2>/dev/null
exit 0
