---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Assigned shared files and serial generation to the coordinator after silent YAML overwrites and mixed generator output. Workers wrote only their own results and saved each as it finished. The framework allowed five workers. Six related requirements took about 2.2 times as long as one isolated review."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 11 Assign one writer per path and save each result as it arrives

## When to use it

Several agents editing a repository or dataset can overwrite shared files, duplicate work on one object or “improve” another agent's assignment even when their main files differ.

## What goes wrong

A request to “avoid conflicts” leaves ownership undefined until a costly late collision. An even split by item count can give two agents the same YAML file. The last write silently wins. Waiting for a whole batch makes one stalled item block everyone. Asking workers to run generators or gates that rewrite indexes, manifests or mappings risks shared changes.

## Prompt

```
Assign exclusive write access by path.

- Only the coordinator may edit shared gate scripts, tools, platform contracts, indexes, manifests and generated files.
- Workers write only their own findings, drafts or gap lists at <out>/<id>.<suffix>.
- Give each object one writer at a time. Save its result and run its acceptance command immediately, then take the next item. Keep available slots busy without waiting for an entire batch.
- Only the coordinator may run generators that rewrite shared files. Run them serially.
- Report peak worker count, the objects assigned to each agent and total elapsed time.
```

For a patrol, follow the [generated assignments and dispatch rules](../../tools/inspection/PATROL.md). A worker's permitted paths and checks come from its assignment.

## Acceptance checks

- Attribute every changed file in `git status` to exactly one writer.
- Verify a single version per object. The file's `mtime` should fall within its owner's execution interval.
- Trace every change to a shared index, manifest or contract to the coordinator. Workers' output directories must contain no copies.
- Require zero collisions, including collisions resolved later.

## What happened

The framework in that run allowed five concurrent workers. It rejected the sixth with `concurrency limit 5`. We had to schedule eight groups across five rolling slots. Determine the current limit for each run.

In an earlier timing trial, one agent reviewing six requirements in the same family took about 2.2 times as long as one isolated review. Reading the code once saved work. That measurement predates the [fresh-context rule for independent judgments](../DESIGN-PHILOSOPHY.md).

The requirement-to-test mapping and UI manifest both required full regeneration. Two simultaneous runs incorporated one another's changes. We assigned serial regeneration to the coordinator and required reports to disclose any incidental changes.
