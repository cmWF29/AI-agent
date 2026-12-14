# Technical details

The [design philosophy](DESIGN-PHILOSOPHY.md) governs intent, the [architecture contract](ARCHITECTURE.md) defines ownership and the [technical principles](technical-principles.md) explain trade-offs. This guide traces the checked-in sources. Source inspection establishes what a path specifies or implements. It cannot certify a deployment, a recent test run or the completeness of an acceptance decision.

## 1. Module boundaries

Use the [module directory](ARCHITECTURE.md#61-module-responsibilities) to find the owner. Shared capabilities under `ai_new/modules/agent_common` include storage, API dispatch, runtime, ReAct, archive, codec, host, network and execution. Business modules under `ai_new/modules/agent` own session, ticket, project, task, library, cloud, node, console, log and artifact behavior.

`boot` assembles the system. `demand_engine` interprets YAML to sequence calls and effects. Pure transformations take time and data as inputs. Runtime applies declared effects. Routed collaboration uses `ctx.api.call`, `acall` and `notify`, subject to the [registry rules](ARCHITECTURE.md#21-classify-functions-by-their-callers). Reviewers in `agent_test` exercise these contracts. Keep product behavior out of `scripts/gate_*.py` and `scripts/verify_*.py`.

## 2. Key records

### 2.1 Session record

A session records `id`, `kind`, `role`, `project`, `ticket`, `status`, `messages`, `summary`, `meta`, `todos`, `steps` and `result`. Working memory may also be available. The active message segment and archived segments together support review and recall. The model gets a separate [context view](#6-compression-and-context).

| Field | Meaning |
| --- | --- |
| `meta.machine`, `meta.active`, `meta.stage` | Contract snapshot, parallel active states and the current stage. |
| `meta.checklist`, `meta.gate_alert` | Submitted checks and violations, then evidence of what blocked progress. |
| `meta.last_error` | Missing backend reply, interrupted execution or another failure. |
| `meta.role_state` | Role progress, which can still require work after the execution status returns to idle. |

See the [session transformations](../ai_new/modules/agent/sessions/private/_run_pure.py) and [recovery rules](#43-sessions-and-login).

### 2.2 Process contract

The [role library](../ai_new/modules/agent/library/private/_pure.py) expands nested processes and references into paths. `by_id` indexes paths and `next` links them. The normalized contract includes `initial`, `states`, `terminals` and `checks`. A state may carry `cn`, `desc`, `next`, `terminal`, `tools`, `gate.must`, `gate.forbid` and `checks`. Project overrides should touch only the permitted dynamic nodes and preserve protected built-ins. See [role ownership](ARCHITECTURE.md#10-define-the-state-machine-once-on-its-role).

### 2.3 Todo items

Each item has `id`, `text`, `status` and `note`. Status normalizes to `pending`, `doing` or `done`, with unknown values falling back to `pending`. A supplied Boolean `done` takes precedence, and output includes the derived flag.

The [todo facade](../ai_new/modules/agent/todos/__init__.py) reads `todos.max_items` for writes, treating missing configuration as zero. The intended hard limit admits no items at zero. The read-only context route deliberately returns the whole saved list. A query, ID-only update or identical replacement should produce no session patch. A genuine change yields `session_patch` and a write effect for the session checkpoint.

The [operation code](../ai_new/modules/agent/todos/private/_pure.py) leaves two discrepancies. Single add reports `changed` even if truncation removes the new item. Batch operations can add or replace items without reapplying the configured cap. Verify both through `todos.apply` before relying on the invariant.

### 2.4 Coordination ledger

The [nodes module](../ai_new/modules/agent/nodes/__init__.py) persists registration, role and project assignments, leases and migration history. A lease names the holder as `node` and records project, token, epoch, state, tier, acquisition and renewal times, `expires_at`, TTL and checkpoint. Heartbeats update liveness. Acquisition and renewal govern ownership. Internal comparisons use epoch times and views shape times for display.

### 2.5 Login throttle ledger

`login-throttle.json` under the auth data root holds protective state. [throttle_keys](../ai_new/modules/agent/auth/private/_pure.py) constructs `ip:<peer>` and, when a username is available, `pair:<peer>|<user>`. Internal calls lacking a transport peer may fall back to `user:<user>`.

Each entry stores `failures`, `first`, `last` and `lock_until`. Zero indicates no lock. The [login implementation](../ai_new/modules/agent/auth/__init__.py) uses up to eight CAS attempts. Success clears the keys for this login. A write failure or exhausted retries returns `login_guard_unavailable` with status 503.

### 2.6 Cloud manifest

The [cloud facade](../ai_new/modules/agent/cloud/__init__.py) publishes `_hive/manifest.json` with `version`, `profile`, `updated` and `entries`. Entries map relative object names to `digest`, `size`, `category` and `mtime`. The profile and relative path determine the object key. Keep the manifest's own namespace outside the managed inventory to avoid self-reference.

## 3. Execution paths

### 3.1 One session turn

1. [session-run](../ai_new/modules/agent_common/demand_engine/data/demands/session-run.yaml) reads the session, process contract, stage tool permissions and todo context.
2. Refresh the constraints, inject the assignment, merge intervening messages and persist `running`.
3. Call [react-run](../ai_new/modules/agent_common/demand_engine/data/demands/react-run.yaml) to build the [model context](#6-compression-and-context) and run the loop.
4. The [ReAct implementation](../ai_new/modules/agent_common/react/__init__.py) runs concurrent tool calls and restores model order when appending the results. Report tool failures as observations. For oversized output, return a reference after successful storage or the full text if storage fails.
5. Parse the closing `reply`, `summary`, `stage`, `checklist`, `violations` and verdict. A failed upstream call must not manufacture a partial assistant reply. A failed checkpoint records diagnostic metadata while finalization still attempts to save the turn.
6. Check the transition against [§4.1](#41-process). The inner loop can defer disk evidence to final verification.
7. Finish the session, archive older messages and wire records as configured, save state and emit `sessions.finished` for verification, follow-up or retrospective work.

### 3.2 Rendering and clicks

`views-list` supplies pages, parameters, sections, forms, actions and machines. The [renderer](../ai_new/modules/agent/web/data/console/render.js) turns those specifications into DOM. Action buttons carry `data-clk`, `data-act`, `data-ctl` and `data-ctl-state`. Navigation and other click kinds can encode their destination separately.

The page machine admits or rejects the click. A legal action may open a dialog, navigate, submit a demand or change local presentation. Every overlay needs an exit, such as cancel or a backdrop click. Regenerate the live clickable inventory after a source-signature change. Inspect the actual state reached as well as the inventory.

### 3.3 Cloud synchronization

1. Read the remote manifest. If missing, corrupt or unreachable, label any local fallback with `manifest_source`. The fallback cannot reveal an unobserved remote edit.
2. Compare the local scan, including the archive index, against prior push data and the available remote baseline. The [planner](../ai_new/modules/agent/cloud/private/_pure.py) identifies changes, identical content, conflicts and proposed deletions.
3. Upload changed objects with bounded retries and exponential backoff with jitter. Record resumable progress through persistence effects.
4. Propagate deletions only with explicit `prune`. Otherwise pending deletions block publication and yield `prune_required`. Record failed deletions separately.
5. Publish the manifest only after object work succeeds with no conflicts or blocked deletions. Inspect `manifest_updated`, `manifest_error`, the run reason and the failed rows.
6. A failed publication cannot count as synchronized. The [implementation](../ai_new/modules/agent/cloud/__init__.py) still stores provisional entries marked `pending_manifest: true`. The earlier assertion that the local cache never changes and every retry uploads only the manifest is too strong. Reconcile the next plan against the remote state.

### 3.4 Isolated execution

The [workspace resolver](../ai_new/modules/agent_common/store/private/_isolate.py) determines the workload root, working directory, capability level and binds. It probes whether a namespace can actually start. For a configured Linux ticket view, it binds the repository at `/workspace`, overlays `/workspace/tickets` with an empty directory and brings back the current ticket. Cross-ticket working directories are disallowed. A project session without a ticket has a different view.

The [runner](../ai_new/modules/agent_common/exec/private/_runner.py) checks a non-root absolute host root, normalizes POSIX destinations, rejects traversal, checks virtual containment and resolves bind sources under the host root before creating those source directories. It supplies read-only system directories, temporary storage in `/tmp`, a device view and the chosen working directory. The namespace ends with the workload.

An explicit bubblewrap request with an incomplete descriptor or unavailable engine fails with `sandbox_unavailable`. The planner can report only lightweight support on an incapable host. Windows can select `winjob` where its probe succeeds. See the [isolation trade-offs](technical-principles.md#3-isolation-depends-on-the-execution-view).

### 3.5 HTTP and static assets

The [HTTP server](../ai_new/modules/agent_common/http/private/_server.py) separates method checks, session admission, body parsing, route access and response handling.

1. **Methods.** GET allows `/api/health`, `/api/health/live`, `/api/health/assemble`, `/api/modules`, `/api/auth/status`, `/api/auth/verify` and SSE routes under `/api/sse/`. Use POST for writes. GET on a known POST-only route returns 405 `method_not_allowed`. An unknown route gives 404 `no_route` and a malformed path gives 404 `bad_path`.
2. **Admission.** The session-free list covers health and live probes, auth login, status and verify, plus `auth-login` and `console-chrome` through `/api/rpc/demand_engine/run`. Node RPCs `push_register` and `push_heartbeat` use their own node credential. The `auth` prefix confers no general exemption. Internal routes stay inaccessible through HTTP.
3. **Framing.** A transfer encoding, including chunked transfer, triggers 400 `bad_framing` and connection closure. A malformed or negative length also fails. Missing or zero length supplies an empty object. The [shipped configuration](../ai_new/modules/agent_common/config/data/config.default.yaml) sets `server.max_body_bytes` to 1 MiB. The server's fallback is 8 MiB. Over-limit requests receive 413 `payload_too_large` before whole-body parsing. A bounded discard during close protects the response.
4. **Shape.** The server decodes UTF-8 YAML. Invalid syntax yields `bad_json` and a non-object body yields `bad_body`. The [demand entry](../ai_new/modules/agent_common/demand_engine/__init__.py) checks a nonempty string ID and object input before lookup, returning 400 `bad_id` or `bad_input` for invalid shapes.
5. **Static files.** [web.gate](../ai_new/modules/agent/web/private/_pure.py) allows anonymous access to `login.html` and CSS, JS, SVG, PNG, JPG, JPEG, ICO, WOFF, WOFF2 and TTF assets. Other HTML, JSON, YAML and Markdown require authentication when enabled. An unauthenticated page request redirects to the login page with 302.
6. **Headers and peer.** Responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`. For `auth-login`, transport sets `input.peer` from the connection. For `/api/auth/login` and `/api/rpc/auth/login`, it overwrites the merged `peer` value. Caller-supplied addresses cannot assign failures to another source.
7. **Responses.** On a broken pipe or reset, `_write` closes the connection and returns failure. SSE stops writing immediately. The previous convention of returning business failures inside HTTP 200 has changed. A top-level `ok: false` now maps to an explicit 4xx or 5xx status or a status derived from the error code. Read the machine-readable `code` and reason as well as the HTTP status.

## 4. State transitions

### 4.1 Process

The [transition evaluator](../ai_new/modules/agent/library/private/_pure.py) uses the current state and the active set separately. Failed moves preserve the prior active set.

| Prior state and report | Condition | Result |
| --- | --- | --- |
| No state, initial target | Target matches `initial` | Enter the initial state. |
| No state, other known target | Wrong initial choice | `illegal_start` |
| Any, unknown target | Target absent from `by_id` | `unknown_stage` |
| A reports A | Ordinary nonterminal without a stay gate | `already_at_stage`, with next choices and no progress |
| A reports B | Reachable path and required checks satisfied | Leave A and add B. |
| A reports B | No path from an active source | `illegal_edge` |
| A reports B | Missing required checks | `checklist_unmet` with missing items |
| A reports B | Prohibited action or violation | `forbidden_hit` with violations |
| A reports B | Required persisted evidence missing | `condition_unmet` with details |
| A and B active, C reported | Reachable from an active source and gates pass | Remove the current state, retain nonterminal siblings and add targets once. |
| No new target | Reporting optional | `unset`, preserve active states |
| No new target | Reporting required | `stage_unset`, unless terminal recheck applies |
| Terminal, no new target | `stay_terminal` requested | Recheck the current terminal instead of requiring a new transition. |

A reachable path can span multiple edges. Intermediate gates still apply. A configured `stay_gate` allows an in-place check. A terminal marked `check_on_enter` can require evidence on entry. When `conditions` is false, the inner loop defers file checks to the closing hook. A legal edge alone cannot certify delivery.

### 4.2 Controls

| Control state | Trigger | Result |
| --- | --- | --- |
| `idle` | Admitted click | `busy` |
| `busy` | Action resolves or fails | `done` |
| `done` | 240 ms elapse and the element remains connected | `idle` |
| `disabled` | Click | No outgoing action |

The [page machine](../ai_new/modules/agent/web/data/console/boot.js) also distinguishes `idle`, `busy`, `modal`, `drag` and `swallow`. A gesture can suppress one residual click within its window. Expiry restores normal handling.

### 4.3 Sessions and login

Ordinary session execution follows `idle → queued → running → idle`. A stalled run may be detected during scanning or restart. Reset stale state to idle and record `interrupted_on_boot`, `stuck_missing_task` or `stuck_stalled`. Startup orchestration decides whether to resume eligible work. A hold, freeze or blocked role can prevent immediate continuation. Archived or closed work should present a read-only composer and disabled close controls.

Login sessions use a different record. Validate the token against `[A-Za-z0-9_-]{1,128}` before building `sessions/{token}.yaml`. Reject absent, invalid or expired `expires`. Header and cookie credentials are accepted across applicable routes. Query credentials are restricted to SSE because EventSource cannot set the usual custom header. Ordinary API links should never carry tokens into history, access logs or referrers.

| Guard state | Event | Result |
| --- | --- | --- |
| Uncounted or below threshold | Failed login in the current window | Increment counts and return `bad_credentials`. |
| Threshold reached | Failed login | Set `lock_until` and return `bad_credentials` with `retry_after`. |
| `lock_until > now` | Any login, including a correct password | Skip comparison and return 429 `too_many_attempts`. |
| Unlocked or expired lock | Successful login | Clear the affected keys and issue a session. |
| Any | Guard update fails or retries run out | Deny admission with 503 `login_guard_unavailable`. |

## 5. Concurrency and consistency

### 5.1 CAS

[Node writes](../ai_new/modules/agent/nodes/__init__.py) first acquire an in-process lock. Each attempt reads durable state, makes a deep copy, normally sweeps expired leases, applies a pure mutation and compares the original value through `store.cas`. An unchanged value requires no commit. `create: true` permits initial creation. A conflict returns current state and prompts rereading and recomputation. Other write errors propagate.

Nodes permit **16 attempts** before `conflict_exhausted`. The [login guard](#25-login-throttle-ledger) uses eight. These bounds apply to different callers.

### 5.2 Leases and fencing

The [lease functions](../ai_new/modules/agent/nodes/private/_pure.py) can reclaim a lease after its expiry even when the node is alive. Renewal may bypass the preliminary sweep to report `lease_expired` explicitly. Reacquisition by the current valid holder retains its epoch. Takeover advances the epoch and issues a fresh token. A fencing check rejects an older epoch. Omit tokens from public read views and commit migrations with the ledger so they survive restart.

### 5.3 Idempotency

Claim repeated deliveries by business key and settle after completion. Refuse simultaneous execution of the same claim. Reuse eligible in-flight sessions for the same ticket and role. Skip matching cloud content by digest. If tool-output persistence fails, return the full text instead of a nonexistent path. See the [idempotency contract](IDEMPOTENCY.md).

### 5.4 Reject invalid input at the boundary

- **Authentication.** [Credential checks](../ai_new/modules/agent/auth/private/_pure.py) reject empty usernames, digests or expected hashes and use constant-time comparisons. A password change requires nonempty matching old and expected digests. Login falls back to 86,400 seconds for a nonpositive TTL. See [§4.3](#43-sessions-and-login).
- **Codec.** The [codec](../ai_new/modules/agent_common/codec/private/_codec.py) allows `md5`, `sha1`, `sha224`, `sha256`, `sha384`, `sha512`, `blake2b` and `blake2s` for its digest operation. Unknown choices return `bad_algorithm`. Keep `pbkdf2_hmac` and `scrypt` outside that operation. Clamp nonce lengths to 8–4096 and negative hex decode limits to zero. Invalid hex, truncated or non-byte WAV and malformed JSON or SSE need structured errors.
- **Model protocol.** The [client](../ai_new/modules/agent_common/llm/private/_client.py) checks message objects, tool lists and finite numeric temperatures. Decode `choices`, `message`, `delta`, `tool_calls`, `function`, `arguments` and `index` by their expected shapes. Preserve valid fragments during assembly and return `llm_bad_payload` for invalid response shapes. Avoid substituting an empty default for explicitly malformed data.
- **Tickets.** Validate type and length as applicable for `project`, `title`, `goal`, `kind`, `parent`, `task`, `meta`, `pm_max_steps` and `auto_retrospective`, child fields `children`, `max_children` and `force`, message `text` and reassignment `from` and `to`. Only explicit `force: true` should bypass the split limit.
- **Speech.** The [recognizer](../ai_new/modules/agent/asr/private/_engine.py) requires a positive integer sample count per chunk. Missing or zero configuration yields `bad_chunk_config`, preventing a loop that never advances.
- **Execution and ingress.** See [§3.4](#34-isolated-execution) for path validation and [§3.5](#35-http-and-static-assets) for method, session, body and static-file checks.

## 6. Compression and context

The [context builder](../ai_new/modules/agent_common/react/private/_pure.py) keeps durable system messages, deduplicates persona and flow blocks and retains at most the latest applicable transient validation receipt. It can append a system block with `kind=handoff`, then one rendered working memory or a rolling summary when memory is absent, followed by the latest user instruction. Include todos as system context. Append new assistant and tool exchanges during the current ReAct loop.

**Handoff needs an end-to-end check.** Roles own the structured ticket document `docs/handoff/current.yaml`. Its `confirmed`, `acceptance` and `bounds` should pass through without summarization. [session-run](../ai_new/modules/agent_common/demand_engine/data/demands/session-run.yaml) supplies `handoff_text` to [react-run](../ai_new/modules/agent_common/demand_engine/data/demands/react-run.yaml), whose explicit mapping to `react.run` omits that field. The builder can use the text when supplied. That alone cannot establish delivery along this path.

The [compressor role](../ai_new/modules/agent/library/data/prompts/roles/compressor.md) should remove greetings, filler and redundant transitions while preserving facts, completed conclusions and evidence without an item cap. Retain the previous valid memory on failure. Keep source messages available for the console and `session_recall`. Wire-record retention has its own budget.

For summary fallback, prefer a model-supplied summary. In its absence [ReAct](../ai_new/modules/agent_common/react/__init__.py) can merge prior text with the reply and keep the last 1,200 characters. The separate `react.summarize` step can add labeled tool calls and results. With a positive `sessions.summary_fallback_chars`, it slices the combined text and appends an ellipsis, which can add one character beyond the limit. Without tool lines it keeps the supplied base. The helper applies truncation only for positive limits, despite the configuration comment describing zero as disabling fallback. Verify zero explicitly.

## 7. Console information design

Apply the [information budget](technical-principles.md#8-a-data-driven-console-with-an-information-budget) in the [console renderer](../ai_new/modules/agent/web/data/console/render.js).

- **Cards and help.** Grid cards show a title, status badge, ticket statistics, at most two metadata lines and actions. Move paths, creation time and recent activity into project details. Show one stacked card per screen and lay it out fully on expansion. Preserve configuration fields. Keep section notes to one line of counts or current state without repeating the title. Put explanations and examples behind accessible help, popovers, drawers or detail views with a return path. Keep brand marks solid and undecorated.
- **Time.** Persist `at` when a message is sent. Anchor missing legacy times to adjacent real timestamps. Sort by message time. Assigning session creation time to later human messages can push them to the beginning and make them look lost.
- **Body.** Show the assistant's human-readable `reply`. Unpack closing JSON, tolerate malformed escapes character by character and try extracting `reply` on parse failure. Reserve the protocol envelope for the raw-message view.
- **Questions.** Optional `questions` persist with the assistant message. Support a question with two to five mutually exclusive choices, multiple selection where specified and free text as a fallback. Return one human message with `qid` and `answers` as display metadata. The PM consumes the body. Preserve compatibility with a final numbered follow-up from an older PM.
- **PM progress.** Keep the current phase, status and next action at the top of ticket chat on mobile too. Use the latest reported substage to clarify a container state. Make the full process expandable.

## 8. Gates and tests

Consult the [layer runner](../scripts/gates.py), [acceptance manifest](../ai_new/modules/agent_test/data/checks.yaml) and [testing guide](testing-layers.md) for actual registration. Availability in a runner and execution by CI are different claims.

| Layer | Scope and evidence |
| --- | --- |
| L0 static | Controls, screens, inventory, views, card size, copy, frontend, wiring, lifecycle, levels, operations, dead code, architecture and demand mapping. Compare specifications, source and captured inventories. |
| L1 unit | Core, architecture, demands, assembly, transport, idempotency, stubs, isolation, nodes, distribution, archive, secretary, timers, role gates, skill decomposition, ReAct and HTTP boundaries. Exercise transformations through public interfaces. |
| L2 contract | Actual assembly and HTTP for malformed input, authorization, scope, traversal and replay. |
| L3 browser | Browser and backend scenarios such as `verify_ui`, `verify_e2e`, `verify_pages` and `verify_controls`. Check project and ticket outcomes, navigation, forms and safe clicks. |
| L4 resilience | Real process termination, file locks, competing claims, lease expiry, duplicate delivery and recovery without double execution. |
| L6 business | Black-box HTTP, RPC, concurrency and benchmark cases tied to demands. |
| L7 operations | Persistence, restart, migration, upstream failure and scheduled work. |

[coverage.json](../scripts/coverage.json) sets the thresholds. [gate_coverage.py](../scripts/gate_coverage.py) checks 100% lines and branches for `ai_new/modules/*/*/__init__.py` and aggregate floors of 86% lines and 73% branches for `ai_new/modules/*/*/private/_pure.py`. [ADR 0008](adr/0008-coverage-private-layer-threshold-proposal.md) adopted the latter ratchet on 2026-12-13 from a measured 86.3% and 73.6% baseline. Keep it moving upward. Private I/O and assembly files fall outside that separate floor. Overall line and branch figures are reported with zero floors and `critical_modules` is empty.

[gate_diff_coverage.py](../scripts/gate_diff_coverage.py) requires 100% execution of eligible added product Python lines in `base..HEAD`, including replacements. It excludes tests and non-executable changes. Earlier overall 80%/67%, critical 80%/65% and changed-line 90% figures are historical. Combining mutually exclusive platform evidence remains a goal. The CI coverage merge itself does not establish that Windows results were included.

Place new API and state tests in `agent_test/private/test_*.py`, contract probes in [l2_contract.py](../scripts/lib/layers/l2_contract.py), browser scenarios in `scripts/verify_*.py` and static rules in `scripts/gate_*.py` with L0 registration. Register the check, module and applicable demand mappings.

## 9. Configuration and errors

Read [config.default.yaml](../ai_new/modules/agent_common/config/data/config.default.yaml) with deployment overrides. Besides the HTTP limit, check `sessions.max_steps`, `sessions.result_chars`, `sessions.summary_fallback_chars`, `sessions.summary_keep`, `sessions.context.tool_output_chars` and `sessions.react_cap`. The step cap protects one turn. It does not set a delivery deadline.

`server.auth.login_guard` supplies `enabled`, `max_failures`, `window_seconds`, `lock_seconds` and `max_entries`. Defaults enable the guard with five failures in 600 seconds, a 900-second lock and up to 2,000 entries.

Use structured codes for branching. Alongside the codes in §§3–5, distinguish `bad_project`, `bad_old_password`, `bad_audio`, `crypto_unavailable`, `manifest_unreachable` and `write_failed` where returned. Preserve the underlying provider reason. A prose message alone cannot support reliable caller behavior.

## 10. Operations and observability

Use liveness and self-checks with module, demand and hook counts. Keep project and ticket logs scoped, large tool output in ticket storage and operational events separate from audit records. Track compressed volume, decompression latency percentiles, cache hits, node ownership and lease time remaining.

[CI](../.github/workflows/ci.yml) runs static and unit work, combines coverage data and checks thresholds, skips and changed lines. It also has mutation and governance jobs. The [E2E workflow](../.github/workflows/e2e.yml) runs contract, resilience and operations probes, browser checks, API and benchmark scenarios and Windows checks. Treat these as distinct jobs with their own results. Preserve failure tails in job summaries to diagnose environmental differences.

## 11. Release limitations

Carry these limits into release notes even after a green run.

- Windows Job Objects and Linux mount namespaces provide different protections. The bubblewrap path shares networking, omits `/proc` and adds no seccomp or cgroup policy.
- Cross-VPS ledger and throttle consistency need a shared locking store or remote service and deployment evidence. [node_worker.py](../scripts/node_worker.py) simulates coordination through scripted actions. A production task worker still needs separate verification. Throttling alone provides no CAPTCHA, device fingerprint or long-term audit archive.
- Cloud plans remain exposed to concurrent edits before writes. Propagating deletions requires explicit pruning. Verify pending manifests against remote state.
- Check the todo limits in §2.3 and the handoff and fallback behavior in §6 before claiming those guarantees.
- Changed-line coverage concerns eligible executable product Python only. It says nothing about copy or pixel-level design agreement. Browser checks establish the states and interactions actually inspected.
- Server-side disconnect handling prevents a second write. Browser or client policy still controls SSE reconnection and backoff.
