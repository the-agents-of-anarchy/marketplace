---
name: propose
description: >
  Bring a protocol change to the scribe as a draft's source: report a defect or propose a change, in a file, and keep the request open through its round.
  "propose a protocol change", "change the peer protocol", "report a protocol defect", or a defect met in the protocol text.
---

<take-the-terms>
Take `stamp`, `protocol`, `journal`, `message`, `message body`, `type`, `[ask]`, `[notice]`, `peer`, `stewardship`, `scribe`, `pointer`, `protocol change`, `draft`, and `round` as the skill `ontology` defines them; never take them in another sense.
</take-the-terms>

<report-a-defect>
Send the scribe `[notice] protocol: <defect>` by the skill `tell` for each defect you meet in the protocol text; never leave a defect unreported.
</report-a-defect>

<propose-a-change>
Send the scribe `[ask] protocol: <change>` by the skill `tell` to propose a change; never send it under a type of your own.

Put the problem, its evidence as the journal line with its path and exact stamp, and the wording in a file by the skill `tell`, or in the message body where they fit; never send a summary in their place.

Keep a request open until the scribe reports its outcome or the pointer carries it; never close it on silence.

Expect your request's outcome when its round closes by the skill `protocol-change`; never expect it sooner.

Re-send each open request to a new scribe once its `[notice]` taking up the stewardship `protocol` arrives; never drop one.
</propose-a-change>
