# Agent playbook index

The [playbook](README.md) explains how to choose prompts. Since v2 (2026-12-12), each pattern has `version`, `changelog` and `last-verified` fields. Revise the version, append a changelog entry and update the verification record and index together when the contract changes.

## Versions and historical verification

| No. | Pattern | version | last-verified |
| --- | --- | --- | --- |
| 01 | [Separate clarification from implementation review](01-clarify-vs-impl-two-stage.md) | 2.0.0 | 2026-12-12 |
| 02 | [Limit review to reachable function bodies](02-scope-narrowing-to-function-body.md) | 2.0.0 | 2026-12-12 |
| 03 | [Keep gaps visible in all four answer states](03-gap-is-noncompliance.md) | 2.0.0 | 2026-12-12 |
| 04 | [Derive every active clarification question](04-clarify-exhaustive-derivation.md) | 2.0.0 | 2026-12-12 |
| 05 | [Keep a failing gate independent of the fix](05-gate-is-not-reverse-engineerable.md) | 2.0.0 | 2026-12-12 |
| 06 | [Separate `what` and `how` in YAML](06-split-what-and-how.md) | 2.0.0 | 2026-12-12 |
| 07 | [Declare shared terms once with `inherit`](07-platform-contract-inherit.md) | 2.0.0 | 2026-12-12 |
| 08 | [Give fresh reviewers no hints from old work](08-fresh-agent-no-old-artifacts.md) | 2.0.0 | 2026-12-12 |
| 09 | [Script batch edits and verify equivalence](09-batch-edits-as-scripts.md) | 2.0.0 | 2026-12-12 |
| 10 | [Run automated checks before parallel review](10-mechanical-scan-before-concurrency.md) | 2.0.0 | 2026-12-12 |
| 11 | [Assign one writer per path](11-concurrency-grouping-and-file-ownership.md) | 2.0.0 | 2026-12-12 |
| 12 | [Keep a tombstone for each retired object](12-retire-as-tombstone.md) | 2.0.0 | 2026-12-12 |
| 13 | [Make visual geometry testable](13-visual-geometry-assertable.md) | 1.0.0 | 2026-12-12 |
| 14 | [Treat the client as a dimension](14-platform-is-dimension-not-cartesian-product.md) | 1.0.0 | 2026-12-12 |
| 15 | [Make defaults explicit and observable](15-defaults-explicit-and-observable.md) | 1.0.0 | 2026-12-12 |
| 16 | [Make dependencies verifiable by automated checks](16-dependencies-mechanically-verifiable.md) | 1.0.0 | 2026-12-12 |
| 17 | [Give each design decision a fresh context](17-decisions-go-to-fresh-context.md) | 1.1.0 | 2026-12-13 |

- **01–12.** The v2 review completed the headers, checked the three fields against this index by script, scanned for identifying details and included a manual reread.
- **13–16.** Each first edition covered the rule, rationale, steps and counterexamples. A script checked headers and redactions. Reviewers reread the text.
- **17.** The 1.1.0 review replayed the offline input package and independently verified the receipt.

## Quick reference

| No. | Use when | Key instruction |
| --- | --- | --- |
| [01](01-clarify-vs-impl-two-stage.md) | Reviewing requirements or accepting work | Assess completeness and implementation conformance independently. Keep two artifacts. |
| [02](02-scope-narrowing-to-function-body.md) | Static analysis and code archaeology | Follow callee names breadth first from the entry point. Exclude unrelated functions. |
| [03](03-gap-is-noncompliance.md) | Designing gates | Distinguish `answered`, `partial`, `na` and `unspecified`. Preserve every failure. |
| [04](04-clarify-exhaustive-derivation.md) | Generating checklists | Count the complete active set. Answers can close follow-ups. |
| [05](05-gate-is-not-reverse-engineerable.md) | Investigating failures | Preserve gate criteria and requirement intent when fixing failures. |
| [06](06-split-what-and-how.md) | Structuring requirements | State public promises in `what` and the execution plan in `how`. Neither can fill omissions in the other. |
| [07](07-platform-contract-inherit.md) | Consolidating common obligations | Inherit a shared platform contract and avoid copied text. |
| [08](08-fresh-agent-no-old-artifacts.md) | Rework and reassessment | Assign a fresh agent and withhold old work products. |
| [09](09-batch-edits-as-scripts.md) | Renames, moves and replacements across files | Make repetitive edits with idempotent, rerunnable scripts and assertions. |
| [10](10-mechanical-scan-before-concurrency.md) | Clearing a large backlog | Complete repeatable checks first. Reserve interpretation for people and agents. |
| [11](11-concurrency-grouping-and-file-ownership.md) | Parallel work | The coordinator owns shared files. Workers save only their own results as they finish. |
| [12](12-retire-as-tombstone.md) | Retiring a system | Preserve `id`, set `enabled: false`, add `retired` and `migration`, and skip the object when loading. |
| [13](13-visual-geometry-assertable.md) | Frontend requirements and UI acceptance | Assert placement, size ranges, appearance, hit areas and overflow. Reject “adaptive” and “follow the mockup.” |
| [14](14-platform-is-dimension-not-cartesian-product.md) | Multiple clients and resolutions | Use `geom` for the baseline and `term` for deviations. Aim for O(elements) shared definitions while retaining required per-device rows. |
| [15](15-defaults-explicit-and-observable.md) | Configuration and fallback behavior | Give the value, basis and override order. Expose the effective setting in a response or log. |
| [16](16-dependencies-mechanically-verifiable.md) | Environment parity, deployment and CI | Compare declarations, locks and the environment for runtimes, tools, libraries, system capabilities, services and isolation boundaries. |
| [17](17-decisions-go-to-fresh-context.md) | Architecture, design and ADRs | Use only authorized decision inputs. Exclude implementation details. Record `decided`, `basis` and `revisit_if`. |

## Suggested combinations

- **Full requirements review** uses 06 → 01 → 03 → 04 → 05.
- **Large-scale rework** uses 08 → 09 → 10 → 11.
- **Retiring a system** uses 12 → 05 → 09.
- **Any parallel work** pairs 11 for avoiding write conflicts with 10 for avoiding wasted effort.
- **Frontend and multi-client requirements** use 13 → 14 → 03. Write geometry assertions, consolidate client differences and apply the four answer states.
- **Defaults and environment dependencies** use 15 → 16 → 06. Specify defaults, verify dependencies and record the result in `what` and `how`.
- **Architecture decisions** use 17 → 07 → 12. Decide independently, put shared obligations in the platform contract and retain tombstones for retired decisions.
