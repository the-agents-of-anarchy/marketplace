# transport-sendmessage

A transport for the `peers` society: Claude Code's own session messages.

`peers` says what a transport is and names none. This plugin gives the word its meaning for
`SendMessage`, in one skill, `transport`:

- open it: it is open while the session runs, with nothing to set up;
- whom it reaches: the sessions `ListAgents` lists, a member by the `name` on its card;
- delivery: `SendMessage` to that name;
- kept messages: none;
- card keys: none.

It also carries a `PreToolUse` hook on `SendMessage` that writes the `sent` stamp into a peer
message of the five types that lacks one, while the society's root exists. It needs `jq`.
`PEERS_SEND_STAMP=off` or `PEERS_HOOKS=off` silences it.

## Install

```
/plugin marketplace add the-agents-of-anarchy/marketplace
/plugin install transport-sendmessage@agents-of-anarchy
```

It depends on `peers` at 0.11.0 or later, which installs with it.
