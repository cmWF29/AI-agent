# Trace one ticket across Hive

[Hive map](../README.md) · [Change ownership](repo-overview.md) · [Design intent](DESIGN-PHILOSOPHY.md)

Start at [ticket-create](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml). Find `what` for the observable promise, `how.do` for the execution order and `expect` for acceptance evidence. Check the branch condition before assuming that every request starts a new session.

| Step | What to follow | What to check |
| --- | --- | --- |
| 1 | [tickets.create](../ai_new/modules/agent/tickets/__init__.py) | How does a repeat request for the same project, title and goal identify the original ticket? |
| 2 | [runtime.apply](../ai_new/modules/agent_common/runtime/__init__.py) | Which effects become durable before the conditional branch? |
| 3 | [demand_engine.run](../ai_new/modules/agent_common/demand_engine/__init__.py) | Which [session](../ai_new/modules/agent/sessions) is created and which role receives the work? |
| 4 | [clock.now](../ai_new/modules/agent_common/clock/__init__.py) | Which timestamp will the binding record? |
| 5 | `tickets.bindpm` | Which session and ticket identifiers are paired? |
| 6 | `runtime.apply` | Did the binding survive a reread? |
| 7 | `tickets.view` | Can the caller see the intended ticket in the right project? |
| 8 | `runtime.apply` | Which final effects remain on either branch? |

The [role library](../ai_new/modules/agent/library/data/seed.yaml) controls role definitions. [Session prompts](../ai_new/modules/agent/sessions/data/prompts) supply instructions. Tickets live under the ticket module's `projects/<project>/tickets/<id>/` data path. Read deliverables through [artifacts](../ai_new/modules/agent/artifacts).

In [checks.yaml](../ai_new/modules/agent_test/data/checks.yaml), follow `idempotent-ticket-create` and `reject-without-orphan`. Verify replay and rejection independently. A closed ticket still needs QA evidence and the relevant acceptance decision.
