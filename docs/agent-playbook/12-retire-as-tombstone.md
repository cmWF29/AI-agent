---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Preserved retired IDs with enabled: false, retired and migration. Required loaders to skip them and reviewers to check registrations with definitions after a NameError. Refreshing data with --append restored 100% coverage from 97% after about 210 lines were removed. Added dependent views and dead styles to scope. Preserved historical mentions while requiring zero active references."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 12 Keep a tombstone for each retired object

## When to use it

A system of routes, documents, scripts, UI entry points and tests may need to retire together. Old tickets, external references and searches still depend on its identity.

## What goes wrong

Deleting files first can leave registrations pointing to missing functions, gates demanding nonexistent artifacts and indexes with dead links. Half-retired features left “for later” become hard to distinguish from active ones. Commented code evades execution and checks. Views, documents and manifests that still link to removed code can lead to a 404.

## Prompt

```
Retire a system in this order.

1. Generate an impact inventory with a script. List every match in configuration, requirements, scripts, frontend code, tests, generated documentation trees and indexes. Include the file and line for each.
2. Keep the object as a tombstone.
   enabled: false / callable: false / retired: {reason, by, date} / migration: <destination>
   Preserve id for historical tickets, external references and search.
3. Remove active references from route registrations, contract declarations, frontend entries, manifests, CI and tests.
   Justify each removal with the reference and any affected consumers.
4. Skip enabled:false wherever loaders enumerate objects, including QA gates, requirement-to-test mappings and contract tests. Otherwise the tombstone can cause new failures.
5. Put removal of an entire documentation tree in its own commit, separate from code changes.
6. Run targeted tests, the coverage gate, the retired object's gate (expect SKIP and exit code 0) and a repository-wide grep. Classify results as tombstone declarations, historical archives or active references. Require zero active references.
```

## Acceptance checks

- A targeted gate run must return `SKIP` with exit code 0. Check the [QA gate](../../scripts/gate_demand_qa.py) for handling of disabled requirements.
- Search active code, scripts, CI and current documentation for zero remaining uses. Account for all other matches as tombstones or archives.
- For each reference record removal, redirection or a reason to keep it.
- Keep coverage from dropping. Remove tests specific to deleted code and maintain 100% public facade coverage. See [coverage policy](../../scripts/coverage.json) for the separate thresholds.

## What happened

A route function disappeared from `__init__.py` while `ctx.api.register(...)` remained. The registration string still looked valid to static checks. At runtime we got a `NameError`. **Check definitions and registrations together.**

After deleting about 210 lines, reported coverage fell from 100% to 97%. Old results referred to the wrong line numbers. In that run, refreshing coverage data with `--append` restored the result.

The impact list missed a CSS `data-view` selector for a retired view and an upstream view that was the sole consumer of a retired mirror tree. Include dependent views and their styles.

We intentionally kept 20 lines of ticket history, four lines from old reports and one development log line. Removing every literal match would have altered the record for no benefit. State which measure you report, active references or all text matches.
