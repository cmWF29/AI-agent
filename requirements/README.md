# Direct ticket system

[Console operations](../ai_new/modules/agent_common/demand_engine/data/console.yaml) and [startup recovery](../ai_new/modules/agent_common/boot/data/profiles.yaml) are the entry points. [Demand YAML](../ai_new/modules/agent_common/demand_engine/data/demands) defines intent, ordered steps, expected calls and allowed effects. The model chooses the work. Hive preserves the input, executes the selected operation and returns its receipt.

## Review system settings

Use **Settings** in the sidebar to compare this process with the next startup.
[settings-control](../ai_new/modules/agent_common/demand_engine/data/demands/settings-control.yaml)
declares the editable fields and validation ranges. An authenticated console session
or the loopback-only open console can save changes. Node access tokens cannot.
Saving checks the deployment revision and writes a single
`agent_common/config/console-overrides.yaml` in the selected data root.
Every process sharing that root reads the override on startup. Reset removes an
override on save. Restart affected Hive processes and reload the browser.
Review the running column after restart. If a deployment change invalidates a profile
reference, reconcile the override with the new deployment before starting.

Create profiles from configured services. Credentials and addresses stay on the host.
The local default aliases PC. Relay keeps a separate default. Profiles copied from
PC follow its model on the relay. A saved local model choice becomes active again
when the route returns to local mode unless reset. Configure the PC resident
and relay processes with the matching data root and restart them for model changes.
An embedding change can require new indexes. A saved setting does not prove service
availability or rebuild any index. Ordinary tickets can override their Note response
default when created. A rebuilt fork has its own independent choice.

## Adapt a Skill

Open **Library → Skills & Notes** in the signed-in console. Import a Markdown file
or paste the source, then choose **Preview with local model**. Hive uses the same
local-only preview for the tool action `checklist.adapt`. Supply the source text in
`markdown`. The draft contains a proposed situation, linked tools, ordered steps
and a separate list of unverified prerequisites. Each step initially receives the
preceding output. Review those dependencies before sharing the method.

Install a reviewed draft with **Install Checklist** or `checklist.save`. Check its
contents on reload or with `checklist.open`. Commands and dependencies remain separate
project operations. Use an authorized project ticket for installation and verification.
**Indexes → Sync and search** checks the active embedding service and retrieval order.
For a release, `python scripts/local.py --refresh-seed tools` or
`--refresh-seed checklists` runs the same Library operation on the packaged data.
It uses local embeddings and excludes live projects and conversations.
Only `checklist.run` starts the declared steps. Check their actual receipts.

For guided practice the owner may select an action in **New ticket options →
Required before completion**. The root receives that form until a successful receipt
returns. A successful run records collection of all steps, including any failed tools.
Leave this option empty when assessing independent choice.

## Review a release

First installation, startup sync and test staging use the same
[release list](../ai_new/modules/agent_common/boot/data/profiles.yaml).
Add or retire module data there and run `python -B test_start.py --only release-sync`
from a Git checkout to check tracked paths and verify seed digests. An unpacked
release works without Git. Only verified command, MCP and shared vector seeds
can populate missing files. Existing site data stays local.

### Check attachment access

On the storage host, run `python -B agent_start.py --check-artifacts` under
the service account before and after deployment. Use the same working directory,
Python environment, `AI_NEW_DATA` and optional `AI_NEW_NODE_CONFIG` as the service.
With no external data root the check uses each module's data directory.
Stage the configuration and demand files before the first check. The command
exits before release sync and service startup. It reads the effective publication
paths without writing configuration, taking locks or creating directories.

Exit 0 means the local checks passed for the displayed account. Exit 1 reports
failure or an inconclusive check. A remote client reports `remote_storage`
and root reports `privileged_identity`. Repeat the check on the storage host
as its service user. For `configuration_unavailable`, check that the deployment
files are readable and the configured paths stay under the artifact directory.

