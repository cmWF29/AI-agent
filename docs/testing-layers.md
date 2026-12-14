# Test layers and gates

Use [scripts/gates.py](../scripts/gates.py) to select layers, set time limits and collect results. The existing `python test_start.py` entry point continues to run the [acceptance manifest](../ai_new/modules/agent_test/data/checks.yaml) independently. See the [architecture contract §8](ARCHITECTURE.md) for the acceptance groups and [diagnostic contract](prompt-contract.md) for failure messages.

## Layer overview

| Layer | Scope | What can fail | How the layer checks it |
| --- | --- | --- | --- |
| L0 | Static checks, architecture, docs and mappings | Unregistered control state machines, incorrect metric sources, missing click destinations, unreachable pages, broken conditions, unguarded read-only states, stale requirement mappings, disconnected form and API parameters, missing `completion` on entry requirements, asynchronous handoffs without consumers and dead code | [Registered gates](../scripts/lib/layers/l0_static.py) include dead-code and lifecycle scans. A bare module name, an unlabeled scenario or a nonexistent test method can invalidate a semantic mapping. |
| L1 | Backend unit tests (UT) | Pure-function errors, illegal transitions, races, broken idempotency and boundary cases | Discover all `agent_test/private/test_*.py` unittest modules, including ReAct flows, checklists and compression on each turn. See `tests` in [metrics.json](metrics.json) for file and `def test_` counts. |
| L2 | Interface contracts | Untrusted input, unauthenticated access, exposed internal routes, unauthorized direct calls, path traversal and duplicate execution | Boot the real application and use the HTTP gateway for invalid input, routing, authentication and traversal probes. Check authorization and idempotency against the assembled context. |
| L3 | Browser system tests (ST) | Dead buttons, missing dialogs or forms, stale lists after submission, creation after archival, silent backend rejection of inline actions, stale message timestamps or missing right-aligned user bubbles | Playwright drives Chromium against a real backend. Discover views and dialog forms dynamically and exercise the scenarios below. |
| L4 | Resilience | Process termination, interrupted writes, expired leases, offline nodes, repeated deliveries and duplicate work after recovery | [resilience_drill.py](../scripts/resilience_drill.py) exercises hard termination (SIGKILL on POSIX), six concurrent processes and the real idempotency ledger through `store.claim`, `store.renew`, `store.settle` and `store.sweep`. |
| L6 | Black-box HTTP system tests (ST) | End-to-end failures despite passing interface tests, protocol and permission errors, concurrent creation and deletion, version conflicts, failed read-only cascades and false success during upstream outages | [verify_api_e2e.py](../scripts/verify_api_e2e.py) sends real HTTP requests to the port returned by bootstrap. The layer also exercises actual network failures. |
| L7 | Operational resilience system tests (ST) | Missing on-disk state, history lost on restart, migration failures and sessions stuck when an upstream accepts a connection but never replies | [l7_ops.py](../scripts/lib/layers/l7_ops.py) uses real directories, service shutdowns, restarts, migration, a stalled upstream and scheduled ticket creation. |
| Coverage | Standalone checks outside `gates.py` | Passing tests that leave public behavior uncovered or rely on aggregate coverage as a proxy for quality | Run `coverage run --branch`, `gate_coverage.py` and `gate_diff_coverage.py`. Check facade, private pure-function and changed-line thresholds separately. |

**L3 browser scenarios.** The earlier suite described seven scenarios. The [layer registry](../scripts/lib/layers/l3_e2e.py) now selects eight from [verify_e2e.py](../scripts/verify_e2e.py).

- `project` creates, renames, archives and deletes a project.
- `ticket` creates a ticket, sends a message, checks the reply and closes the ticket. After sending, the human message in `ticket-thread` must have an `at` later than the previous maximum. Its right-aligned bubble must appear in the DOM. Verify the PM status board occupies space on desktop and at 390px, and that the bubble contains no raw completion JSON. Inject a real question card, choose an option, fill in free text and submit. Check that the human message retains `qid` and `answers`.
- `ticket-multi` and `ticket-rounds` exercise multiple turns, including two follow-ups on one ticket. The composer must become available after each completed turn.
- `archive-guard` checks that the entry point for a new ticket becomes unavailable after archival.
- `timer-ui` uses the expression editor dialog and the actual pause, resume and delete buttons, including their disabled conditions.
- `roles-dom` runs a PM turn, dispatches a developer, checks distinct authors in group chat and distinct sessions on member cards, then closes the ticket and checks cleanup.
- `console-nav` covers the main console navigation.

