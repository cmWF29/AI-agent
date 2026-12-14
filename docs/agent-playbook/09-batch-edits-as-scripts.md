---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Required dry runs, assertions, idempotence and equivalence checks after a quoting script damaged 27 entries. A slice retained its end anchor in four places. Skip and report missing anchors. Match the complete expected fragment to avoid false completion."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 09 Script batch edits and verify equivalence

## When to use it

Use a script for repetitive renames, new fields, wording replacements, file moves or quotation fixes across dozens of files. A missed manual edit may surface weeks later.

## What goes wrong

By file 27 it is easy to forget the indentation used in file three. A script that fails halfway can add a field twice on the next run. Without assertions, a broken edit can pass unnoticed until someone reads the diff. A count of changed files alone says nothing about unintended changes.

## Prompt

```
Script this batch. Avoid manual edits to individual files.

1. Run a dry run first. Print the file, line, old text and proposed text for human inspection.
2. Make the script idempotent. Recognize completed changes and skip them. Reruns must leave the same result.
3. Assert immediately that expected files changed == actual files changed. Fail on any difference.
4. Before writing, copy originals into *_before_<batch>/ for a later deep comparison.
5. After writing, allow only target fields to change. Preserve all other values exactly. Compare YAML structure rather than relying on text diffs.
6. For deletions or replacements across files, skip any location missing an anchor. Report each skipped location for a human decision.
```

## Acceptance checks

- Run the script again. The second run must report zero changes.
- Compare the backup and output trees recursively. Only approved fields may differ. For example, [verify_req_writeback.py](../../tools/demand/verify_req_writeback.py) limits changes to `what` and `how`, preserves `claim` and `promise` exactly and checks the text from `answers:` onward.
- A failed assertion must return a nonzero exit code and identify the file and line.
- Run the full test suite even for changes confined to data.

## What happened

A key-quoting script turned `max_attempts: 3` into `max_attempts 3`. With no dry run or assertions, it damaged 27 entries before tests failed. We wrote another script to repair the batch. Manual corrections would have obscured which changes came from which run.

By default `slice_between(start, end)` kept the end anchor. Four partial deletions left an `except`, registration lines or broken joins between test methods. The script now skips and reports missing anchors. A separate targeted repair script cleaned up the four sites.

A check for an existing target line also reported success after a different edit to the line. Match the entire expected fragment. Finding a keyword proves too little.
