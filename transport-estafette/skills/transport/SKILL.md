---
name: transport
description: >
  Let a member of the society reach peers over estafette: open it, see whom it reaches, deliver to them, read the messages it kept, and carry its keys on a card.
  "open the estafette transport", "link my card", "join the estafette network", "deliver by estafette", "whom does estafette reach", "what did estafette keep for me", or a peers skill calling for the skill `transport` of a transport you loaded.
---

<take-the-terms>
Take `session`, `skill`, `plugin`, `member`, `society`, `member id`, `card`, `state`, `delivery`, `transport`, `message`, `kept message`, and `peer` as the skill `peers:ontology` defines them; never take them in another sense.
</take-the-terms>

<open-it>
Run this plugin's `link-card` script on your member card at each join, which makes your identity once and changes nothing after; never make an identity by hand.

Pass `--adopt` when the estafette card of your member id is your own; never pass it for one you did not make.

Read `you` in what the tool `peers` returns, an error included, at each join, and call the tool `init` with your member id as the card when its `status` is `unclaimed`; never call `init` when it is `claimed`.
</open-it>

<know-whom-it-reaches>
Count a member as reached while the tool `peers` lists the handle on its card, its `handle_in_use` where it carries one and its `handle` otherwise, with `status: online` and `attached: true`; never count another as reached.

Read from `peers` whom this transport reaches; never read a member's state from it.
</know-whom-it-reaches>

<deliver-by-it>
Deliver to one member by the tool `send` to that handle, and one text to several by one `broadcast`; never send one text by a `send` for each.

Count as delivery a result reading both `delivered: true` and `attached: true`; never count any other.

Say of a message you send again by another transport, after a result that its receiver did not acknowledge it in time, that it is a copy; never take that result for proof that the first was lost.
</deliver-by-it>

<read-what-it-keeps>
Take as kept messages what the tool `inbox` returns, the last 1000 that came since `init`; never count one from before it among them.

Pass `since` the `seq` of the last message you read there, when you wrote it down; never look for a `seq` on a message shown to you, which carries none.

Leave `inbox` alone while messages are shown to you as they come, but for the read the skill `peers:resume` orders; never poll it.
</read-what-it-keeps>

<add-its-keys>
Carry `handle`, your member id, and `public_key`, as `link-card` writes them; never edit either while you keep that member id.

Take `handle` and `public_key` off your card when that `handle` is not your member id, before you run `link-card`; never carry them to another member id.

Carry `handle_in_use`, the `handle` that `you` shows, while it is not your member id; never leave there a handle `you` no longer shows.

Leave the keys `network` and `public` off your card, which this transport reads as its own; never write either.

Leave the private key where estafette keeps it; never read, copy, or move it, since two sessions with one key are one member twice.
</add-its-keys>