**L6 HTTP scenarios.** The earlier suite covered 26 scenarios. The current `SCENARIOS` table gives `--scenario all` 31 scenarios and reserves `bench` for a separate run. Coverage includes project renames and ticket references, knowledge versions and append scope, actual timer-triggered tickets, node claims, 12-way concurrency, isolation across simultaneous roles, ticket split limits, read-only cascades and session cleanup on close, artifact boundaries, 405, 404, malformed YAML and ETag 304 responses.

The separate `bench` run checks nine behaviors. These cover idempotent creation, rejection without orphans, a return to idle across turns, policy after closure, concurrent merges, final state across modules, three successful independent trials (`pass^k`), read-only archives and input boundaries. Each case points back to a requirement. `gate_demand_tests.py` checks the scenario labels.

The network drill sends requests to an upstream returning HTTP 500. One earlier run recorded nine real requests. The current check requires at least one request, a return to idle and no invented reply. The same service must work again when the upstream recovers. A disconnected upstream port must degrade gracefully without hanging.

**L7 operational scenarios.** Check project, ticket, session, log index, knowledge and timer audit contents on disk. Stop the service and require its old port to refuse connections. Reboot with the same directory and verify counts never decrease, the original turn remains readable, timers and knowledge survive, new writes reach disk and the event queue file persists. Also interrupt an active turn and check recovery for lost user messages or duplicate replies. Copy the whole tree to a new root, verify identical contents, write to the new root and confirm the old root remains unchanged. A silent upstream must allow a bounded return to idle with no fabricated reply and leave the service ready for more work. Finally, let the background scanner create a ticket for cron `* * * * *` and persist the fired slot.

## Run individual layers

```bash
# Run the default set.
python3 scripts/gates.py

# Select layers.
python3 scripts/gates.py --only L0,L2

# Select L0 gates and L1 modules by name.
python3 scripts/gates.py --only controls,views,test_idem

# Capture machine-readable CI output.
python3 scripts/gates.py --json

# Override the runner's default of 900 seconds.
python3 scripts/gates.py --timeout 180
```

Each selected layer can report independently even if another fails. Run an L0 gate directly as `python3 scripts/gate_<name>.py`. For L1 modules registered in the manifest, use `python test_start.py --only <check-id>`.

## Timeouts

- The command-line default is 900 seconds. Each layer applies the supplied wall-clock limit according to its runner. L0 times each gate and L1 each module. L3 divides its budget between scenarios and page checks, with minimum times.
- L2 uses a five-second default client timeout per probe. Its runner accepts `timeout` but does not forward the CLI value to each request. Malformed input must neither hang nor produce HTTP 500.
- Timeouts fail the check. Look for the elapsed time and the process that failed to exit in the failure summary. Never silently skip a timeout.

## Read a failure

The text report gives `[PASS]` or `[FAIL]` followed by the layer, title and elapsed time. Raw output and failed checks follow each heading. Lines beginning with `!!` name a check and its evidence. The final summary compares the number of passing layers with the number run.

- Trace each failure to the route, status code, data source or control ID. See [gate messages](gate-messages.md) for the evidence expected.
- `--json` returns `{ok, layers:[{layer,title,ok,duration,checks,output,note}]}`.
- Start with L0 structure and mappings, then L1 units and L2 contracts. Use L3 and L4 to catch remaining integration and recovery failures. Check L6 and L7 for HTTP and operational evidence.

## Where to add cases