For `index_access`, `lock_access` or `directory_access`, review ownership and
permissions with the storage administrator. The service needs the existing
index and lock files and must be able to create and replace files in the
containing directory. `index_invalid` indicates an unreadable YAML structure.
Inspect a trusted copy before repairing the index. A `first_use` message
identifies missing files or directories. The check uses the nearest existing
parent to assess creation access.

The check covers shared directory prefixes only. It cannot establish that a
particular ticket path, disk quota, lock acquisition or atomic replacement
will succeed. On Windows verify directory and file ACLs separately. Confirm
delivery independently through Ticket Files.

## Change a numeric setting

Edit [platform settings](../ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml)
or [checkpoint settings](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-fork.yaml).
[Bootstrap](../hive_policy.py) reads the selected demand directory once per process.
Stage the matching YAML in the active data root and restart. The console receives only
public fields. Explicit deployment overrides belong in the node configuration.
Run `python test_start.py --only numeric-policy` to check sources and changed settings.
Run `python test_start.py --smoke --browser` for assembly and browser behavior.

## Trace a model request

Start with [frame events and input sources](../ai_new/modules/agent/todos/data/execution.yaml)
and [the prompt demand](../ai_new/modules/agent_common/demand_engine/data/demands/todo-prompt.yaml).
Follow selected keys into [the text](../ai_new/modules/agent/todos/data/prompts.yaml).
Replay exposes the frame, trigger, caller, channel, selected fragments and incoming receipt IDs
in `detail.origins.state`. The [request check](../ai_new/modules/agent/todos/private/_inputs.py)
checks spans and call bindings after window fitting. The model decides what to do.

Automatic Tools, Checklist Notes and Memory use separate shortlists of up to
`recall.candidates` eligible vector matches each. Change **Candidates per collection**
in Settings. The [PC profile](../ai_new/modules/agent_common/config/data/pc-model.yaml)
sets `todos.recall_selector.enabled` and the selector's own `think` flag. Each
independent local request contains the assignment or excerpt, optional authored
activity and numbered descriptions. An excerpt notice gives the original
assignment length and Archive access. A shortened assignment keeps the first and
last `context.assignment_edge_chars` characters of each authored field, including
spaces and line breaks. Plain input counts as one field. The model and retrieval
use the same ranges when the input alone exceeds the budget. Archive offsets
refer to the original characters. Local selectors also see the current batch's
receipt statuses and recorded process codes, or the latest rejection and whether
any calls ran. The authored query stays separate. A failed or repeated receipt or
a rejected submission gives Notes an additional event query. Each candidate keeps
its best score across the current queries in a single shortlist. Each selector can
choose any ordered subset, including none. Tools and Memory return candidate
numbers. For each selected Note the selector cites a numbered source from the
assignment or current practice. An unresolved citation affects only that choice.
Unavailable selection supplies no
automatic matches. A correction selects Notes again. Reselected revisions keep
their visible numbers. New methods cannot take a previous method's number or an
invalid index from the rejected submission. Explicit lookups,
fixed entries and links from visible Notes remain independent.

Compare `tool_lookup.rerank`, `note_lookup.rerank` and `memory_lookup.rerank`
in Diagnostics with the actual request and offered schemas. The selector's
description of the task and each Note's cited source stay in the diagnostic
record. A citation identifies text. The model judges relevance.
Check the candidate number against the visible Note index and linked
tools. Only a submitted call runs a tool.

Keep fixed model text in the owning YAML. Todo uses [prompts.yaml](../ai_new/modules/agent/todos/data/prompts.yaml).
Other modules use their own `data/messages.yaml` and tool contracts. Pass user data,
external results and model outputs as values. Run `python -B test_start.py --only prompt-sources`.
The [source check](../ai_new/modules/agent_test/private/_text_gate.py) discovers production Python
files, follows text assembly and tool callbacks, and checks template bindings.
Static analysis cannot establish runtime provenance through arbitrary dynamic dispatch.
Verify the actual request and returned evidence when extending an input path.

## Trace a field

