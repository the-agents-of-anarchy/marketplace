---
name: post
description: >
  Get a written message to its receivers at the time its level and each receiver's state allow: deliver it, hold it, or append it to an inbox by the receiver's state, and retry what waits.
  "deliver this message", "wait until they're free", "retry held messages", "append to the inbox", a message written and ready to go, or a wake that retries held messages.
---

<take-the-terms>
Take `harness`, `turn`, `stamp`, `wake`, `member`, `root`, `card`, `owner`, `bringing a matter to the owner`, `brought matter`, `dormant`, `dnd`, `state`, `delivery`, `transport`, `message`, `reply time`, `held`, `peer`, `inbox`, `level 1`, `level 2`, and `priority level` as the skill `ontology` defines them; never take them in another sense.
</take-the-terms>

<deliver-or-hold>
Deliver a level 1 message at once, whatever the receiver's state; never hold one.

Hold a level 2 message for a dormant or dnd member, until that state clears or a dnd member's `until` stamp passes, and no later than its reply time; never drop a held message.

Deliver a held message once its receiver's state clears, and at the latest in the last turn you expect before its reply time; never keep one unsent past either.

Retry a held message at each wake; never let one wait on chance.

Deliver each message by one transport that reaches its receiver, and by another only when the first has failed to deliver it; never deliver one message to one receiver by two.

Bring the owner each message no transport delivers and no inbox takes; never leave it unsaid.

Send no message again, whatever its level, by any route, an inbox included, or to any receiver, once the owner, a permission rule, or your harness in any mode has denied permission to send it, until the owner allows it; never count such a denial as a failed delivery.

Bring the owner that denial as a brought matter; never leave it unsaid.
</deliver-or-hold>

<append-to-an-inbox>
Append to its receiver's inbox a message, of level 1 or level 2, that no transport delivers; never let one fall away with a failed delivery.

Deliver to a peer whose card carries `reads` a level 2 message whose reply time falls before that peer's next `reads` time; never append such a message to its inbox while a transport delivers it.

Deliver to such a peer while its inbox's oldest message is older than twice the span between its `reads` times; never append to an inbox that stale while a transport delivers to its member.

Append any other level 2 message for such a peer to its inbox; never deliver it.

Append each message to an inbox with its own `printf '%s\n' "<message>" >> <root>/inbox/<member>.md`; never append two messages in one write.
</append-to-an-inbox>
