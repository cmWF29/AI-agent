# Gate failures that explain how to fix the problem

A failure should tell the next AI developer what to change and which shortcuts the gate will reject. Include all four parts below so the developer can act on the evidence. See [Design philosophy §7.8](DESIGN-PHILOSOPHY.md) and the [diagnostic contract §3](prompt-contract.md).

Use the shared [gate message helpers](../scripts/gate_semantics.py) for this format.

- `problem(what, why, evidence=[...], do=..., forbid=...)` renders the full multiline message.
- `short(what, why, do=..., forbid=...)` fits a high-volume report on one line. Include the evidence in the text.

`gate_deadcode`, `gate_coverage` and `gate_demand_qa` use this helper. The earlier integration list also included `gate_docsync`, which is absent from the current scripts. Use the shared implementation for new messages in this format. For structured diagnostics use [Diagnostic](../scripts/lib/diagnostics.py). Avoid assembling ad hoc strings.

## 1. Four parts of a failure

The heading identifies the object and the fault. The four lines below use English labels. Check the linked helper for the exact output in each build.

```text
✗ <object> — <one sentence describing the fault>
  Why: <criterion behind the decision>
  Evidence: <line, symbol, value, expected and actual results>
  Action: <specific file and action>
  Forbidden: <shortcuts the gate rejects>
```

Write it as a task an agent can pick up directly. Give the path, point to a line and make the remedy concrete enough to run as a command.

## 2. Weak and actionable examples

The right column gives English renderings of illustrative messages.

| Weak | Actionable |
| --- | --- |
| `docsync: stale_hash x.py` | `docs/code/x.py.md` no longer reflects the source. Body line 9 should read “...returns a handle or None” but reads “...”. Update the body to match the source semantics and rerun `gen_docs`. Do not change only the hash. |
| `coverage failed: 87.3% < 100%` | Public API coverage is 87.3%. `api/__init__.py` has 6 uncovered lines and 2 uncovered branches. Add public behavior tests for success, failure, concurrency, recovery after interruption and multiple nodes. Do not narrow `api_globs` or add `pragma: no cover`. |
| `dead code: 34 symbols` | `a/b.py:86 archive_merge` has no references in the repository. Direct calls in the module, registries, requirement `do` trees and tool tables all missed it. Wire up the route or remove the function and its mirror documentation. Do not add `noqa`, an allowlist or a dummy caller. |

## 3. Shortcuts that every gate must explicitly forbid

List ways to manufacture a pass under `Forbidden`.

- Changing only `hash` or `updated` in a document header while leaving stale body text.
- Deleting a document or artifact to force regeneration.
- Adding allowlists, `# noqa`, `deadcode:ignore`, skip lists or xfail lists.
- Lowering thresholds, narrowing `api_globs` or adding `# pragma: no cover`.
- Creating a caller solely to reference dead code or adding an empty test.
- Counting an empty string as an answer for a question deemed inapplicable.

## 4. How the documentation sync check detected stale content

The original check compared the header hash with the current source hash. Anyone could edit that line. The revised check compared the document body with the body rendered from the current source, allowing handwritten additions after the generated block. That comparison exposed changes in meaning.

The historical experiment produced these results.

| Change | Observed result |
| --- | --- |
| Edit the source only | Fail with `stale-body` and the affected line |
| Edit the source and update only the hash | Fail with `stale-body` at the same line |
| Rewrite the body to reflect the changed source and append notes | Pass |
| Restore everything | Pass |

## 5. What widespread failures exposed

During migration, one scan flagged 204 of 204 requirements, 7,575 unanswered questions and 136 dead-code findings. Those figures describe that run. Resolve the outstanding work one answer and one missing connection at a time. Keep the checks intact.

## 6. What the clickable inventory signs

[dom_sig.py](../scripts/lib/dom_sig.py) gives [gate_inventory.py](../scripts/gate_inventory.py) and [ui_inventory.py](../scripts/ui_inventory.py) the same inputs. For `view-*.yaml` it flattens the requirement and serializes only `view` as JSON with sorted keys. It reads `console.yaml`, `manage.html` and the listed frontend scripts in full, normalizing CRLF to LF. Requirement `answers` never enter the rendered view, so editing them alone does not force a browser rescan.

The original change to this calculation backfilled only `sig` in `ui-inventory.json` without rescanning. Every control ID, state machine and destination stayed intact. That was a one-time migration. Today's gate checks both `sig` and per-file `sources`. When a signed DOM input changes, [rescan and reconcile](frontend-rules.md) the inventory. Never hand-edit signatures or rows to bypass the scan.