1. Open [ticket-message.yaml](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-message.yaml). Its `input` lists the accepted fields. The `with` block sends `input.interrupt` to `tickets.send`.
2. Open [tickets/data/api.yaml](../ai_new/modules/agent/tickets/data/api.yaml). Each route declares `in` and `out`. The update passes `interrupt` to `tickets.append` alongside the stored `Journal`.
3. Open [structures.yaml](../ai_new/modules/agent_common/api/data/structures.yaml) to expand `Journal`, `Frame`, `Todo`, `Operation`, `ToolResult` and `TodoReturn`. A suffix `?` permits omission or null. `[]` denotes a sequence and `|` lists alternatives. `map` holds keyed data, `value` carries an opaque value such as a stored document.
4. [The registry](../ai_new/modules/agent_common/api/private/_registry.py) binds named requests before services start. [The checker](../ai_new/modules/agent_common/api/private/_structures.py) rejects unknown or mistyped fields and invalid replies. Stored tickets, ticket options and journal headers use the same checks on recovery and retry. A failed call returns the error structure with any partial receipt. The effect runner can relay fields from its explicit `echo` input.

## Trace one request

| Need | Open first | Implementation |
| --- | --- | --- |
| Sign in and manage projects | [Console](../ai_new/modules/agent/web/data/console) | [Authentication](../ai_new/modules/agent/auth) and [workspace](../ai_new/modules/agent/projects) |
| Persist the ticket before dispatch | [ticket-create](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml) | [Ticket journal](../ai_new/modules/agent/tickets/private/_journal.py) |
| Run, append, pause or recover | [ticket-run](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-run.yaml) and [ticket-recover](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-recover.yaml) | [Ticket owner](../ai_new/modules/agent/tickets) and [scheduler](../ai_new/modules/agent_common/runtime) |
| Inspect every model-facing instruction | [Text, controls and diagnostics](../ai_new/modules/agent/todos/data/prompts.yaml) and [ordering](../ai_new/modules/agent_common/demand_engine/data/demands/todo-prompt.yaml) | [Assembly](../ai_new/modules/agent/todos/private/_contract.py) and [model call](../ai_new/modules/agent_common/demand_engine/data/demands/todo-infer.yaml) |
| Dispatch child work and return its output | [Transitions](../ai_new/modules/agent/todos/data/execution.yaml) | [Frames](../ai_new/modules/agent/todos/private/_frames.py) and [execution](../ai_new/modules/agent/todos/private/_execute.py) |
| Recall practices, executable tools and methods | [Tool labels](../ai_new/modules/agent/todos/data/tool-labels.yaml) and [checklists](../ai_new/modules/agent/todos/data/label-tree.yaml) | [Recall](../ai_new/modules/agent/todos/private/_recall.py), [vector indexes](../ai_new/modules/agent_common/store/private/_vectors.py) and [archive](../ai_new/modules/agent/todos/private/_context.py) |
| Select and execute a tool | [Catalog](../ai_new/modules/agent_common/demand_engine/data/demands/todo-tools.yaml) and [operation](../ai_new/modules/agent_common/demand_engine/data/demands/todo-operation.yaml) | [exec and project tools](../ai_new/modules/agent_common/tools/data/builtins.yaml), [ticket](../ai_new/modules/agent/tickets/data/builtins.yaml), [Todo](../ai_new/modules/agent/todos/data/builtins.yaml) |
| Deliver files and inspect recorded turns | [todo-publish](../ai_new/modules/agent_common/demand_engine/data/demands/todo-publish.yaml) and [ticket-replay](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-replay.yaml) | [Artifacts](../ai_new/modules/agent/artifacts) and [replay](../ai_new/modules/agent/todos/private/_replay.py) |

## Follow a reply back to the request

One ticket owns one journal. Its stored `pm` is the journal ID. The model decides
relevance, work, delegation and completion. Hive preserves evidence even when a
reply contradicts it. Follow a disputed file claim through these boundaries.

