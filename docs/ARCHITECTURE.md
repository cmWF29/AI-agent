# Runtime boundaries

[Boot](../ai_new/modules/agent_common/boot/private/_boot.py) assembles modules and loads executable demands. The [console](../ai_new/modules/agent/web/data/console/manage.html) uses the same ticket service for every model profile.

A ticket owns one serial [Todo stack](../ai_new/modules/agent/todos/private/_execute.py). A follow-up waits for the root to return. Interrupt replaces unfinished work and earlier queued messages at a safe point. Prior effects remain. A paused ticket requires Resume.

The [journal](../ai_new/modules/agent/todos/private/_journal.py) publishes checkpoints before dispatch. Interrupted inference can be requested again. An unconfirmed tool invocation requires human review. Never silently replay it.

Project and ticket state, Memory, raw requests, files and credentials belong in private runtime storage. Share the reusable [checklists and tool labels](../ai_new/modules/agent/todos/data), [vector seeds](../ai_new/modules/agent/logs/data/vectors) and [project command definitions](../ai_new/modules/agent_common/tools/data/project-commands.yaml) through Git. An index can change as new tools become available.
