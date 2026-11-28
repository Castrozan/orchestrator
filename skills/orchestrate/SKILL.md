---
name: orchestrate
description: Coordinate agent sessions with briefs, heartbeats, and decision cards. Use when dispatching work, collecting progress, or reporting a round to the human.
---

### Dispatch

Give each session one outcome, the constraints that bound it, and the evidence that would establish completion. Let the
session choose how to achieve the outcome. Resolve the target from the live peer directory just before dispatch because
peer names can change. Follow the [brief example](../../examples/brief.md) and keep its headings in order.

### Progress

Use the [heartbeat example](../../examples/HEARTBEAT.md) to record work in progress and evidence already gathered. Treat
a finished heartbeat as a claim until you inspect the artifact or observe the required behavior. If filing reports that
the record was saved but notification failed, check the saved record and the peer's identity before retrying.

### Decisions

File a card when the session needs a choice outside its authority. Name the work that depends on the choice and continue
independent work. Cite an active user directive for a reversible delegated decision. Send reserved or irreversible
decisions to the human.

### Report the round

Use the CLI's round view for the session index and open decisions. If you add a human-facing reply, include just the
evidence needed to act or verify the outcome. Use [Wellput](https://github.com/Castrozan/wellput) when installed.
