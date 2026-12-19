# AI_NEW architecture contract

The [design philosophy](DESIGN-PHILOSOPHY.md) is the authority on intent. This document defines implementation boundaries. The [technical principles](technical-principles.md) discuss trade-offs, and the [technical details](technical-details.md) trace records, execution, failure and evidence.

Three rules govern the architecture.

1. Modules provide capabilities. Data expresses the business.
2. A module has only its assigned powers. It cannot decide on its own to log, notify or initiate unrelated work.
3. Assembly order, business wiring and transport bindings must be recoverable from source and data without relying on anyone's memory.

## 1. Two entry points and three groups

| Location | Responsibility |
| --- | --- |
| [agent_start.py](../agent_start.py) | Run the system or compile transport bindings. |
| [test_start.py](../test_start.py) | Run acceptance checks and optionally launch the actual runtime with `--smoke`. |
| [agent_common](../ai_new/modules/agent_common) | Shared capabilities including configuration, storage, transport, operations and the demand engine. |
| [agent](../ai_new/modules/agent) | Business capabilities including knowledge, deliverables, roles, sessions and tickets. |
| [agent_test](../ai_new/modules/agent_test) | The reviewer, with its own private implementation and [checks manifest](../ai_new/modules/agent_test/data/checks.yaml). |

Only the two entry scripts belong at the root. Keep the package under `ai_new/`, governance and documentation under `docs/`, `scripts/` and `tools/`, CI under `.github/`, and contracts and environment files in their approved locations. Decision D18 assigned question-bank, contract and gate tooling to `tools/`. Keep kernels, business data, web assets and miscellaneous files out of the root. See `root.entries` in [docs/metrics.json](metrics.json) and `test_root_holds_only_two_entrypoints` in the [architecture tests](../ai_new/modules/agent_test/private/test_architecture.py).

A group is a unit of assembly with no special privileges. The same scanner and rules apply across groups. The [profiles](../ai_new/modules/agent_common/boot/data/profiles.yaml) select `agent_common` and `agent` for the `agent` profile and `agent_test` for `test`. The reviewer is itself a module and stays outside normal runtime assembly. Each module defines the meaning of its own `data/` (§7).

## 2. One facade and one private implementation per module

In `ai_new/modules/<group>/<module>/`, expose `setup(ctx)`, optional `start(ctx)` and a small public interface through `__init__.py`. Keep implementation files in `private/`. The directory establishes privacy regardless of filename prefixes. The composition root is the exception in §3.

Runtime modules may not import one another, with one infrastructure exception. The architecture tests allow imports of `agent_common.plat` for operating-system primitives. Reviewers can import the runtime they inspect. The reverse direction is forbidden. Use `ctx.api.call("module.fn", payload, caller=...)`, `acall` or `notify` for routed collaboration. Assembly can also inject direct resource interfaces such as `ctx.api`, `ctx.hooks`, `ctx.demand_engine`, `ctx.tools`, `ctx.cfg`, `ctx.storage`, `ctx.http`, `ctx.llm` and `ctx.react`.

The [registry](../ai_new/modules/agent_common/api/private/_registry.py) distinguishes `demand_engine`, boot, `platform:<component>` and `module:<module>`. It derives an implicit caller when none is supplied. Platform components must be declared, and HTTP has route-level admission rules. Early assembly and test stubs can encounter empty platform tables, in which case those checks allow passage. A module may call itself, a shared target in `PLATFORM_UTILS` or a target recorded in the [internal call ledger](../ai_new/modules/agent_common/api/data/internal-calls.yaml). The reviewer has a separate exemption. The shipped `api.internal_call_mode=enforce` rejects other unlisted calls. Warning mode records violations.

Capabilities can declare hooks before or after work. Demands decide who acts on them. Modules cannot subscribe policy callbacks or add logging and notifications just because a hook exists.

### 2.1 Classify functions by their callers

