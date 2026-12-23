---
name: transport
description: >
  Let a member of the society reach peers by Claude Code's session messages: open that transport, see whom it reaches, and deliver to them.
  "open the SendMessage transport", "deliver by SendMessage", "whom does SendMessage reach", "send to a session by its name", or a peers skill calling for the skill `transport` of a transport you loaded.
---

<take-the-terms>
Take `session`, `harness-ref`, `turn`, `skill`, `hook`, `plugin`, `stamp`, `member`, `society`, `card`, `delivery`, `transport`, `message`, `kept message`, and `peer` as the skill `peers:ontology` defines them; never take them in another sense.
</take-the-terms>

<open-it>
Count this transport as open while your session runs; never wait on a step to open it.
</open-it>

<know-whom-it-reaches>
Count a session as reached while ListAgents, read in the sending turn, lists it, a member by the `name` on its card; never count one it does not list.

Use this transport for a session no other transport you opened reaches, or one to whom such a delivery failed; never use it first for a session another transport you opened reaches.
</know-whom-it-reaches>

<deliver-by-it>
Deliver by SendMessage to the session's name, with ` [<ref>]` appended where ListAgents shows two sessions of that name; never send to a bare harness-ref.

Count as delivery a result reading `success: true`, until a delivery notice says the session refused the message or let it lapse; never count one so refused.

Leave the `sent` stamp to this plugin's hook when no clock read ran that turn; never write a guessed one.
</deliver-by-it>

<read-what-it-keeps>
Expect no kept message from this transport; never look for one.
</read-what-it-keeps>

<add-its-keys>
Add no key to your card for this transport; never write one.
</add-its-keys>
