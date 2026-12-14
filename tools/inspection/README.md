# Offline patrol

For every DOM element, run `python -B tools/inspection/patrol.py --scan elements`. Dispatch the two
generated assignments, then run `python -B tools/inspection/patrol.py --verify-scan elements`.
Open the verified run's `index.html` in a modern browser. This portable, offline file contains
the complete inventory, screenshots and replies. See [PATROL.md](PATROL.md)
for the coverage definition and the difference between a full inventory and a button scan.

For a full inspection round, follow [PATROL.md](PATROL.md). Run
`py -3.13 -B tools/inspection/patrol.py --scan all` to generate independent review tasks for
business, quality, visible controls, dynamic tests, source language and repository ownership.
Use `--scan quality --batch-size 8` for a roster of smaller independent assignments. Use
`--verify-scan quality --batch-size 8` to check receipts and locate outstanding work.
Use `--scan ownership` alone to compare
the [requirements](../../requirements/README.md) with source files, cases and gates. The unflagged command
below still covers APIs and architecture.

Run from the repository root. Keep `reviews/`, `lifecycle.jsonl` and assignment receipts across runs.
The existing review commands remain independent of implementation work.

```powershell
py -3.13 -B tools/inspection/patrol.py
py -3.13 -B tools/inspection/patrol.py --only health.live
# After reviewing the cited evidence in replies/health.live.json
py -3.13 -B tools/inspection/patrol.py --record health.live
```

## Generate implementation assignments

Add one or more rows to any `tools/inspection/definitions/*.yaml` file. Each unique lowercase
`work.*` ID becomes a separate Markdown file. Use explicit UTF-8 paths relative to the repository
with forward slashes and active question IDs. For example, save this as `definitions/example.yaml`.

```yaml
- id: work.example
  purpose: Improve diagnostics for invalid definitions.
  scope: Edit only tools/inspection/patrol.py and tools/inspection/test_patrol.py.
  acceptance: Include the offending task ID in errors and test an invalid question.
  inputs: [tools/inspection/patrol.py, tools/inspection/test_patrol.py]
  questions: [Q.act.post, Q.fail.partial]
```

```powershell
py -3.13 -B tools/inspection/patrol.py --assign
py -3.13 -B tools/inspection/patrol.py --check work.example
```

Dispatch only `assignments/work.example.md`. It lists input hashes, lines and bytes.
The agent checks the snapshot before coding and records actual reads, extra lookups and reasons
in `work.example.preflight.json` and `work.example.result.json`. Both JSON objects need the issued
`snapshot` string. The result also needs `status` set to `success` or `gap`.

Coordinate one writer per task. Once the preflight matches the issued Markdown snapshot,
`--assign` keeps that active assignment in place, even if its inputs change. It reports stale IDs,
issued and current hashes and the next command, then refreshes other assignments normally.
These notices allow a successful batch exit. Missing or mismatched preflight leaves a task
eligible for refresh. Correct invalid JSON or invalid definitions before retrying a failed scan.

Review both receipts, code changes and evidence before closure. Repeat `--check` to obtain the
current snapshot. A source edit produces a nonzero stale result with the new hash. Keep the
issued hash in both receipts. After verifying every change, substitute the current hash for
HASH below. Closure checks the definition, selected questions and complete issued instructions
against the original input manifest. The reviewer judges the quality of the changes.

```powershell
py -3.13 -B tools/inspection/patrol.py --close work.example --snapshot HASH
```

Closure saves both receipts in the log and removes pending Markdown until the source,
definition or questions change.

If instructions or questions changed, or the worker abandoned the task, stop the previous
writer and explicitly reissue that one active assignment. This moves its prior receipts to
a unique subdirectory under `assignments/` (printed on screen), even for an unchanged hash.
It leaves other tasks and the lifecycle log alone. Dispatch the new Markdown for fresh review.

```powershell
py -3.13 -B tools/inspection/patrol.py --reissue work.example
```

Retirement still withdraws dispatched work. Removing a definition and running `--assign` removes only
its generated Markdown. A restored definition can recur.

## Export quality gaps

Select exact quality IDs with repeated `--id`, or request the first N open records of one
kind in ID order. The inventory is scanned statically. Export does not run discovered tests
or gates. Only the selected work definitions and assignments are refreshed.

```powershell
$env:PYTHONUTF8 = '1'
$packets = 'tools/inspection/quality_packets.py'
$test = 'test:ai_new/modules/agent_test/private/test_gate_demand_tests.py::GateDemandTestsTest.test_bench_label_without_case_fails'
py -3.13 -B $packets --id $test --id 'gate:scripts/gate_demand_tests.py'
py -3.13 -B $packets --kind gate --limit 2
py -3.13 -B $packets --kind test --limit 2
py -3.13 -B tools/inspection/test_quality_packets.py
```

Append `--out "$env:TEMP\hive-patrol-preview"` to preview in a separate patrol directory.
Dispatch the printed Markdown from the normal directory. The stable `work.quality.<kind>.<hash>`
uses the full quality ID, so source edits preserve retirement. Each worker edits one review
and its receipts. Preserve partial answers and report `gap` until the single-ID audit passes.
For definition-only errors one active question supplies context. It needs no new answer.

Definitions capture the gaps at export time. Patrol checks listed files and selected questions,
but cannot detect a newly created review, changed dependencies or newly applicable questions.
Re-export the exact ID before dispatch and after reviewed closure to remove resolved work.
An active preflight freezes the assignment and its definition. For abandoned or incomplete
work, stop the writer, use `--reissue` to archive receipts, then export the exact ID again.
Retire with the printed work ID before removing a source. Batches skip retired and active
assignments and can revisit the same gaps. Discovery errors and conflicts stop export.
After an I/O failure, correct the problem and repeat the same selection.

## Retire or restore

Definitions start active. Append a reasoned event for a single ID or a family
(`api`, `arch`, `work`). Family retirement covers future additions. Reactivating a family
preserves individual retirements. Reviewed versions stay closed. Examples follow.

```powershell
py -3.13 -B tools/inspection/patrol.py --retire work.example --reason "Superseded by validation tests"
py -3.13 -B tools/inspection/patrol.py --reactivate work.example --reason "Validation changed"
py -3.13 -B tools/inspection/patrol.py --retire arch --reason "Architecture review moved"
py -3.13 -B tools/inspection/patrol.py --reactivate arch --reason "Review resumed"
```

The append-only log preserves reasons and does not modify API or architecture review receipts.
Retire before removing an ID from its source. Work batches validate active rows before writing.
Failures return nonzero. If a refresh fails after a lifecycle event was appended, fix the input
or I/O error and rerun the relevant scan (`--assign` for work, no flags for API and architecture).
Logs and generated files are local files with no cross-process lock or multi-file transaction.