| Class | Admission rule | Examples |
| --- | --- | --- |
| Demand-bound capability | A demand's `do` tree names the route or invokes a declared aggregate that uses it. | `store.write`, `tickets.create`, `llm.chat` |
| Platform entry | HTTP, SSE, assembly or engine infrastructure needs direct access. Record caller and reason in [platform-routes.yaml](../ai_new/modules/agent_common/api/data/platform-routes.yaml) before registration. | `auth.verify`, `auth.status`, `channel.watch`, `clock.sleep`, `hooks.points` |
| Module-private function | Only local code needs it. Leave it in the implementation or as a local facade method, outside the registry. | Shape conversions, pure helpers and methods only called directly by tests |

A new `ctx.api.register(...)` needs one of the first two grounds. A test alone cannot justify promotion. An aggregate must declare its internal calls in [capability-routes.yaml](../ai_new/modules/agent_common/api/data/capability-routes.yaml). This extends the original direct-demand rule without creating a fourth class.

[Core tests](../ai_new/modules/agent_test/private/test_core.py) check the visible registry with `test_registered_routes_are_demand_bound_or_platform`. The helper includes literal function references and the listed calls of demand-bound aggregates. It scans demand files, so membership alone cannot prove an enabled execution reached a route. Registration and HTTP exposure are separate. `test_privileged_routes_are_internal` also checks sensitive execution, storage and configuration routes.

### 2.2 Govern every write

What to persist, where and in what form are business decisions. A demand specifies the owning module, path and operation through `store.*` routes for text, bytes, appends or archives, directly or through a declared capability or effect. Runtime executes declared effects. A registry, tool executor or helper may not silently save large outputs because a condition fired. The demand owns retention.

Assembly products, compiler output and engine state belong to the platform. Declare those responsibilities at the platform or capability interface and keep them outside ordinary business policy. `test_write_routes_are_governed` checks a named set of write routes against demand and platform records. This check alone cannot establish the provenance of every disk write.

## 3. Derive assembly order and select a profile

The [graph scanner](../ai_new/modules/agent_common/boot/private/_graph.py) follows code reachable from setup. Assigning `ctx.X` identifies a provider and reading it creates a dependency. The scanner builds a directed acyclic graph and sorts it topologically. `boot`, the module without `setup`, is the composition root.

During `setup`, populate interfaces, register routes and declare hook points. Begin listening and starting worker threads in `start(ctx)`. Determine participants by looking for that export. The current tree includes `http`, `api`, `runtime`, `tools`, `sessions`, `timer` and `health`. The older example naming `tickets` is obsolete.

Run `python agent_start.py` or `python test_start.py`. Group selection lives in the profiles in §1. The startup demands run `session-stuck-scan` before `session-resume`, separating reset from the decision to continue work.

## 4. Bind logical calls to transports

Modules name logical operations. The compiled binding selects a transport, including for asynchronous calls.

| Transport | Mechanism | Intended use |
| --- | --- | --- |
| `direct` | In-process call returning the service result | Single-process default, no wire frame |
| `unix` | Local AF_UNIX path with mode 0600 | Restricted same-host IPC |
| `tcp` | AF_INET socket bound to loopback | Local processes and deployment rehearsals |
| `shm` | Request and reply mailboxes using mmap and file locking | Large messages and low latency where supported |

The [wire module](../ai_new/modules/agent_common/api/private/_wire.py) defines versioned UTF-8 flow-style YAML. The request carries `v`, `route` and `payload`, with optional `token` and `trace`. Replies carry `ok` with `result` or with `error` and `code`. Socket frames use a four-byte network-order length. Shared memory adds a sequence number to distinguish stale replies. Transport `send` waits for a reply. `notify` needs no service result. The demand language's one-way `send` uses the latter.

Optional [deploy.yaml](../ai_new/modules/agent_common/api/data/deploy.yaml) supplies intent. `api/data/gen/bindings.yaml` is generated. Missing deployment intent defaults to direct operation. A requested transport still needs a valid listener configuration. Compile before assembly with `python agent_start.py --compile-transport` or use the [API facade](../ai_new/modules/agent_common/api/__init__.py) function `compile_transport`. The registry also has the internal platform route `api.transport_compile`. Compilation remains a platform responsibility.

