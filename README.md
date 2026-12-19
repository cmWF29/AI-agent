# Hive

Start with the [requirements index](requirements/README.md) to find the behavior you want to review or change.

Hive is a private agent system. A project owns its decisions, work records and evidence across model changes. Modules provide capabilities. A requirement describes what should happen when those capabilities run together.

## Direct tickets and playback

Open the console at the node root and select a project. New ticket starts a real practice.
Select a call in the tree to pause live following. Play advances through the saved timeline.
Follow live returns to the latest turn and enables new input. A completed answer leaves the ticket open.

Each round follows LLM input, LLM output and Machine execution. Expand all reveals the complete
function definitions and archived provider bodies. Search results include the query, selected entries
and saved ranking. Follow the call ID into the next request to see the message and tool positions.
The request body establishes what Hive sent. Retrieval annotations are separate evidence.
Open a recorded round directly with `/#T-YYYYMMDD-NNNN/1`. Playback only reads the archive.
Treat these records as private because prompts and tool results may contain sensitive information.

The service still starts through `agent_start.py`. When using `AI_NEW_DATA`, deploy the console,
ticket-replay demand and API contracts to that data root along with the Python changes.
Keep credentials, tickets and logs local to their node.

## Start with the decision you need

| Question | Read first | Follow the evidence |
| --- | --- | --- |
| How do questions arise as Hive works? | [Design philosophy](docs/DESIGN-PHILOSOPHY.md) | [Design questions](docs/design-questions.yaml) and [requirement questions](docs/demand-question-bank.yaml) |
| What may a module do? | [Architecture contract](docs/ARCHITECTURE.md) | [Design map](docs/design/README.md) and [decisions](docs/adr/README.md) |
| Where do I change behavior? | [Requirement format](docs/demand-yaml.md) | [Follow one request](docs/reading/README.md) and [check its meaning](docs/demand-semantics.md) |
| How does Hive retrieve and run a skill? | [Worker setup](docs/ARCHITECTURE.md#91-retrieve-work-before-acting) | [Questions and tool steps](ai_new/modules/agent/todos/data/skills.yaml) |
| How do I inspect unfinished work or a screen? | [Patrol playbook](tools/inspection/PATROL.md) | [Patrol questions](ai_new/modules/agent/todos/data/questions.yaml) and [frontend rules](docs/frontend-rules.md) |
| How do I operate a node? | [Deployment topology](docs/deploy-topology.md) | [Recovery and idempotency](docs/IDEMPOTENCY.md) |

For development prompts, start with the [agent playbook index](docs/agent-playbook/INDEX.md). To locate the owner of a change, use [the change map](docs/repo-overview.md). See [installation](docs/install_skill.md) for a clean machine.

Use [the roadmap](docs/ROADMAP.md) for plans and [the metrics snapshot](docs/metrics.json) for measured counts.

## Run a local instance

Run from this directory with the Python version in [.python-version](.python-version). Use a separate data root for experiments. Keep live data and credentials out of the checkout.

```sh
python agent_start.py
```

The [default configuration](ai_new/modules/agent_common/config/data/config.default.yaml) binds to loopback on port 8787. Open [the local console](http://127.0.0.1:8787/) and check `GET /api/health/live`. Inspect `GET /api/health/self`, `GET /api/modules`, `GET /api/hooks/points` and `GET /api/demand_engine/list` with the configured access controls.

Override only the necessary fields in the config module's local `config.yaml`. Configure authentication before exposing a service. A named `config.get` lookup can return a secret even when an overview masks it. Never paste that result into a report. Check `AI_NEW_PORT` and `AI_NEW_DATA` before assuming the defaults apply. After a transport deployment change, rebuild bindings with `python agent_start.py --compile-transport`.

## Follow a message

Follow [web-chat-reply](ai_new/modules/agent_common/demand_engine/data/demands/web-chat-reply.yaml) from the `channel.posted` event through [channel.reply](ai_new/modules/agent/channel/__init__.py) to [llm-chat](ai_new/modules/agent_common/demand_engine/data/demands/llm-chat.yaml). The latter can also run by name through `POST /api/rpc/demand_engine/run`. Trace configuration, encoding, transport and decoding separately before changing the model adapter.

## Module map

[Profiles](ai_new/modules/agent_common/boot/data/profiles.yaml) select the groups to load. Each module owns its data through `ctx.storage.own(__file__)`. An external data root mirrors group and module names. Find role instructions in [library](ai_new/modules/agent/library/data/prompts/roles), conversations in [sessions](ai_new/modules/agent/sessions), work records in [tickets](ai_new/modules/agent/tickets) and outputs in [artifacts](ai_new/modules/agent/artifacts).

**agent_common** | api archive boot clock codec config demand_engine exec graph hooks host http llm memory net ops plat react runtime scope store tools trace

**agent** | artifacts asr auth channel cloud decompose health knowledge library logs nodes projects sandbox secretary sessions tickets timer todos web

**agent_test** runs the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml). Runtime modules must never import the reviewer. The [registry](ai_new/modules/agent_common/api/data) distinguishes platform entry points from declared calls. [Tools](tools) support development outside the runtime groups.
