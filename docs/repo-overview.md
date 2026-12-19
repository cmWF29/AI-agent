# Find the owner of a change

[Start at the Hive map](../README.md) · [Trace ticket creation](repo-summary.md) · [Patrol an existing system](../tools/inspection/PATROL.md)

| When changing | Edit here | Check next |
| --- | --- | --- |
| Which modules run | [Boot profiles](../ai_new/modules/agent_common/boot/data/profiles.yaml) | [Composition root](../ai_new/modules/agent_common/boot/private/_boot.py) |
| A business action | [Requirements](../ai_new/modules/agent_common/demand_engine/data/demands) | Match the expectation with a named [acceptance case](../ai_new/modules/agent_test/data/checks.yaml) |
| A capability | The owning module's facade and API declaration | Follow the [architecture contract](ARCHITECTURE.md) before registering a route or cross-module call |
| A role or workflow | [Library seed](../ai_new/modules/agent/library/data/seed.yaml) | Rebuild derived mirrors with [the synchronizer](../scripts/sync_library_mirror.py) |
| A role's instructions | [Role prompts](../ai_new/modules/agent/library/data/prompts/roles) | Check the tools available to that role at the selected stage |
| A project conversation | [Direct ticket](../ai_new/modules/agent/todos/private/_execute.py) or [secretary](../ai_new/modules/agent/sessions/data/prompts/secretary.md) | Inspect session inputs and project scope |
| A console view | [Console](../ai_new/modules/agent/web/data/console) | Run [UI inventory](../scripts/ui_inventory.py), [browser verification](../scripts/verify_ui.py) and an element patrol |

For rework, name the stage explicitly. A first stage may have no write tool. Use a safe project directory and page through truncated artifacts with `offset` and `limit`. Check the audit location when a tool returns a path instead of its output. After a restart, check batch identifiers against persistent records before repeating an action.

For operations, consult [deployment topology](deploy-topology.md). For open work, use [the roadmap](ROADMAP.md).