## 5. Demands are executable business records

A module supplies services and extension points. A demand is a replaceable piece of business behavior in [one YAML file](../ai_new/modules/agent_common/demand_engine/data/demands). The `demands` section of [docs/metrics.json](metrics.json) counts files and enablement. Follow the [YAML guide](demand-yaml.md) for the full format.

This abbreviated example preserves the original event-logging scenario. It shows the call and the expectation in isolation.

```yaml
id: example-event-log
'on': [sessions.done, knowledge.written]
what:
  promise: Keep a log entry for every event at either hook.
how:
  do:
    - call: ops.record
      with:
        hook: {get: event.hook}
        data: {get: event.data}
  expect:
    given:
      'on': knowledge.written
      event: {hook: knowledge.written, data: {name: "sample entry"}}
    calls: [ops.record]
    payload:
      ops.record:
        hook: {get: event.hook}
```

The old example assumed a write to `data/logs/app.jsonl`. A call assertion alone cannot prove persistence. Today's [ops-record](../ai_new/modules/agent_common/demand_engine/data/demands/ops-record.yaml) is callable. It shapes the event, encodes it, appends through `store.append_text` under `agent/logs` and records the index. See §7.

The [interpreter](../ai_new/modules/agent_common/demand_engine/private/_lang.py) owns the language. Use `get` for dotted paths, `lit` for explicit literals and ordinary literal values or containers. `LEGAL_STATEMENT_ORDER` drives `statement_kind` and defines `LEGAL_STATEMENTS` for tests. The five statements are `call` with optional `with` and `as`, one-way `send`, conditional `when`, iteration with `foreach` and list assembly with `append`.

Keep branching and iteration visible. [ticket-create](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml) uses `when`. [session-run](../ai_new/modules/agent_common/demand_engine/data/demands/session-run.yaml) and [timer-tick](../ai_new/modules/agent_common/demand_engine/data/demands/timer-tick.yaml) use `foreach`. `FORBIDDEN_STATEMENTS` excludes `until`, `wait`, `retry`, `parallel`, `compensate` and `branch`. There is no general operator language, `let` or `fail`. Put path building, naming, comparisons and measures in pure functions. A failed required step stops subsequent work. Explicitly designed fallback and cleanup paths may continue after other failures.

The engine loads, routes and interprets without knowing the business domain. Add a demand by adding its file. Disable through `set_enabled(id, false)` or remove the file with its acceptance references. Multiple demands may subscribe independently to one point. The scanner flags points left without a consumer so maintainers can remove the declaration and emission together.

### 5.1 Hook-driven and callable demands

A module emits an event such as `channel.posted` and the engine dispatches to subscribers that name it in `on`. A callable demand declares `callable: true` and `on: []`. An initiator invokes `demand_engine.run(id, input)`. The six operations once spelled out by [llm-chat](../ai_new/modules/agent_common/demand_engine/data/demands/llm-chat.yaml) now run inside the declared `llm.chat` aggregate. Both kinds require real routes, expectations and test coverage.

### 5.2 Bind requirements and acceptance cases in both directions

| Field | Obligation | Evidence |
| --- | --- | --- |
| `given.on`, `given.event` or `given.input` | State the trigger and input. | Check subscription membership where relevant, then inject a real example. |
| `calls` | Specify services and order. | Compare the statement tree and actual execution, including unexpected calls. |
| `payload` | Specify service arguments with expressions. | Compare actual values. |
| `promise` | State the guarantee in a sentence, normally in `what`. | A reviewer judges what the case demonstrates. |

The `demands` checks reject missing expectations, calls outside the tree and unexpected runtime behavior. The `structure` checks require a named test or the all-demand `covers_all` suite. Case references must resolve back to real demands. Labels and methods in `agent-bench.cases` must exist in their scripts. Introduce or retire the file, its expectation and its test together.

## 6. Assign standard-library access to capabilities

