# ADR 0008 — Coverage of private pure functions

**Baseline adopted on 2026-12-13.** The [configuration](../../scripts/coverage.json) and [gate](../../scripts/gate_coverage.py) define the effective scope. The original per-module proposal remains distinct from the aggregate threshold that shipped.

## Context

The H4 review on 2026-12-12 found that complete facade coverage could leave branches in the ticket, session and demand state machines untested. [Design philosophy §7.7](../DESIGN-PHILOSOPHY.md) calls for tests through public APIs. We need to see which internal branches those calls reach without binding tests to a particular private implementation.

## Decision

Keep the facade line and branch targets and the changed-line target at 100%. Report overall line and branch measurements. Apply an additional aggregate floor to files matching `private_pure_globs`. On adoption the floors were 86% of lines and 73% of branches. The measured baseline was 86.3% and 73.6% across 24 files, 5,028 lines and 2,260 branches. Raise the floors as coverage improves. Leave private I/O, transport and assembly outside that set.

## Earlier proposal

The first review could propose a policy but could not change the configuration. It suggested per-module floors through `critical_modules`, piloting tickets, sessions and demand_engine in that order. The adopted baseline uses a separate aggregate across `private/_pure.py`. An empty `critical_modules` list does not disable it.

For any subsequent rollout, run both coverage gates against clean CI inputs, update [testing guidance](../testing-layers.md) and [technical principles](../technical-principles.md), check [CI scope](../ci-parity-exceptions.md) and refresh measured counts where needed.

## Consequences and alternatives

The aggregate catches regressions that leave the facade green. A strong module can still mask a weak one. Keep the boundary between pure computation and I/O clear. Per-module floors would require ongoing baselines and exception handling.

A global 100% target would encourage assertions on private assembly details. A facade-only target leaves core transitions unmeasured. Imposing new thresholds before measuring a clean baseline would confuse a rollout failure with a regression.
