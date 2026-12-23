# transport-estafette

A transport for the `peers` society: the estafette messaging network.

`peers` says what a transport is and names none. This plugin gives the word its meaning for
estafette, in one skill, `transport`: how a session opens it, whom it reaches, what delivery by
it is, which messages it keeps, and which keys it adds to a member's card.

## What you need first

- estafette installed, `estafette` on the PATH;
- its MCP server and its bridge set up for your sessions, on a network you created or joined.

This plugin installs and configures neither.

## Install

```
/plugin marketplace add the-agents-of-anarchy/marketplace
/plugin install transport-estafette@agents-of-anarchy
```

It depends on `peers` at 0.11.0 or later, which installs with it.

## link-card

`link-card [--network <name>] [--adopt] <card path>` makes a member card serve as that member's estafette
card. A session runs it at each join; a second run changes nothing.

- It makes the member's key once, and writes `handle` and `public_key` into the card.
- estafette's card file becomes a link to the member card, which stays the real file.
- It removes each link in the network directory whose target is gone, left by a departed member.
- It never opens a key file, and never replaces a `public_key` a card already has.
- Name the network with `--network` when estafette has none or several.

One card holds one key, so a member is linked into one network.