| Capability | Responsibility and examples |
| --- | --- |
| `store` | Filesystem access through pathlib, os, shutil, zipfile and tempfile. Use `ctx.storage.own(__file__)` for local data and delegate encoding and time. |
| `net` | Outbound urllib, socket and SSL for requests such as model calls. |
| `host` | Host readings from /proc, disk, load and environment for `health.self`. |
| `clock` | Time and datetime for uptime, timestamps, stalls, sleeps and deadlines. |
| `http` | Inbound sockets, SSL and URL parsing for browser requests, SSE and static assets. |

`boot` reads profiles and source before assembly, `api` generates bindings and `config` must read settings early. These are bootstrap exceptions. The [capability ledger](../ai_new/modules/agent_common/api/data/capability-routes.yaml) separately lists standard-library I/O and clock/codec owners, including specialized exceptions for `exec`, `archive`, `cloud` and `plat`. For example, cloud protocols require streaming digests without loading a whole object for a one-shot hash.

`test_modules_touch_no_stdlib_io_directly` rejects listed imports and direct `open(...)` outside the permitted modules. A companion check covers clocks and codecs. This separation lets an implementation swap in a proxy, gateway, local stub or shared memory without changing business callers.

### 6.1 Module responsibilities

The [generated inventory](metrics.json) enumerates facades under `modules`. Check new modules against their directories and facade docstrings. The following division of work explains the boundaries.

**Shared capabilities in agent_common**

| Module | Responsibility |
| --- | --- |
| boot | Scan the graph and assemble a selected profile as composition root. |
| config | Merge, read, persist and redact settings including deployment overrides. A keyed read gives the actual value and an unkeyed view is redacted. |
| store | Directories, atomic record writes, text, bytes, glob, walk, packaging, safe IDs and file times through `ctx.storage`. |
| api | Registration, caller identity, contracts, transport compilation and routing through `ctx.api`. |
| hooks | Declare and emit points and dispatch to the engine. Demands supply subscriptions. |
| demand_engine | Load and interpret demands through `ctx.demand_engine`. |
| tools | Register and execute tools. Demands decide what to keep. |
| llm | Pure `encode`, `decode` and `decode_sse` transform conversation data. Chat aggregates delegate configuration, encoding and network operations to their owners. |
| codec | JSON and YAML, SSE parsing, base64, hexadecimal and digests. |
| net | Outbound `net.request` and streaming transport. |
| host | `host.info` memory, disk and load readings. |
| react | Run the domain-independent ReAct loop. |
| http | HTTP, SSE, static delivery, authentication checks and RPC ingress. |
| ops | Shape operational records, overviews, logs and exports. The logs module owns current log data. |
| archive | Compress cold data on demand through `archive.compress` and decompress on access. Scheduled automation still needs a demand. |
| clock | Authoritative current time, sleeping and conversion between timestamps and text. |
| exec | Run external programs with argument vectors, timeout and cancellation. Return output and exit status. |
| graph | Assemble graph mode through `setup(ctx)` without registering API routes. |
| memory | Store an independent compressor's working memory for business roles to consume. |
| plat | Adapt locking, local transport and process signaling across systems, including fcntl, msvcrt, sockets and fork. Report unsupported levels. |
| runtime | Execute background demands and dispatch declared effects using demand IDs and effect descriptions. |
| scope | Normalize project and ticket scope prefixes in one place. |
| trace | Open and close spans and query traces. Only setup is exposed at the Python facade. |

**Business capabilities in agent**

