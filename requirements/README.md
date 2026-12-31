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
On upgrade, remove retired `sessions.context.tool_output_chars` overrides.
The tool receipt budget now follows the active window and `policy.context.receipt_divisor`.
Remove any saved `profile.<name>.schema_retry` entries from
`console-overrides.yaml` before restarting. Unknown settings block startup.
If you customized Memory settings, remove retired `todos.summary_profile`,
`todos.summary_think`, `policy.recall.summary_*` and `profile.<name>.wire_schema`
overrides. Remove the two retired Todo fields from any locally edited
`pc-model.yaml`. Unmodified installations receive the current profile on release sync.

Create profiles from configured services. Credentials and addresses stay on the host.
The local default aliases PC. Relay keeps a separate default. Profiles copied from
PC follow its model on the relay. A saved local model choice becomes active again
when the route returns to local mode unless reset. Configure the PC resident
and relay processes with the matching data root and restart them for model changes.
The [PC resident](../scripts/resident.ps1) first waits for the local rank
server to reserve its configured GPU memory. For the native chat profile,
the resident fits the bundled decoder before starting the single Ollama
service for embeddings. It verifies the configured embedding placement, the
independent decoder slots and their windows before exposing the loopback chat
adapter. In **Recall selector → reranker**, Hive uses a single vector ranking
per collection for Tools and Notes and calls the local rank server for Memory. In **chat**
mode the PC chat model selects all three collections. The local rank server
always scores Knowledge excerpts. Changes apply after restart.
Use [resident provisioning](../README.md#use-a-pc-for-inference) for the
cache location and recovery steps. On upgrade, check the model, tool delimiters and thinking setting
in the installed [PC profile](../ai_new/modules/agent_common/config/data/pc-model.yaml).
The release preserves local edits and the console's saved model selection can
override the profile. The native Qwen3 adapter renders the tool menu and
call envelopes at the decoder boundary. Inspect generation and embedding status independently through
[ticket-models](../ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml).
An embedding change can require new indexes. A saved setting does not prove service
availability or rebuild any index.

### Check fixed model windows after upgrade

Stage the same [platform contract](../ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml)
on the node and resident. Under `settings.model_windows`, the managed
[Qwen3-14B](https://huggingface.co/Qwen/Qwen3-14B#processing-long-texts)
slot defaults to 16K tokens and uses YaRN only for windows larger than its
native 32K context. The [DeepSeek models](https://api-docs.deepseek.com/api/list-models/)
have a combined window and a separate output limit. The output allowance
also respects remaining space and any smaller request limit.

After restarting both services, compare **Settings**, the ticket model
picker and the resident's per-slot `n_ctx`. Older deployment and console
window overrides remain stored. The selected models use their read-only
contract values automatically. Reset an inactive console override to discard
it, or switch to an unlisted model to use it again. A custom PC copy can
still choose a smaller logical budget within the physical slot.

## Check ranker compatibility

Upgrade the PC resident and the Hive node together. Stage the same
`platform-contract.yaml` on both and restart the resident before the node.
If release sync preserved local edits to `agent/todos/prompts.yaml`, merge
`recall.reranker_query` and the Memory and Knowledge `reranker_instructions` from
[the current prompts](../ai_new/modules/agent/todos/data/prompts.yaml).
Hive supplies the complete instruction and query for each scored collection. The
bundled server reads its ranking template directly from GGUF metadata.

The resident checks the original Hub file and stores a separate copy under
`HF_HUB_CACHE/hive-rerank/<derived_sha256>.gguf`. Reserve room for both files.
Only the rerank template and any required alignment padding change. The resident
verifies the copy against `reranker_model.derived_sha256` before publishing or
reusing it. For a damaged copy, stop the resident and remove that copy only.
The next start can rebuild it offline from the verified original.

Check the loopback rank server's `GET /props` for the loaded `model_path`
and `model_alias` at startup. The alias must equal the derived digest.
Hive checks the returned model identifier on each ranking response.
When updating the source pin, verify the GGUF tensor directory end
(`header_bytes`), `alignment`, template including its trailing newlines and
derived digest together. Compare the tensor bytes with the original.

The pinned CUDA ranker defaults to Q8 KV. Switching only its KV format to
Q4 moved two identical query and passage pairs below the selection threshold.
The ranker's GPU compatibility list excludes Q4. The chat cache is independent.

1. Check the running server arguments and weight digest. Rebuild one recorded
   decision in the console, keeping the query, document order and batches fixed.
2. Vary one option at a time. Compare raw scores, ordering, selected positions
   and excerpts actually shown to the Todo before accepting a faster preset.
3. Run fresh concurrent web tickets. Measure queue time, rank latency and
   generation throughput. Assess relevance separately.

## Add a project reference

Select a project and open **Library → Knowledge**. Import a UTF-8 text or
Markdown file. Reimport the same name to replace it. The project publishes a
new generation only after local indexing succeeds. All its tickets can use this
generation. Choose a source reference to read the first segment or search in
the same tab. Removing a source retires the current index. Past ticket records
can still contain previously disclosed excerpts.

On entry to a Todo, Hive searches with its immediate assignment. A dedicated
local reranker sees candidate file names and original passages. Only whole
selected excerpts that fit the window reach the Todo's provider. Private
Memory indexes authored inputs separately. The read-only means tool accepts
collection `knowledge` and a search, `*` to list sources or a displayed
reference to read directly. Direct reads work without ranking. Their references
include the generation and expire on edits. A rebuilt private branch uses a
snapshot taken when that branch opens. See the
[library contract](../ai_new/modules/agent_common/demand_engine/data/demands/library-control.yaml).

## Adapt a Skill

Open **Library → Skills & Notes** in the signed-in console. Import a Markdown file
or paste the source, then choose **Preview with local model**. Hive uses the same
local-only preview for the tool action `checklist.adapt`. Supply the source text in
`markdown`. The draft contains a proposed method path, situation, ordered steps,
a short `focus` question for each step and a separate list of unverified prerequisites.
Review the questions together as the optional Note. Each becomes the entire
question assigned to one Todo on a run. Each step initially receives the
preceding output. Review those dependencies before sharing the method.

Install a reviewed draft with **Install Checklist**. For an owner import,
keep the original Markdown with the method. **View original SKILL.md** reads
the current verified UTF-8 source. A provenance URL alone does not contain
the original. Replacing the source keeps the other methods on their own
revisions. Removing the last method referencing a source removes its stored
copy. This is the current source, without a version history.

Adding a missing original to a bundled method still permits future method
updates. The attachment follows the update only for the same source and
version when the release supplies no original. Editing the method itself
or replacing a bundled original protects that local revision from upgrades.

The Library accepts a reviewed JSON array of methods. Each item has
`path`, `overview`, `focus`, `step` and `tree`, with optional `provenance` and
`markdown`. A batch saves in one operation or makes no changes. A separate
source attachment batch uses `provenance.source`, optional
`provenance.version` and `markdown` to fill missing originals by exact match.
It never downloads a URL or overwrites a different original. Keep each
batch within the normal console request size. Internal storage nodes use
the larger document transfer allowance for the complete old and new
Checklist catalogs in one compare-and-swap request.

The model can save a method with `checklist.save`. That action only records
the structured method and keeps an existing original on edit. A preview
alone does not save its source. Check the method on reload or with
`checklist.open`. Commands and dependencies remain separate
project operations. A Skill has no ownership of commands saved through
`project_tool`, including commands registered while a step runs. Removing a
method retires its Note and Checklist. Remove unwanted commands separately
in **Library → Tools**. Method changes prune unused Checklist vectors and
embed missing paths and situations. This does not train the model. A pending
refresh can be retried through **Indexes**.
Use an authorized project ticket for installation and verification.
**Indexes → Sync and search** checks the active embedding service and retrieval order.
For a release, `python scripts/local.py --refresh-seed tools` or
`--refresh-seed checklists` runs the same Library operation on the packaged data.
It uses local embeddings and excludes live projects and conversations.
Only `checklist.run` starts the declared steps. Check their actual receipts.
Children can return work, deliver replies directly and publish attachments.
Only the root Todo can call `ticket_close`. Operator controls remain independent.
Delegating work inside a Checklist keeps the running step visible to descendants.
A new run starts a nested method. A return resumes the caller.

For guided practice the owner may select an action in **New ticket options →
Required before completion**. The root receives that form until a successful receipt
returns. A successful run records collection of all steps, including any failed tools.
Leave this option empty when assessing independent choice.

### Sources of the bundled methods

The [Checklist catalog](../ai_new/modules/agent/todos/data/checklists.yaml)
includes reviewed adaptations for operations, workplace tasks, product management
and reasoning. Hive groups the procedures into linked steps and adds a situation
and a focus for each step. Each method's provenance identifies the original file,
revision, license and changes. These methods install no commands or connectors.

| Source | License |
| --- | --- |
| Anthropic, Knowledge Work Plugins | [Apache License 2.0](Apache-2.0.txt) |
| Pawel Huryn, PM Skills | MIT, full notice in the catalog |
| Aleksei Ponomar, Thinking Toolkit | MIT, full notice in the catalog |

## Review a release

First installation, startup sync and test staging use the same
[release list](../ai_new/modules/agent_common/boot/data/profiles.yaml).
Add or retire module data there and run `python -B test_start.py --only release-sync`
from a Git checkout to check tracked paths and verify seed digests. An unpacked
release works without Git. Only verified command, MCP and shared vector seeds
can populate missing files. On upgrades, an existing Tools or Checklist
index receives new and updated embeddings only for verified release digests
with a matching index identity. The merge preserves local records. Ticket Memory stays local.

Sync preserves an edited `agent/todos/prompts.yaml` as a whole file. When
upgrading a customized copy, merge the current
[recall templates](../ai_new/modules/agent/todos/data/prompts.yaml) and review
`selector_collections.memory` before startup. The Tools template
`recall.selector` controls Tools alone. Keep the assignment source label.
Remove the retired argument, delegated receipt and repeat templates and the
old selector labels for receipts, activity and rejection. Keep the main
Todo's receipt and correction templates and Memory record format.
For the main Todo, remove the old shared `system.tools.notes` instruction and
merge `recall.notes`, `recall.ranked`, `recall.opened`, `recall.method_link`,
`recall.note` and `recall.focus`. The shared heading explains how to use the
Notes. Each focus has its own line.

For workspace copies of oversized text, merge the `recall.overflow` variants,
`recall.pointer`, `recall.pointer_unavailable`, `recall.assignment_source`,
`recall.assignment_unavailable`, `notice.reference`, `notice.arguments` and `notice.result`.
Remove `recall.archive_page` and `notice.size`.

For Todo delegation, compare the whole local prompt file with the release.
Merge the current Todo control with both forms and its descriptions,
`system.base.window_note` (moved from `state`), `system.state.no_history`, `recall.evicted`,
`system.rules.organize`, `system.rules.batch`, `system.state.same_brief`,
`user.brief`, `user.handoff`, `recall.memory_handoff`, `directory.briefs.todo`,
`requirements.guides.todo`, `requirements.guides["todo.delegate"]`,
`validate.handoff_exclusive`, `validate.unchanged_handoff`,
`schema_errors.retired_handoff` and `journal_errors.handoff`. Compare the entire
[execution contract](../ai_new/modules/agent/todos/data/execution.yaml) too.
The `transitions.waiting_model.handoff` event must lead to `returned`.
The four assignment fields share validation rules. Keep the separate
`checklist.run` descriptions in `builtins.yaml` when merging updates.
Remove the old handoff confirmation block
and its validator messages. For Checklists merge the current
`checklist_run` templates, run description, completion guide and argument
diagnostics from `prompts.yaml`, including `schema_errors.retired_assignment`
and `recall.conflicting_revision`.
Update `agent/todos/builtins.yaml` and verify the installed Checklist contract.
Rebuild archived inputs that offered the retired assignment option to use
the current menu.

Stage the updated `platform-contract.yaml` before startup. Its
`tickets.history_note_chars` governs the `ticket_note` tool. The Workspace note
in ticket details uses `tickets.note_chars`. The current `todo`, `memory` and
`checklist` interfaces have new tool signatures. Verify the installed definitions
in **Library → Tools** and run **Indexes → Sync and search** for Tools.
Changing the history limit also changes the `ticket_note` signature.

For a single Windows host, keep storage and the signed-in console on that
host. Forward only the guarded loopback listener. Preserve the browser Host
and Origin at the proxy. The relay checks anonymous denial and stops on an
unexpected login policy. Check the local console before resuming forwarding.

Before an upgrade or restore, pause forwarding and new work, let active work
finish, then stop the node, resident services and all other writers. Confirm
they stay stopped, including scheduled restarts. Back up the entire quiescent
data root together with its release manifests, SQLite databases and any WAL
and shared-memory files, shared indexes, attachments and configured external
workspaces. Preserve ownership and access permissions. Restore the matching
release, settings and complete data set together while all writers remain
stopped. Check shared resources separately before resuming tickets.

Use one release at a time. Startup serializes release writers and resumes
interrupted publication. Existing readers can see individual replacements.
Avoid mixed-version rolling upgrades. Remote nodes have no coordinated
version barrier or cluster-wide recovery guarantee. After an interruption
check stored receipts and the target of each uncertain action before retrying.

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

## Compact existing logs offline

New journal rows and large wire and context records use gzip when it saves
space. **Settings → Storage and locking** controls the threshold and level.
Replay and recovery read both formats. The SQLite body can contain plain
JSON text or a gzip BLOB. Wire and context paths keep their original names.
Use the storage text API or check for the gzip signature before decoding
these files directly. Older storage readers cannot decode compressed data.

To compact historical records, stage the matching demand and store YAML,
stop all readers and writers, and run as the local storage service account.
Use the external data root and its normal environment.

    python -B scripts/compact_logs.py --data-root <AI_NEW_DATA>
    python -B scripts/compact_logs.py --data-root <AI_NEW_DATA> --apply

The preview reports potential payload savings before SQLite page overhead.
Apply verifies one temporary file at a time beside the original, replaces
only smaller verified files and reports the actual change in file lengths.
Check skipped files and errors. A SQLite sidecar can indicate an interrupted
transaction. Leave it in place and investigate with the storage service stopped.
Rerunning the command leaves compressed files unchanged.

## Trace a model request

Start with [frame events and input sources](../ai_new/modules/agent/todos/data/execution.yaml)
and [the prompt demand](../ai_new/modules/agent_common/demand_engine/data/demands/todo-prompt.yaml).
Follow selected keys into [the text](../ai_new/modules/agent/todos/data/prompts.yaml).
Replay exposes the frame, trigger, caller, channel, selected fragments and incoming receipt IDs
in `detail.origins.state`. The [request check](../ai_new/modules/agent/todos/private/_inputs.py)
checks spans and call bindings after window fitting. The model decides what to do.

The root, each child Todo and each Checklist step own their respective
outcomes. At each level the model manages its assignment. It can reason,
use tools and return directly when that suffices. With `todo` it can delegate
distinct, smaller parts. The optional `receive` field passes selected replies
by the positions of earlier Todo calls in the same batch, starting at one.
A child or Checklist step can return what it checked and what remains
unresolved. An empty lookup reports the outcome of that search. The caller
decides whether further work would help.
The root answers the user.

When a Todo no longer needs to resume, it can transfer the remaining work
by issuing `todo` with `handoff=true` as the sole call. Omit `receive` and
supply `goal`, `context`, `constraints` and `expected_output` again. The
successor replaces the current frame. It starts from this assignment
without inheriting conversation history. A root successor answers the
user. A child or step successor returns to the same waiting caller.
Omit `handoff` for ordinary delegation. A transfer alone counts toward
neither the `todo` nor the `todo.delegate` completion requirement.

Before running a batch, Hive compares each proposed Todo's four assignment
fields with its own and its waiting callers' assignments, including shared
Checklist backgrounds. A verbatim copy rejects the entire batch unless the
child receives a new reply from an earlier sibling through a valid `receive`.
The same Todo gets the rejection and can split off a smaller task, do the
work itself or return a result. Repeating the call never authorizes it.
Completed assignments and similar wording do not block a new task.
Rebuild checkpoints that used the retired confirmation field to continue
with the current Todo schema.

Memory indexes authored inputs and replies by their original passages.

`storage.memory_hot_bytes` caps the per-ticket SQLite vector file, including
staged vectors, occurrence metadata and indexes. SQLite rounds the budget
down to whole pages. Filling the file releases the least recently used
vectors and their derived positions. Lowering the cap shrinks the file on
open. When the schema cannot fit, the vector file is disabled. A model
change replaces the ticket's cache. Original records and literal search
remain available. `memory` with `action=search` ranks resident passages, and
`action=browse` lists journal records. A selected literal match can put a
passage back in the cache. Private branches keep their own changes.

Literal retrieval is independent of the embedding service. Each ticket journal
holds compressed public text and a compact SQLite FTS5 trigram index. This
storage belongs to the journal, outside the vector file budget. Deleting a
ticket removes both. Automatic recall adds lexical candidates from earlier
assignments and replies to hot semantic candidates before the selector.
Explicit `memory` with `action=find` also covers public tool fields. The
first such search may need to index earlier result bodies. A query shorter
than a trigram scans the applicable compressed fields. Matching is literal,
including case and punctuation. `total` counts matching fields. Page through
fields with `next_offset`. To see every matching line of one field, keep its
`number`, `view` and `part`, call `memory` with `action=read` and `keyword`,
then follow the character cursor. Use `since` (inclusive) and `until`
(exclusive) with explicit ISO time zones to narrow find, search or browse.

Each tool invocation keeps its recorded status, allowed arguments and
public result or error excerpts. Search misses can retain their query and
observed match status without copying the contents of past reads.
Use **Library → Memory** to inspect each source and the answered rounds
that actually showed it. Open a round to see its fitted text. Archive
reads the original source behind a visible position.
Automatic Memory uses dispatch identity to omit an assignment already present. It omits a reply quoted in an older input
when that same practice already supplies the reply to the current batch.
Independent records with equal text stay eligible.
Long user messages are searchable by original character ranges. The new
Todo's Input drives automatic retrieval. Selected ranges point back to the original message.
After admission, the session pool can embed the ends and successive midpoints
while the main model works. Only finished practices contribute search results.
Live lookups use ready ranges immediately. Private forks advance one batch
per lookup within the branch.
Replay records the remaining count. Use `memory` with `action=conversation`
for original messages or `action=read` with `view="input"` and
`part="user_input"` for a practice range.
After interruption, the next lookup continues from saved progress.
Set `recall.digest_chars` to cap the length of a Memory passage. Within the
latter half of each window, Hive looks for the last paragraph break, then
a line break, sentence ending or space. If none fits, it cuts at the cap.
Each range keeps its original text and offset. Changing the passage rules
or cap rebuilds the derived index at the next lookup. Library links a range
to answered rounds by its source, offset and length.

The dedicated reranker scores each shortlisted passage and its sentences
against the same query. Line breaks also separate sentences. Excess sentences
share adjacent groups up to `recall.memory_sentence_groups` per passage.
Set it to one to score the passage alone. A group score can nominate its
original passage, which uses a single selection slot at its best score.
The score panel shows each group's source character range with an exclusive
end. These groups add scoring work and replay data, but no stored vectors.
Receipt evidence stays intact. Explicit searches and the chat selector use
the original passages.

The per-call and batch preview budgets bound receipt excerpts.
Longer fields have their own ranges.
Above `recall.receipt_source_chars` Hive indexes a result's public body fields
only after a model answers a request containing the full result. Recorded
status and submitted arguments remain separate. Archive retains the originals.
Checklist step replies already visible in a result or delegated receipt stay
out of automatic Memory. If the window replaces the receipt with an Archive
pointer, the step replies remain eligible.
These instructions leave native tools and return options intact. Check
actual `todo` calls and child returns in Replay to see which assignments ran.

Every main Todo request uses the selected profile's native tools and thinking
settings. JSON Schema describes only the tool parameters. Each argument is
a scalar or a one-dimensional list of scalars. For every `todo` and
`checklist.run` call, the model supplies `goal`, `context`, `constraints`
and `expected_output` as nonblank top-level strings. A Checklist receives
only the assignment supplied on that call. It inherits no parent task,
sibling replies or caller receipts. This also applies to nested runs.
Each step gets the same supplied background and its own focus question.
Only explicit dependencies within that run pass earlier step replies
and receipts forward. The question gives the step its own work, so the
background may match an active Todo.
A nested `input` object or a string encoding that object is rejected. The
recursive Todo stack and Checklist steps keep their own internal structure.
The main reply has no whole-response schema. Independent local chat selectors
and Skill previews keep their own output schemas.

A Note shows its number, method path, situation and every `focus` question
in execution order. The chat selector sees the same questions. Each automatic
Note carries a semantic match label. The shared heading explains that rank
estimates relevance and sets no priority. It asks the model to judge whether each situation holds for the
current task and object, distinguishing evidence from hypotheses. Each Note's
number is local to this request. The model may skip it, use the questions
directly, or call checklist with action="run" and that index. Only a run
assigns each question verbatim to one Todo at the displayed method revision.
An explicitly opened method keeps its own source label.
The full query searches the method path and situation. Editing a method's
questions changes the displayed Note and the executable steps while keeping
its retrieval document unchanged.

For a new `checklist.save`, supply one short, single-line question in plain
English per step in `focus`, root first. Keep all required work in those
questions. Saving requires separate guidance in `step` for the first question
and in `steps` for each additional step ID. A reader can request this guidance
with `open` or `read`. Hive leaves it out of the assignment. On edit, omit
`focus` to retain questions by step ID. Every new step needs its own question.
Older methods missing any question remain available for inspection and repair.
They cannot be recalled or run until complete.

Only receipts establish what ran. The model can ignore
every Note and reply directly when completion is available, or call tools
without first responding to a Note. Notes alone offer two Checklist actions.
`open` reads the steps by visible index. Only `run` starts the steps as Todos.
For `open` and `run`, Hive enumerates method IDs only from complete list, open,
read, save and `means(collection="checklists")` receipts eligible in this request.
Replay records their source and version in `origins.state.checklist_search_hits`.
Hidden ranks, archive pointers, ambiguous IDs and earlier requests grant no
ID choices. Hive binds the revision when executing the selected call. A later
edit cannot replace the displayed questions.
On the decision receiving an indexed `open` result, the inspected method
keeps that number if its revision is still available. Replay records it under
`note_lookup.opened` separately from the automatic matches. Other visible entry Notes retain
their original positions while accessible at the same revision and within
the window. Returning from a lookup
never starts another automatic selection.
An exact lookup of `checklist` adds browsing. A specific
action such as `checklist.save` loads that action's parameters. Compare original
call positions with actual receipts and the next request's call IDs.

`checklist.list` pages through the current library in method path and ID
order. The `checklists` keys are exact IDs. Each value holds the complete
path and revision. Use `checklist.open` with `checklist_id` to inspect the steps and
revision. The zero-based `offset`, `count` and `total` identify the range.
Use `next_page()` or pass `next_offset` to `list` until it is null.
`recall.page_chars` sets the space for entries. An oversized entry gets
one page and remains available through Archive if it exceeds the window.

The configured [direct tools](../ai_new/modules/agent/todos/data/execution.yaml)
are available subject to access. Current bindings, required operations
and explicit requests can add native forms. Automatic Tools matches supply
only names and brief purposes.
Multiple forms share one set of
parameter descriptions. Short signatures in the function description preserve
their argument combinations when a provider's template omits `anyOf`.
Inspect the provider request separately from the rendered prompt.

Follow a `means` lookup through its receipt and the next decision.

| Request | Result |
| --- | --- |
| `collection="tools"` and a capability description | Ranked names and short purposes, with native entry forms for the returned hits. A saved search keeps the full ranking. A qualified name inside a sentence remains search text. |
| `collection="tools"` and `query="*"` | Eligible names and actions. |
| `collection="tools"` and an exact name or `tool.action` | The requested entry forms or selected action on the next decision. Exact registered names take precedence and work without embeddings. |
| `collection="manual"` and an exact name or `tool.action` | The requested manual. A qualified action also loads that form. |
| `collection="checklists"` | Method matches and access to the Checklist entry forms on a match. |

The next decision receives all eligible hits from the batch. Within one Todo,
`recall.tools` sets both the number of matches per capability search and the
number of recent stable tool references retained across decisions. A new search or use
refreshes the tool's position. Older references drop first under window pressure.
Check the current catalog, signature and `tool_sources` before attributing a
binding to a prior search. A new Todo starts with its own grants. A qualified
action or request-specific index follows its own temporary binding. Use an
exact name to load a missing form again.

Loading a form executes no matched operation. To inspect further ranks,
load `context.match` when eligible and use the recorded `search/N` source
and rank. A rejected submission runs no prefix. Its correction can
include the requested eligible forms. Historical receipts retain their original
text across checkpoint rebuilds. To exercise a changed lookup, start before
the call that produced the receipt.

Tool discovery uses each eligible definition's name, description, operations
and parameter documentation. Method discovery uses the Checklist catalog.
A visible Note provides an index for that method. The model decides whether
to use it. To inspect a tool, use its exact name in a lookup.

Historical whole-response recordings and nested tool contracts remain readable.
Rebuild their checkpoints to make fresh native requests.

Automatic Tools, Checklist Notes and Memory use separate candidate lists.
**Candidates per ranking** controls the depth of each vector list.
**Automatic tool selections**, **Automatic Note selections** and
**Automatic memory selections** bound how many matches enter window fitting.
These settings leave explicit search and direct tools available.
Both vector and chat selection show each fitted tool reference once with
its name and a brief purpose. The main Todo decides whether to load it via
`means`. Use the exact name for the [entry actions](../ai_new/modules/agent/todos/data/execution.yaml)
or a qualified name such as `checklist.save` for a specific action. A lookup
does not execute a tool. The resident Qwen decoder puts directly granted
tools with the leading rules. Conditional tools, including indexed Checklist
forms and explicit lookups, appear once with current system guidance in a
final system turn after the task and receipts. This keeps changes to the
directory and receipt status outside the retained conversation prefix.
The same layout drives sizing and generation. External APIs keep their own
tools array and one system message.
Saved commands show their purpose and how to supply extra arguments once
loaded. Use the manual or command manager's show action for revision activity.
Check `selected` for automatic references on entry and `entry_selection`
for those retained in this Todo. Hive rechecks access and signature. A
reference or hidden rank grants no native form. A tool made callable by
another binding appears once with that binding's reasons. Use `means`
with collection `checklists` to find saved methods including installed Skills.
By itself a Checklist step offers `open` and `run` by visible index, or
browsing when no Notes fit. A returned `checklist.run` supplies the `open`
reader to its caller and to callers receiving that receipt through a child.
Other bindings can add their own forms.

`publish` copies an existing workspace file byte for byte when given only its
path. With `text` or `lines` it writes literal UTF-8 regardless of the file
extension. A confirmed write establishes the attachment's source and size.
Check the downloaded bytes with a reader for the intended format.

Under window pressure, Hive removes older recent references first. If
necessary after setting aside optional Memory quotes, it drops automatic
references from the end of the selection. Independent bindings such as
visible Note indices still apply.

The [PC profile](../ai_new/modules/agent_common/config/data/pc-model.yaml)
sets `todos.recall_selector.enabled` and the selector's own `think` flag.
Automatic Tools, Notes, Memory and Knowledge share a primary query only
when a Todo starts. Read the authored spans from
[the Input policy](../ai_new/modules/agent/todos/data/execution.yaml) in order.

| New Input | Source text |
| --- | --- |
| User message, follow-up or interrupt | The new message alone |
| Delegated Todo | `goal`, `context`, `constraints`, `expected_output` |
| Checklist step | The four fields supplied to this run, then this step's `focus` question |
| Private reflection Todo | The assigned method's overview and steps |

Hive joins fields with blank lines. A field larger than the input window
contributes its first and last `context.assignment_edge_chars` characters.
The fields share the `recall.query_chars` budget, including separators.
Hive embeds the bounded query as a whole for Tools and Notes. Each
collection has one shortlist of up to `recall.candidates` entries, in
descending cosine order. By default, Hive offers the leading candidates
within each automatic limit, without a minimum score or another model
call. Even a weak match can rank highly. The model decides whether to
use any suggestion. The chat option sends the same shortlists to the
local chat selector instead.

Explicit searches, Memory and Knowledge keep their own queries.
An embedding model can add
its configured capability instruction. Generated headings, instructions,
prior dialogue, sibling replies and dependency receipts stay outside the query.

Tool results, child and Checklist returns, corrections and retries start no
automatic retrieval. Recovery and checkpoint rebuild follow the same rule.
Each Todo keeps its own conversation. The assignment and selected entry
Memory stay at the front. Each completed batch adds the submitted calls
and their paired receipts in order. Compare the actual provider messages
and native menu across turns to check prefix reuse. Only provider accounting
can establish cache hits. A correction follows the retained batches and
applies only to the rejected submission. It expires on replacement.

When thinking is enabled, the originating Todo can continue a native call
with its recorded assistant reasoning on the same model and route. The
[Qwen3 template](https://huggingface.co/Qwen/Qwen3-14B/blob/main/tokenizer_config.json)
places the thought before any public text and calls. The resident and the
input counter use the same ChatML renderer.

For the official DeepSeek service, the deployment default routes an existing
`https://api.deepseek.com/anthropic` profile to [beta Chat Completions](https://api-docs.deepseek.com/guides/tool_calls/).
Check Settings after restart and inspect the actual URL and each function's
`strict: true`. This verifies the request only. Hive does not inspect the
remote sampler. The adapter sends optional scalars as zero or one item,
uses presence flags for lists that allow explicit empty values
and retains the original calls with [reasoning_content](https://api-docs.deepseek.com/guides/thinking_mode/).
Hive checks lengths and action combinations locally. A schema error never
triggers a switch to a weaker protocol.

To keep the legacy transport, explicitly set `deepseek_protocol: messages` on
the original deployment profile before restart. [DeepSeek Messages](https://api-docs.deepseek.com/guides/anthropic_api/#returning-tool-results)
receives the original thinking blocks and any signatures in order with
the text and tool uses. The next user message contains the matching tool
results. Hive never invents a missing block. Private reasoning stays out
of replies, Memory, tool arguments and other Todos.

Under window pressure Hive removes the oldest complete batches first.
It reports their count and the first and last issuing practices.
If the remaining reasoning still prevents a fit, the managed Qwen3 adapter
can omit a batch's reasoning while keeping its public calls and results.
For a provider that requires the original reasoning, Hive can present
the public evidence separately if the complete native pair cannot fit or
the reasoning is unavailable. Archive retains the original public evidence.
A child, Checklist step or handoff successor starts its own conversation.
A caller resumes its prefix with the returned evidence under its original call.
Explicit searches keep their own query and result. For example, a
`means(collection="checklists")` match stays in the search receipt and
can bind a revision. It does not trigger a second search for the same method.
Archive keeps original receipts. Memory can index earlier public evidence
for later lookups.

When a result is too large to show, Hive can give the Todo a workspace
path and character count. The UTF-8 file contains the saved receipt,
including for a Memory call. Searching that file inspects the returned
text without running the original operation again. An excerpted assignment
links to the full input. An omitted span of history links to just that span,
with its offset in the original input.

The Todo can skip the file, search it or read sections through `exec`.
It can also give child Todos the same path, different sections and what
to return. These copies stay in the private ticket or branch workspace.
Creating them adds no attachment or delivery snapshot entry. If `exec`
or a private workspace is unavailable, Hive marks the omission without
offering a file.

In Diagnostics compare **Vector query** and **Query sources** with
**Full-query cosine similarity**. Compare each shortlisted entry's position
and cosine with the selected positions and the entries that fit the request.
For dedicated scoring, inspect **Reranker query** for each batch.
Older rounds keep their original selection evidence.

Each chat selector gets numbered candidates and the current Input fragments.
The selector judges semantic matches only. Tools and Memory return ordered
candidate numbers in `selected`, possibly none. A tool match does not
select an operation or grant parameters. Only a main model call starts an operation.
When independent pages together select too many, one final
selection compares just those choices. The complete comparison must fit or
that collection reports a selection failure. The Memory selector sees the
current fragments first. Each numbered record shows its origin, practice
and scope before its text. Practice numbers indicate chronology. Exact times
stay in diagnostics. The selector judges which records add evidence, including
what changed and what still applies. Separate records can have identical text.
For each selected Note the chat selector cites a source from the current fragments.
An unresolved citation affects only that choice.
Unavailable selection supplies no automatic matches. The main correction
retains completed batches before its diagnostic. Earlier receipts grant no
new operations or completion credit. Check the corrected menu for eligible entry tools, explicit
lookups, fixed entries and requested forms. A submitted Note index can only
refer to its original visible revision during correction.

Compare `tool_lookup.rerank`, `note_lookup.rerank` and `memory_lookup.rerank`
in Diagnostics with the actual request. Check `tool_references` for deferred
names and `tool_sources` for native definitions. A search receipt can carry the
reference in place of a directory entry. Each Note's cited
source stays in the diagnostic record. A citation identifies text. The model judges relevance.
Check the candidate number against the visible Note index. Only a submitted
call runs a tool.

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
| Recall practices, executable tools and methods | [Tool catalog](../ai_new/modules/agent_common/demand_engine/data/demands/todo-tools.yaml) and [checklists](../ai_new/modules/agent/todos/data/checklists.yaml) | [Recall](../ai_new/modules/agent/todos/private/_recall.py), [vector indexes](../ai_new/modules/agent_common/store/private/_vectors.py) and [archive](../ai_new/modules/agent/todos/private/_context.py) |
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
| Prepare | `slots → preparing → waiting_model`. Retain the frame's assignment, entry references and completed batches before the next return or rejection. Trace each shortlist, independent selection, visible Note, Memory excerpt and tool schema in the recorded request. An offer proves no invocation. |
| Decide | A rejected batch returns to `preparing` with its diagnostic. It executes no prefix. A valid decision enters `slots`, `children` or `returning`. A blocked decision follows its explicit recovery transition. |
| Act | `slots → waiting_tool → slots`. Persist the invocation before its effect. Bind its success, failure or unconfirmed outcome to that invocation. The close operation ends in `closed`. An interrupted write with no confirmation is never automatically repeated. |
| Delegate | `children → waiting_child → children`. Each child gets its assignment and selected earlier sibling returns. Local calls run between delegates in submitted order. Checklist runs collect each step through the same stack. Collection resumes the caller. |
| Hand off | A sole `todo` call with `handoff=true` replaces the active frame at the same depth. The old Todo never resumes. The return destination is unchanged. |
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

Checks run in order. Only checks marked `parallel: true` in
[checks.yaml](../ai_new/modules/agent_test/data/checks.yaml) distribute cases
across worker processes. Set the top-level `jobs` there or use `--jobs N` for
one run. Use `--jobs 1` to reproduce a check serially. A single selected case
always runs in the main process. Workers report results in discovery order.
Only opt in cases with independent resources and repeatable fixtures. Workers
can run multiple cases and class and module fixtures run once per case.
Smoke and browser acceptance run separately after the checks.

In [checks.yaml](../ai_new/modules/agent_test/data/checks.yaml), bind every
discovered unittest exactly once in the owning check's required `cases` list.
Give each entry a unique `test` selector, one or more distinct `demands` from
the check's list and an `asserts` description of the observable outcome.
Use `on_failure` and `forbidden_fix` when the case needs more specific repair
guidance. Verify that a change breaking the behavior fails the assertion.
Leave decisions to the model and verify UI behavior separately.

The runner checks module registration, demand links and all source-state/event
links before selecting tests. It verifies the selected module's full bindings
before applying `--case`. The `test-discovery` check verifies all modules.
Each selected case must execute a unittest assertion in its body and pass.
For `observes`, the runner checks the actual transition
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

Use `python -B test_start.py --benchmark` for an authorized assessment of what
Hive delivers. The offline checks, including `--browser`, exercise mechanisms
with scripted replies. Keep their results separate.

Install Playwright and Chromium, then use the deployed console to create a
dedicated project. Copy its ID and the intended model profile. This command
can incur charges and execute tools. The [English examples](benchmark.json)
open two fresh tickets, including a follow-up that requests a revised file.

```text
python -B test_start.py --benchmark requirements/benchmark.json --base-url https://hive.example.org --project demo --profile pc --results <private-directory>/run.json
```

Optionally add `--budget-cny 1` for a one-yuan estimated DeepSeek allowance
per new ticket. The default leaves the budget blank. The driver uses **New
ticket options → Resource limits** and checks the outgoing amount. Only main
model requests count. A single operation can exceed the allowance before
Hive pauses. A paused ticket records its visible reason and stops the case
without granting another allowance. Keep the same option when reopening a batch.

For a sign-in page set `HIVE_BENCHMARK_USER` and `HIVE_BENCHMARK_PASSWORD`
in the process environment. Use `--allow-self-signed` only for a trusted test
endpoint. It disables certificate checks for this run. Choose a private
directory outside the checkout for owner cases and results. Save enough space
for the original replies and downloads.

### Prepare cases

Use a UTF-8 JSON array. Each case opens a separate ticket. Each request has
a natural user `prompt` and its lowercase UTF-8 `sha256` in hex. Preserve
whitespace and use LF line endings. Optional case fields are a private
`marker` present in the initial prompt and absent from every other ticket's
prompts, and a `followups` array of requests in user order. Each request can
carry the following local review material.

| Field | Observation |
| --- | --- |
| `answers` | Nonempty array of references for human review. The driver does no answer grading. |
| `expect.reply_contains` | Nonempty list of literal fragments required in the current root reply's Markdown. |
| `expect.files` | Nonempty list of attachments. Match each relative `path` and the download's filename. Optional `contains` lists UTF-8 fragments. Optional `sha256` checks exact original bytes. All criteria for one file must match the same download. |

The driver opens a separate headless browser with isolated sessions and drafts.
It starts cases concurrently through **New ticket** with the selected profile.
Only the original prompt goes into the composer. Keep tool choices, execution
steps and answer keys out of that text. The driver checks each outgoing request,
waits for the root in **Conversation** without following rounds or imposing a
time limit, then sends the next prompt on the same ticket. The UI timeout
comes from `acceptance.benchmark_ui_ms` in
[platform-contract](../ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml).

### Read and resume a batch

Review `run.json.md` alongside the private `run.json`. The first request is the
case row. Later requests are in `followups`. Each returned request retains
the root reply, partial replies and original downloads from that request only.
The browser waits for the preview outcome and downloads the same revision
from its reply even when the preview fails. The `delivery` position starts at
one and includes partial replies before the root. One revision can appear in
both a partial reply and the root. Those entries record separate observations
of the same published file.
The driver keeps bytes as UTF-8 text or base64 in JSON. Attachment names never
select local paths. An earlier attachment cannot satisfy a later request.

Check `status` for submission and return, then `observations` for literal
matches, missing fragments and foreign marker locations. Without positive
criteria a clean scan remains `unchecked`. A literal match can occur in an
incorrect answer. Review meaning and task completion yourself. Compare actual
ticket records separately to establish execution overlap, internal isolation,
tool and Skill use. Browser timing and visible markers alone cannot establish them.

| Exit | Meaning |
| --- | --- |
| 0 | All roots returned with no observed mismatch. Human review remains required. |
| 1 | The run was incomplete, interrupted or invalid. Inspect errors and saved progress. |
| 2 | The command line was invalid. |
| 3 | All roots returned and at least one literal check differed or a foreign marker appeared. |

After interruption, repeat the same command with the same paths, case order and
contents. Keep the private results intact. The driver verifies the batch,
origin, project, profile, request IDs, prompt digests and preceding receipts.
Before opening a browser it verifies the bytes and `capture_sha256` of every
completed request against the recorded acknowledgement, replies and attachment
metadata. A missing or damaged capture blocks resumption. These local checks
detect accidental edits. They do not authenticate the author or assess quality.
If interrupted between downloads, the driver collects the same request again
from its acknowledged ticket without sending another message.
It checks the ordered Conversation inputs before continuing, leaves stopped
tickets untouched and blocks retries of unconfirmed submissions.
Repeating a completed batch regenerates its report without opening a browser.
Choose a fresh result path only for an intentional new batch.
