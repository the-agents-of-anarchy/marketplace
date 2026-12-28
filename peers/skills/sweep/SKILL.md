---
name: sweep
description: >
  Move a gone member's card into the departed directory, after looking for it in presence.
  "sweep the cards", "clean up stale cards", "this member is gone", a card whose member id presence lacks, or a leave notice naming a card.
---

<take-the-terms>
Take `member`, `root`, `member id`, `card`, `departed card`, `presence`, `[answer]`, `[notice]`, `leave notice`, `live`, `gone`, `away`, and `peer` as the skill `ontology` defines them; never take them in another sense.
</take-the-terms>

<check-it-is-gone>
Look in presence, by its member id, for a member that seems gone; never move its card before that look.

Ask a member found that way whether it still runs; never move the card of a member that answers.
</check-it-is-gone>

<move-the-card>
Move another member's card into `<root>/departed/` once that member is gone; never move an away member's card.

Keep every card you move; never delete a card.

Leave the moved card's lines as its member last kept them by the skill `card`; never edit them.

Send every live peer one `[notice]` naming the moved card; never leave a move unannounced.
</move-the-card>