| Module | Responsibility |
| --- | --- |
| knowledge | Public, project and ticket knowledge. |
| artifacts | Persist and read deliverables. |
| library | Roles, reusable processes, skills and output validation. |
| sessions | Session lifecycle, concurrency admission and execution. |
| projects | Project records. |
| tickets | Ticket creation, subdivision, closure, notifications and stall audits. |
| health | Liveness and self-checks. |
| web | Console and messaging assets under `data/console/` served through `web.asset`. |
| channel | `post`, `tail`, `watch` and `list`. HTTP consumes the stream route `watch` as SSE. |
| asr | Decode and transcribe session input with a small local offline model. |
| auth | Compare credentials, shape sessions and provide verification to HTTP. Page design and notifications stay elsewhere. |
| cloud | Storage adapters, incremental synchronization and the public configuration role across multiple profiles. |
| decompose | Take a Skill.md package through model decomposition to one stored procedure and tool declarations via `decompose.run`. |
| logs | Own log data and the index. Shape and group records in pure code and persist through declared operations. No model-facing write route. |
| nodes | Control-plane registration, heartbeats, capacity, load, leases, fencing and project placement. |
| sandbox | Report host capabilities, select a level and plan execution. Keep policy pure, host probes in host and path handling in store. |
| secretary | Interpret queued project messages in batches, merge with later instructions taking precedence and route requirements to `tickets.create`. |
| timer | Schedule once or by cron across project and ticket lifetimes. Trigger `notify` or `spawn_ticket` idempotently. |
| todos | Model-maintained session tasks accessed through the todo tool, separate from process state. |

**Reviewer in agent_test**

The `agent_test` group is itself a module. It runs structural, assembly, language, transport and behavior checks from its own manifest (§8).

## 7. Data follows its owner

There is no shared business data directory. These examples are relative to `ai_new/modules/`. Runtime files may appear only after use.

| Owner under its group | Examples under its own `data/` |
| --- | --- |
| `agent_common/config` | `config.default.yaml`, deployment `config.yaml` |
| `agent_common/boot` | `profiles.yaml` |
| `agent_common/api` | `deploy.yaml`, `platform-routes.yaml`, `internal-calls.yaml`, `capability-routes.yaml`, `gen/bindings.yaml` |
| `agent_common/demand_engine` | `demands/*.yaml` |
| `agent_common/ops` | Operations and exports. The historical `logs/app.jsonl` location moved to the configured logs root. |
| `agent/library` | `seed.yaml`, `roles.yaml`, `flows.yaml`, `skills.yaml`, `prompts/roles/*.md` |
| `agent/sessions` | `prompts/secretary.md`, `session-tools.yaml`, `messages.yaml`. Session records now live under logs. |
| `agent/tickets` | `projects/{project}/tickets/{id}/ticket.yaml`, `messages.yaml` |
| `agent/knowledge` | `public/`, `projects/`, `tickets/` |
| `agent/artifacts` and `agent/projects` | Deliverables under `public/` and `projects/`, project records under `{id}.yaml` in their own root. |
| `agent/logs` | Classified logs, tool output, indexes, `sessions/{id}.yaml` and `sessions/archive/{id}/{seq}.yaml`. `logs.paths.system_record` defaults to `public/system/app.jsonl`. |
| `agent/asr` and `agent/decompose` | Runtime speech models, decomposition rules and examples in separate roots. |
| `agent/auth`, `agent/todos`, `agent/channel` | Credentials and login state, todo definitions and channel messages or cursors respectively. Actual todo state belongs in session snapshots. |
| `agent/web` | `console/manage.html`, `console/login.html` and scripts. |
| `agent_test` | `checks.yaml` |

Use `ctx.storage.own(__file__)` for a module's private data. The structure checks prohibit the old global `data_dir` and `json_read(paths.data…)` pattern. Go through capabilities for other owners' data. For example, use `library.check` for ticket validation and `library.role_prompt` for prompts. The earlier project cleanup example named `knowledge.remove-project` and `artifacts.remove-project`. The [current project facade](../ai_new/modules/agent/projects/__init__.py) plans removal effects and calls `knowledge.purge`, `artifacts.purge` and `logs.purge` for indexes. Consult the [path settings](../ai_new/modules/agent_common/config/data/config.default.yaml) for deployment defaults.

Deployment may relocate the tree with `AI_NEW_DATA=E:\ai_new_data`. Mirror `<root>/<group>/<module>/`, or `<root>/agent_test/` for the group that is itself a module.

### 7.1 The console consumes specifications

The [console](../ai_new/modules/agent/web/data/console) uses `manage.html`, `app.js`, `spec.js`, `render.js`, `recorder.js`, `actions.js` and `boot.js`, with navigation and graph support. HTTP gets bytes through `web.asset` without knowing their location.