| Boundary | State change and record to check |
| --- | --- |
| Admit | Create persists the request before dispatch. A follow-up queues a new root. An interrupt replaces outstanding work at a safe boundary. A pending operation with an uncertain outcome needs explicit acknowledgement. |
| Run | One owner advances a stack under a claim. Pause and allowance exhaustion preserve the checkpoint. Resume continues from that checkpoint. Close ends execution. Lost ownership cannot commit new work. |
| Prepare | `slots → preparing → waiting_model`. The current assignment and fresh batch or rejection drive the request. Trace each shortlist, independent selection, visible Note, Memory excerpt and tool schema in the recorded request. An offer proves no invocation. |
| Decide | A rejected batch returns to `preparing` with its diagnostic. It executes no prefix. A valid decision enters `slots`, `children` or `returning`. A blocked decision follows its explicit recovery transition. |
| Act | `slots → waiting_tool → slots`. Persist the invocation before its effect. Bind its success, failure or unconfirmed outcome to that invocation. The close operation ends in `closed`. An interrupted write with no confirmation is never automatically repeated. |
| Delegate | `children → waiting_child → children`. Each child gets its assignment and selected earlier sibling returns. Local calls run between delegates in submitted order. Checklist runs collect each step through the same stack. Collection resumes the caller. |
| Return | `returning → returned`. A child returns to its caller and may also deliver to the user. A root delivers directly. Each delivery retains the reply, ordered receipt identities and confirmed file revisions. The compact journal timeline supplies the branch boundaries and rejected submissions. |
| Inspect | [Replay](../ai_new/modules/agent/todos/private/_replay.py) projects a reply's own receipts, including returned descendants. A rejection counts once per submission. Issuing rounds can precede collection. A missing record is unknown. A newly observed private workspace file shows presence only. Check a published attachment by downloading its retained revision. |
| Fork | [Checkpoint](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-fork.yaml) restores the recorded stack and practice prefix. It uses the same interpretation, slot execution, collection and delivery projection. Private files and optional learning stay in the branch. Inspect the recorded inventory and publication bytes before discarding its results. |

For a targeted check run `python -B test_start.py --only ticket-path --case test_response_evidence_scopes_rejections_children_and_late_parent_calls --case test_workspace_snapshot_is_scoped_bounded_and_never_reconstructed --case test_fork_exec_private_files_and_recovery`.
Run `python -B test_start.py --only web-panel --browser` to exercise the console.

In **Activity**, open a recorded PC decision. **Fork checkpoint** starts one private
branch immediately. It resubmits the recorded input and runs the model's chosen
tools. Check the model and possible charges before starting. **Compare prompts**
opens the single-decision comparison. Its **Fork checkpoint** tab offers a rebuild
with current prompts and recall. **Compare prompt or Note changes** adds one
branch for each nonblank change. **Continue** follows the original branch settings.
Save the trace and any private files before closing. Reopening a checkpoint starts
a new run.

## Change a requirement

1. Start with the entry point and edit the owning YAML. Use `when`, `append` and `call`. A failed call or effect stops the sequence. Completed writes remain visible.
2. Follow each call to the owning module's `data/api.yaml`. Keep direct business calls in [internal calls](../ai_new/modules/agent_common/api/data/internal-calls.yaml) and aggregate dependencies in [capability routes](../ai_new/modules/agent_common/api/data/capability-routes.yaml). Only the console allowlist is exposed through HTTP.
3. Bind behavior to [checks](../ai_new/modules/agent_test/data/checks.yaml). [Architecture checks](../ai_new/modules/agent_test/private/test_minimal_contract.py) trace reachable declarations. [Ticket checks](../ai_new/modules/agent_test/private/test_ticket_path.py) exercise real storage, dispatch boundaries, returns and replay with synthetic inference.

When changing a frame transition, use the same [frame owner](../ai_new/modules/agent/todos/private/_frames.py)
and [completion projection](../ai_new/modules/agent/todos/private/_completion.py) for execution, recovery
and checkpoint forks. Add the source state and event to an asserted case's `observes` list
in checks.yaml. For example, `preparing.request` identifies the request from its issuing state.
Read the destination from [execution.yaml](../ai_new/modules/agent/todos/data/execution.yaml).
Exercise the producer and check its downstream result, including a failure or corrupted record.
The model decides whether a result meets the goal.