- **L0 static rules.** Reuse `scripts/lib/scan/` for the module capability graph, function references, frontend control and state-machine relationships and requirement-to-test mappings. Add `scripts/gate_*.py` and register it in `l0_static.GATES`. Keep parsing in the shared scanner.
- **L1 backend tests.** Put cases by module under `ai_new/modules/agent_test/private/`. Reuse `_fixtures.py` for staging and `stub_llm.py` for stubs. Register the check in `data/checks.yaml`.
- **L1 boundaries.** `test_security_boundaries.py` covers token characters, empty digests, missing expiration, old digests after password changes, bwrap virtual path escapes, invalid ASR chunks and audio types, static asset restrictions, codec and LLM message shapes, login throttling keys and records, and ticket input types and lengths. `test_core` covers read-only GET, anonymous allowlists, body limits, rejected chunked input, security headers, real login throttling round trips and peer override handling. The manifest lists `boundaries` and `http-gate`. The earlier `auth-throttle` ID is absent. Find throttling tests in `test_core`.
- **L2 contract probes.** Add route-specific invalid-input, authentication, authorization, traversal and idempotency cases to `scripts/lib/layers/l2_contract.py`. Exercise the assembled service. Mock assertions alone are insufficient.
- **L3 browser tests.** `scripts/lib/layers/l3_e2e.py` boots a temporary service and invokes `scripts/verify_pages.py` and `scripts/verify_e2e.py`. Discover pages and forms through `views-list`. Add real browser journeys to the scenario script and register them in the layer. Avoid mock assertions.
- **L7 operational tests.** Use real directories and processes in `scripts/lib/layers/l7_ops.py`. Session records are append-only. Merge human messages added after the snapshot when marking a session running, checkpointing a turn and writing back the result. Otherwise an old snapshot can overwrite messages sent during execution. See `_run_pure._merge_tail`, `_run_pure._with_later`, `react/_pure._merge_tail` and `react/_pure._keep_appended`. Use `_bootstrap.boot(root=...)` to reopen or migrate real data and `stub_net=False` to retain real sockets. Wait for the background `timer-tick` thread to run cron without an API shortcut. Verify persistence directly in project and ticket YAML, `agent/logs/index.yaml`, session logs, knowledge Markdown, `agent/timer/audit.jsonl` and the fired slots in `timers.yaml`. In-memory return values alone cannot prove persistence.
- **L6 black-box tests.** `scripts/lib/layers/l6_blackbox.py` boots the application and translates scenario OK/FAIL results into checks. Add a business journey to `SCENARIOS` in `scripts/verify_api_e2e.py` for automatic inclusion. Use the assigned port throughout. Hard-coding 8787 produces spurious failures with ephemeral ports. Run a real upstream that can switch between errors and recovery using `stub_net=False`. Test for hangs, fabricated replies and recovery without in-process substitutes. Add each new benchmark label, its requirement reference and a final-state assertion to `agent-bench.cases` in `checks.yaml` or the L0 mapping gate fails. For E2E runs use `scripts/e2e_stage_data.py` to copy module data into a temporary root. Keep the source tree read-only.
- **L4 resilience.** `scripts/lib/layers/l4_resilience.py` invokes `scripts/resilience_drill.py`. Exercise actual termination, six processes competing for a key, expired lease sweeps and recovery without duplicate execution. Give subprocesses isolated `AI_NEW_DATA` outside the source tree.

## Coverage gates

```bash
# Run the suite with branch coverage and write /tmp/hive.coverage.
cd ai_new/modules/agent_test/private
python3 -m coverage run --rcfile=../../../../scripts/coverage.ini --branch --data-file=/tmp/hive.coverage \
  --source="$(cd ../../../.. && pwd)/ai_new/modules" -m unittest <module-list>
cd ../../../..
python3 scripts/gate_coverage.py --data-file /tmp/hive.coverage
```

Replace `<module-list>` with the selected module names. [scripts/coverage.json](../scripts/coverage.json) is authoritative.

| Scope | Lines | Branches |
| --- | ---: | ---: |
| Public facades, `api_globs` matching `ai_new/modules/*/*/__init__.py` | 100% | 100% |
| Private pure functions and state machines, `private_pure_globs` matching `ai_new/modules/*/*/private/_pure.py` | 86% | 73% |
| Overall (`line` and `branch`) | 0.0, report only | 0.0, report only |
| Changed executable lines, `changed_line` | 100% | No separate branch threshold |

The private thresholds can only rise. The 2026-12-13 baseline measured 86.3% line and 73.6% branch coverage across 24 files, 5,028 lines and 2,260 branches. The private scope excludes I/O and assembly. `critical_modules=[]` sets no additional critical-module threshold.

- Combine Linux and Windows coverage for mutually exclusive platform branches. Do not use single-platform pragmas or remove modules to reach the target.
- Exclude test code and frontend static assets.
- Missing coverage data fails the gate.
- Even at 100%, important mechanisms need assertions about behavior. Exercise lines and branches with real inputs.

Run the changed-line gate separately.

```bash
python3 scripts/gate_diff_coverage.py --data-file /tmp/hive.coverage
```

- Use `GITHUB_BASE_SHA` in CI and fall back to `HEAD^` locally. Fail if no usable base exists.
- Count added product Python lines in `ai_new/modules` over `base..HEAD`. Exclude tests and frontend resources.
- Determine executability from `executed_lines` and `missing_lines` in the coverage report. Apply `changed_line` from `coverage.json`.
- A reported file passes if none of its added lines are executable. A new file absent from the report fails.

## Relationship to existing modules

L1 calls the existing tests and leaves their assertions in place. The original baseline lists `test_core`, `test_architecture`, `test_demands`, `test_demand_engine`, `test_boot_graph`, `test_transport`, `test_idem` and `test_stub_proto`. The runner discovers the actual module list from disk. See `tests.test_functions` in [metrics.json](metrics.json) for the measured total.

The existing `structure`, `assembly`, `language`, `transport`, `behaviour` and `demands` groups retain their meaning. The layered entry point adds filtering and a different summary while preserving those modules.
