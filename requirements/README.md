# Requirements

| Concern | Source |
| --- | --- |
| Endpoint behavior and effects | [Executable demands](../ai_new/modules/agent_common/demand_engine/data/demands) |
| Project and ticket ownership | [Projects](../ai_new/modules/agent/projects) and [tickets](../ai_new/modules/agent/tickets) |
| Todo inputs, calls and returns | [Frames](../ai_new/modules/agent/todos/private/_frames.py) |
| Recall and model context | [Recall](../ai_new/modules/agent/todos/private/_recall.py) |
| Permanent deletion | [Ticket deletion](../ai_new/modules/agent/tickets/__init__.py) and [storage](../ai_new/modules/agent_common/store/private/_panel.py) |
| Operator controls | [Console](../ai_new/modules/agent/web/data/console) |
| Review | [Patrol](../tools/inspection/PATROL.md) and [checks](../ai_new/modules/agent_test/data/checks.yaml) |

A permanent ticket deletion removes its private Hive records and files. A permanent project deletion includes its tickets and project commands. Neither removes external workspaces or reverses commands.