Run `python -B test_start.py --only architecture --only test-discovery --only gate-feedback`
to exercise the transition matrix, source checks and gate mutations. The [write check](../ai_new/modules/agent_test/private/_state_gate.py)
detects direct field updates and local aliases. Dynamic keys and arbitrary calls still require
review of the actual inputs and receipts. Have a fresh reviewer inspect all affected paths.

## Check a regression offline

Use `python -B test_start.py --inspect-demand ID` to read the demand source, calls,
effect demands, case mappings and observed event requirements. Suite tags appear
separately. Inspection does not execute any tests.
Run `python -B test_start.py --only ID --case NAME` with one check ID and repeat
`--case` for more tests. Use a unique method name or `Class.method`. Omit `--case`
to rerun the whole check. For checks marked `browser: true`, the inspection
command includes `--browser` in its rerun instructions. Without that flag
the browser test remains unrun. The summary reports unittest counts and the
separate smoke and browser results. A failure in any requested step fails the run.

In [checks.yaml](../ai_new/modules/agent_test/data/checks.yaml), add an optional
`cases` list under the owning check. Each entry needs `test` in the same name
format. A listed case must run and pass. Use `demands` to select IDs from the
check's list. Override the check's guidance with `asserts` for the observable
expectation, `on_failure` for where to trace a discrepancy and `forbidden_fix`
for changes that would hide it. Verify the assertion fails when the behavior
breaks. Leave decisions to the model and verify UI behavior separately.

The runner checks module registration, demand links and all source-state/event
links before selecting tests. A bound case with `asserts` must execute a unittest
assertion in its body. For `observes`, the runner checks the actual transition
record, destination and return value against the active rule. These checks expose
empty cases and missed events. Review the behavioral assertions and negative
controls to assess the strength of the evidence.

Run `python -B test_start.py --smoke --browser` on stable sources before release.
The [CI workflow](../.github/workflows/hive.yml) uses this entry point on pushes
and pull requests. Install the dependencies in `scripts/requirements.txt`,
Playwright and Chromium first. In a checkout the runner compares timestamps and
content digests of tracked and unignored new files before and after the run.
Changes invalidate the combined result. Repeat the command after edits finish.

## Run an authorized live benchmark

Install Playwright and Chromium. Supply an external UTF-8 JSON array with one
object per case. Each object accepts only `prompt`, its lowercase `sha256` in hex and
a nonempty `answers` array. Hash the exact UTF-8 prompt, preserving whitespace
and using LF line endings. A new batch always creates fresh tickets.
Keep the cases and the result file in a private directory outside the checkout.

```text
python -B test_start.py --benchmark cases.json --base-url https://hive.example.org --project demo --profile pc --results run.json
```

Use the project ID and model profile from the intended console. For a sign-in
page set `HIVE_BENCHMARK_USER` and `HIVE_BENCHMARK_PASSWORD` in the process
environment. Use `--allow-self-signed` only for a trusted test endpoint. It
disables browser certificate checks for this run.

This command can incur charges and execute tools. It starts a separate headless
browser and submits the original requests concurrently through **New ticket**.
Each case has an isolated browser context with its own login and draft.
Only the profile is selected. The normal console generates titles and uses its
configured defaults. The driver checks outgoing text against each case, records
the acknowledged ticket IDs and waits in **Conversation** without a round limit.
It downloads the root reply as Markdown and saves it alongside the expected
answers. Exit zero means every root returned. Assess correctness separately.

After an interruption run the same command with the same file paths and case
order. Keep the private results file intact. Each acknowledgment includes the
batch UUID in its local digest. The UUID stays out of ticket requests. The
driver rejects rows copied from another batch. It retains completed rows
and resumes only this batch's acknowledgements matching the console origin,
project, profile, prompt digest and submitted request ID. It leaves paused or
blocked tickets untouched. An unconfirmed submission blocks automatic retries.
Use a fresh result path only for an intentional new batch. The ordinary test
suite uses synthetic inference and never submits to this endpoint.
