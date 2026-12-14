# Technical principles

The [design philosophy](DESIGN-PHILOSOPHY.md) governs intent. The [architecture contract](ARCHITECTURE.md) assigns responsibilities. This guide explains the trade-offs behind those boundaries. Follow the [technical details](technical-details.md) for fields, transitions, failure codes and source locations.

## 1. Goals and limits

Hive needs to keep projects and tickets separate, coordinate multiple nodes safely, synchronize material incrementally with a remote store and continuously check the console and core mechanisms.

The present scope excludes a general cloud platform, a strongly consistent database spanning hosts and an unlimited-throughput object gateway. Windows and Linux offer different isolation mechanisms. A working example gives no assurance of production readiness across those boundaries.

## 2. Central orchestration, separate capabilities and pure functions

Demands put capability calls in order and decide when state changes or data must be saved. Each capability owns its data and routes. Pure functions shape values, evaluate conditions and calculate differences using supplied inputs. They read no files, consult no clock and send no requests. Declared effects let the runtime perform writes or dispatch work.

This division makes failure easier to diagnose. A test can vary a lease time, transition, difference or compression input without depending on the host. If the calculation is right and persistence fails, investigate the I/O boundary. Exercise the calculation through the public API. The [route and write rules](ARCHITECTURE.md#2-one-facade-and-one-private-implementation-per-module) also cover declared aggregates, platform work and the infrastructure exceptions to the general import rule.

The YAML must carry both the decision criterion and the limits of failure handling. A list of calls alone cannot tell a successor whether the outcome was right. See [requirement semantics](demand-semantics.md) and [the evidence rules](DESIGN-PHILOSOPHY.md#85-roles-decide-meaning-scripts-organize-questioning-and-verification).

## 3. Isolation depends on the execution view

A checked path tells us where a command starts. The filesystem view determines what it can see. The lightweight tier checks resolved paths. On a capable Linux host, a stronger workload can run in a separate bubblewrap mount namespace that disappears when the process exits.

The earlier ticket design exposed only the ticket directory, shared documents, logs and artifacts. It fixed the working directory inside that view and withheld both the project root and host home directories. Developers also need source access. The [current workspace planner](../ai_new/modules/agent_common/store/private/_isolate.py) therefore exposes the configured repository root, masks the tickets directory and binds back the current ticket. The repository root can be the starting directory. Review the actual binds before asserting isolation. Reject traversal segments and normalize virtual paths as POSIX paths before constructing arguments. A prefix match on `/workspace` cannot prove containment.

A namespace per execution costs launch time and requires bubblewrap and kernel support. It avoids persistent privileged mounts, cross-process leakage and unmount races. The Linux runner shares the network, leaves `/proc` unmounted and supplies no cgroup or seccomp policy. Resource limits and syscall filtering remain separate concerns. Windows has a Job Object path for process-tree control. That gives a different guarantee from Linux mount isolation. See [execution details](technical-details.md#34-isolated-execution).

## 4. Coordination across nodes

The durable ledger gives concurrent writers a common starting point. Read the current value, copy it, reclaim expired leases where appropriate, apply a pure change and commit only if the old value still matches. A conflict requires another read and calculation. Bounded retries turn sustained contention into an explicit error. The implementation also serializes writers inside one process to reduce collision rates.

A heartbeat says that a node is alive. A lease says who may act for a project. A living node can lose a lease. Reassignment advances the fencing epoch, allowing a protected write to reject an older holder. A writer must actually check the fence for that protection to apply.

Local file locks avoid an external service. Separate VPS instances need shared storage with suitable locking semantics or a common coordination service. Independent files yield independent ledgers. See [concurrency and consistency](technical-details.md#5-concurrency-and-consistency).

Login throttling reuses compare-and-swap (CAS) for protective state. Count failures by source and by source plus username. An account-wide lock would let an unrelated source deny the administrator access. During a lock, reject even correct credentials before doing a digest comparison to limit wasted work and account-dependent timing. A successful login clears only the involved keys. Failure to update the ledger must deny admission. The [login transitions](technical-details.md#43-sessions-and-login) describe the consequences and limits.

## 5. Remote storage

The remote manifest is the commit point. Compare the local inventory, last push and remote manifest, upload changed objects and publish a new manifest only when the plan has succeeded. Planning can detect conflicting remote changes represented in the manifest. Recovery can reuse completed work after a failed publication. The [actual retry path](technical-details.md#33-cloud-synchronization) records pending local entries, so a local record alone cannot prove synchronization.

A missing local file could still be in use on another machine. Keep deletions pending and block publication until the caller explicitly requests `prune`. A failed deletion remains an error.

A second writer can act between planning and upload. Provider-level conditional writes such as `If-Match` and `If-None-Match` would be needed to close that race. Publishing last helps recovery without establishing strong concurrent-write guarantees.

## 6. Process state and the task list

The role's process contract specifies states, permitted paths, terminal states, deliverable checks and `must` and `forbid` rules. A parallel active set lets the session advance while retaining unfinished siblings. The destination must exist and be reachable. Required evidence, prohibited actions and persisted deliverables determine whether the transition can stand. Rejections preserve the prior active set and identify missing evidence or violations for the UI. See the [transition table](technical-details.md#41-process) for multi-step moves, terminal checks and deferred validation.

The model's task list serves a different purpose. It records a plan in the session with stable IDs, three statuses, text and notes. Pure operations should produce a session patch only when fields actually change. A query, an ID-only update or an identical replacement should leave storage alone. A missing or zero write limit should admit no items. The [todo implementation notes](technical-details.md#23-todo-items) identify cases where that policy still needs verification.

Keep the task list in system context. An ordinary message carrying the list could disappear from the next model request during compression.

## 7. Compression between turns

Preserve conversation history for review while constructing a smaller model request. The original design kept the system messages, rolling summary and most recent user instruction, then appended assistant and tool exchanges within the turn. Working memory now takes precedence over the summary. A role-authored handoff has a separate purpose and should pass through unchanged. See [context construction](technical-details.md#6-compression-and-context) for the handoff wiring gap and retention limits.

Prefer the model's summary when present. If it is missing, retain useful prior material and label any system-generated digest of tool exchanges. Apply a positive fallback budget to the combined old and new text. Capping only the latest contribution allows unbounded history to consume the budget. Distinguish that fallback policy from the size of a model-authored summary. A failed compressor should preserve the last valid memory.

## 8. A data-driven console with an information budget

The console uses HTML, CSS and JavaScript without a build step. View data declares menus, sections, cards, tables, forms, actions and machines. Rendering primitives interpret it. Register new pages and actions so the gates can compare specifications against actual controls.

The page click machine decides whether an interaction is allowed now. Each control also owns an `idle`, `busy`, `done` or `disabled` state. Every clickable instance needs an identity, click kind, destination and machine. An action with `data-act` alone lacks the required `data-ctl` identity.

Put decision-relevant information on the main screen and keep explanations one action away. A grid card has up to two lines of metadata. A section note gets one line. Paths, creation dates and recent activity belong in project details. Give longer help, examples and rationale a reachable explanation button, popover or drawer with a return path. Keep the brand solid, without gradients, glows or decorative shadows. Verify opening, closing and returning through real clicks. See [presentation rules](technical-details.md#7-console-information-design).

## 9. Gates need evidence of failure

Use static checks for control machines, screen graphs, live inventories, view conditions, card dimensions, copy, wiring and documentation consistency. Use public-interface tests to exercise calculations, transitions, concurrency, idempotency and boundaries. Contract probes need real assembly and HTTP to check authorization, scope, traversal, invalid parameters and replay.

A valid route can still carry malformed input. Cover digest selection, random lengths, hex truncation, WAV, JSON, SSE, model messages and ticket titles, bodies and child lists. Callers need structured error codes. Treat method, authentication, request framing and anonymous assets as separate admission checks. See the [HTTP rules](technical-details.md#35-http-and-static-assets) and [input boundaries](technical-details.md#54-reject-invalid-input-at-the-boundary).

Use real browsers and backends to exercise projects and tickets, reachable pages and safe controls. Test recovery with process termination, six processes contending for one key, lease expiry, duplicate delivery and restart. A process that died must not leave work apparently running or cause duplicate execution on recovery. The [test matrix](technical-details.md#8-gates-and-tests) explains where coverage floors and changed-line checks apply.

Every rule needs a counterexample that actually fails or direct DOM or persistence evidence. File existence, an HTTP 200 alone or a screenshot with no state inspection cannot establish success.

## 10. Trade-offs that must remain visible

Keep the [release limitations](technical-details.md#11-release-limitations) with any readiness claim. In particular, a local lock cannot coordinate separate ledgers, manifest ordering leaves a write race, and a filesystem boundary alone cannot isolate every resource. A compact UI still needs discoverable details.

Treat authentication and execution boundaries as fail-closed. A browser cookie alone cannot authorize a write through a link. A new route under an authentication prefix gains no automatic public status. Only the login shell and designated presentation assets may load anonymously. Data files such as JSON, YAML and Markdown require a session. Query credentials have a narrow SSE exception.

An empty expected password digest means no usable credential has been established. Reject a password change when the old or expected digest is empty or the comparison fails. Refuse malformed session tokens, missing expiry and invalid virtual paths at their own boundaries. The login ledger covers one layer of protection. Shared enforcement across hosts, CAPTCHA, device fingerprinting and long-term audit retention need separate evidence.

Coverage targets measure execution. The [public API policy](DESIGN-PHILOSOPHY.md#77-exercise-public-apis-and-measure-the-right-code) and [ADR 0008](adr/0008-coverage-private-layer-threshold-proposal.md) preserve the distinction between testing through an interface and measuring the pure logic behind it. Mutually exclusive platform branches call for combined Linux and Windows evidence. Keep modules and thresholds intact when one platform cannot exercise a branch.