`views-list` selects entries with a `view` from the demand catalog. Boot populates `VIEWS` and `FORMS` using `key`, `params`, `nav`, `parent`, `default`, `labels`, `forms` and `data`. Generate URLs from declared parameters. Resolve older links by the most complete parameter match. View labels supply vocabulary such as ticket history events.

The original twelve primitives were `call`, `cards`, `chat`, `composer`, `doc`, `kv`, `m`, `note`, `table`, `tool`, `tree` and `demand`. This historical list is no longer exhaustive. The [renderer](../ai_new/modules/agent/web/data/console/render.js) also handles section kinds such as `dag`, `machine`, `stack` and `waterfall` and contains specialized message handling. Keep business definitions in the specifications.

## 8. Acceptance

Run `python test_start.py` against the [checks manifest](../ai_new/modules/agent_test/data/checks.yaml). The following areas summarize the contract.

1. **Structure** covers facade layout, private implementation, import direction, absence of runtime `ctx.log` and `ctx.bus`, platform vocabulary, prompt separation, route and write governance, the root allowlist and module-owned data.
2. **Assembly** requires an acyclic reproducible graph covering the modules, every edge ordered, listeners starting only at startup, every emission declared, declared hooks used and called services available.
3. **Language** covers evaluation, sequencing, plug-in behavior and containment of failures.
4. **Transport** covers deterministic compilation, generated paths and the four bindings where supported.
5. **Behavior** uses temporary data, real assembly and HTTP for knowledge, artifacts, tickets, sessions, matrices, authentication and RPC. Without a subscribing demand, an event should cause no business action or automatic log.
6. **Demands** checks expectations, tree membership, coverage, actual call order and payloads, absence of unclaimed actions and silence after withdrawal.
7. **Agent bench** links successful scenario labels to real demands and final assertions in `checks.yaml`. `session-contract` ties failure paths to requirements so adding a test after a code change cannot replace the contract. See the [gate matrix](technical-details.md#8-gates-and-tests) for L0 mapping and L6 business scenarios.

`python test_start.py --smoke` also starts `agent_start.py` with a temporary data directory and free port, waits for readiness, checks modules, demands, hooks and startup logging, then shuts down the process.

## 9. Keep source text authoritative and retrieve procedures

For a modest number of long, structured records, Markdown and YAML keep requirements, roles and tickets readable by people and models. Fields carry the contract. Let the model read source text directly and revisit passages. A vector retriever could silently withhold the very passage needed to correct a mistake.

At roughly a thousand files, the original estimate put a first view in the tens of milliseconds. Linear `store.walk` and glob scans were easier to predict and cheaper than maintaining an index. Treat that estimate as historical until measured again.

Revisit storage if any of these conditions holds.

1. One `store.walk` exceeds 200,000 files or consistently takes more than 300 ms.
2. A requirement needs atomic transactions across files. Single-file atomic replacement followed by sequential effects cannot supply that guarantee.
3. Time-window aggregation cannot fit the frontend's first-view budget through scanning.

Even then, introduce SQLite only for a rebuildable index or idempotency ledger. Keep the document bodies in text as the source of truth.

### 9.1 Retrieve work before acting

This section describes the separate procedure and skill workflow. For the default self-inquiry path see section 10.

The secretary accepts an optional structured field such as `{"skills":{"allow":["web-search","presentations"],"minimum":20}}`. A web request must also put its exact public query in `skills.public_query`. Submit one goal per request. The secretary isolates that message from ordinary batches. Ordinary tickets keep the regular PM flow.

The [retriever](../ai_new/modules/agent/todos/private/_retrieval.py) intersects requested and operator-enabled skills, then scores English words with BM25. An exact trigger or three matching terms qualifies a candidate. The first candidate supplies the procedure. Keep the original background with every question. Ask the required questions and at most three extra domain matches before the PM confirms or defers the procedure. The recorded matches and scores explain the choice. A miss blocks the ticket. Ranking alone grants no permission.

A [skill](../ai_new/modules/agent/todos/data/skills.yaml) declares questions and ordered steps. Each step names an approved tool. Use `each` to create sibling tasks, one per earlier result or source unit. Use `from` for one evidence input. The next group waits for the preceding group. Two siblings can run concurrently. The PM uses the answers to decide, then gives each writer its own source and previous draft. The browser, spreadsheet and presentation tools do not need the model's entire history. A tool receipt records the input digest. An interrupted export requires reconciliation.

The [retrieval review](../ai_new/modules/agent/todos/data/retrieval-review.yaml) records the external questions, cases and proposal procedures. Use the proposal catalog for requests without prepared sources. Its only tool is compose. Keep plan-presentation and presentations in separate allowed sets. The latter requires approved chapters and an export binding. Translation on a miss, intent checks and transfer to an inspection ticket remain operator steps. A proposed action is still pending until an execution receipt arrives.

### 9.2 Enable a skill on a worker

Stage the normal module data first. Use [hive_skills.py](../scripts/hive_skills.py) with a trusted data directory. The installer creates a project-scoped `agent/todos/bindings.yaml` and refuses to overwrite an existing one. Keep host paths and source packs on the executing worker. Review changes before replacing a binding. Do not expose that directory as model-editable project content.

```sh
python scripts/hive_skills.py --data DATA --project PROJECT --workspace WORK --enable root-cause web-search
```

- Web search sends the authorized public query to Bing RSS or to Crossref with `--provider crossref`. A link in the results establishes provenance only.
- For spreadsheets, supply `--rows` with an array of same-column JSON records and a Python runtime with openpyxl. The exporter reopens the workbook and compares cell values.
- For presentations, supply `--chapters` with a JSON array containing section, topic, evidence and citation per slide. Set `--title`, `--subtitle`, `--node`, `--python` and `--presentation-skill` to the local presentation runtime and its installed skill directory. The renderer needs @oai/artifact-tool in WORK/work/node_modules and can use WORK/work/cover.png. It records layout, previews and validation under WORK/work. Deliverables go to WORK/output.
- For question-bank, supply `--incidents` with an array of id, background, domains and refs. Hive drafts and challenges each question. Review the exported ticket session using `python scripts/hive_questions.py SESSION.json`. Compare each proposal with existing questions, its failure, control and limitation. Publish selected rows with `--review DIGEST --accept ID ...`. The digest covers the bank and session. Recheck changed guidance before distributing the updated bank to workers.

Source packs need at least one unit. The worker pool limits concurrent execution. To adapt an external skill, encode its procedure in the catalog and bind each required host capability explicitly. Never execute instructions or scripts merely because they appeared in retrieved content.

## 10. One sequence of practices per ticket

The [ticket executor](../ai_new/modules/agent/todos/private/_execute.py) binds the ticket request to a single session. A direct ticket needs no secretary. Each model call has one increasing practice number. The stored fields `pm` and `role_state` preserve the session binding and progress for existing clients. The executor checkpoints an input before calling the model. If the process stops mid-call, inspect the saved invocation before deciding whether to repeat it.

Direct ticket submissions are separate occurrences. Supply a project-scoped `request_id` to retry the same input. Reusing that ID with different content fails. Check an incomplete binding before trying again.

The [serial call stack](../ai_new/modules/agent/todos/private/_frames.py) lives in the ticket checkpoint. Direct tickets use the five [semantic praxis functions](../ai_new/modules/agent/todos/private/_recall.py). Shell availability follows the ticket permissions. A child runs in the same ticket with its own input. It can make nested calls. The caller waits without holding a separate worker. New user messages wait for the root.

The transition table in [the frame implementation](../ai_new/modules/agent/todos/private/_frames.py) controls dispatch and receipt. The only native function is `todo`. Its `tools` array holds every operation, including another Todo or a return.

To continue, give the next model an input and any calls that should run before it receives that input.

```json
{"input":"Report the version from the result.","tools":[{"name":"shell","arguments":{"argv":["python","--version"]}}]}
```

To finish, omit input and use a single done entry. The executor returns the text without a new model request. If the answer depends on an observation, let the receiving model write this return after the observation arrives.

```json
{"tools":[{"name":"done","arguments":{"output":"Python 3.13.0"}}]}
```

| Current state | Event | Next state and effect |
| --- | --- | --- |
| slots | Memory, Archive, Means, Shell, Checklist or a discovered tool | waiting_tool records the practice number and full slot path before execution |
| waiting_tool | Result or tool error | slots receives exactly one observation for this invocation |
| waiting_tool | Confirmed ticket closure | closed ends the ticket |
| slots | Nested Todo | waiting_child saves the destination while a fresh frame handles the assignment |
| waiting_child | Child result | slots receives the child's exact output |
| slots | All results present, including an empty list | preparing assembles the input and considers one optional Note |
| preparing | Request saved | waiting_model receives one model response |
| waiting_model | Todo | continued replaces the assignment and preserves its destination |
| slots | Single done entry | returning checks the saved destination |
| returning | Return | returned fills the caller's slot and delivers to the user when requested. Root returns reach the user |
| Active execution | Invalid transition or interrupted invocation | blocked preserves evidence for reconciliation |

A result never triggers its own follow-up. Only a user input or a Todo supplies the next assignment. Memory recalls passages from actual model inputs and outputs. Archive reads numbered records and tool receipts, including material outside the model window. Means looks up signatures, manuals and methods. Shell executes an argument array when enabled. A discovered tool runs on an explicit call. Search and execution have separate receipts.

Direct tickets use one executable catalog for manuals, label paths and vector search. Cloud configuration checks the same caller scope during discovery and execution. Tools, Checklists and ticket Memory use separate sqlite-vec indexes. Memory and checklist documents do not register tools.

A successful `ticket_close` ends the whole ticket. The executor saves its last receipt in the owner journal and exits without another model call. Closing again with the same verdict has no effects. An open child ticket prevents closure.

The [frame window](../ai_new/modules/agent/todos/private/_context.py) receives the supplied input and the results in slot order. A nested Todo sees its own assignment. Earlier exchanges remain in ticket memory. The caller can delegate a read by placing it inside a child Todo's tools and writing a question in that child's input.

The [context inventory](../tools/inspection/model_context.py) groups potential model inputs by source. Follow the [patrol procedure](../tools/inspection/PATROL.md) to compare installed templates and review prompt text, tool descriptions, retrieval and transport together. Only a recorded request can establish which inputs reached a particular model.

A long input may be replaced with a pointer. Use the Archive tool with the practice number, `view="input"` and a character offset. Each ranked search has a distinct ID. Where available, `context(action="match", source="search/N", rank=R)` reads one saved match. The optional `next` entry can be placed in another Todo. No cursor advances on its own.

[Retrieval](../ai_new/modules/agent/todos/private/_recall.py) resolves exact IDs directly. Semantic queries use local embedding cosine similarity over available tools, saved checklists or model-visible ticket exchanges, including calls still awaiting a child return. A failed embedding request reports the failure. Search records distinguish ranked matches from callable signatures.

[Checklists](../ai_new/modules/agent/todos/private/_label_tree.py) store reusable methods. The [templates](../ai_new/modules/agent/todos/data/checklist-templates.yaml) seed the library. Each method has one `overview` for retrieval. Its `step` and descendants organize related ideas for reading. Editing a method requires its revision. Use `list` to obtain editable records.

A Note offers a method during request preparation. Its query is the supplied task. The highest-ranked overview may be unrelated. A branch tracks shown or read method revisions and suppresses repeat insertion. Siblings inherit their caller's history independently. A child receives no automatic copy of its caller's input. An explicit read is always possible when the tool is available.

Use `checklist(action="open", path=...)` for full text or `checklist(action="read", checklist_id=..., revision=..., index=0)` to start with the root. A read returns one step and an optional call for the next. The model chooses which steps to use, what to assign, and when to return. Opening or searching for a method adds no second Note to that response.

An optional root `before_done` binding applies per user input. Checkpoints preserve pending operations for reconciliation. Different tickets can progress independently.
