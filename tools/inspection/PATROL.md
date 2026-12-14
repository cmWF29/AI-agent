# Patrol playbook

A coordinator starts here. A worker given an assignment path follows just that file. Keep project instructions, code and reports in English. Preserve literal UI strings and evidence in their source language.

## Choose the inventory

Run from the repository root. The examples use Python 3.13 and local Playwright Chromium. On Windows `py -3.13` can replace `python`.

| Request | Collect | Review scope |
|---|---|---|
| Repository requirements, files, tests and gates | `python -B tools/inspection/patrol.py --scan ownership` | Compare the [requirement tree](../../requirements/README.md) with present Git files and discovered checks. Dispatch discrepancies only. |
| Workspace file necessity | `python -B tools/inspection/repository.py` | The repository and **its entire parent directory**. Use only for an explicitly authorized workspace. See [file review](#file-review). |
| Frontend elements, layout or alignment | `python -B tools/inspection/patrol.py --scan elements` | Each connected element in each captured state, including noninteractive elements and open shadow descendants. One assignment per device. |
| Visible buttons | `python -B tools/inspection/patrol.py --scan buttons` | Candidate actions, including scrolled controls, disabled controls and uncertain occlusion. |
| Unclosed requirements | `python -B tools/inspection/patrol.py --scan demands` | Both business and quality. Use either group name to narrow the scan. |
| Generated test cases | `python -B tools/inspection/patrol.py --scan dynamic --batch-size 50` | [Source candidates](../demand/DYNAMIC.md), their parent owners and unresolved generation sites. Keep collection and execution evidence separate. |
| English migration | `python -B tools/inspection/patrol.py --scan language --batch-size 20` | Check each affected source, its consumers and references. Protect user records and signed evidence. |
| General patrol | `python -B tools/inspection/patrol.py --scan all` | Business, quality, buttons, repository ownership, dynamic cases and language. Add the element scan for full DOM coverage. |

## Hive self-patrol

Use the existing `hive-self-patrol` project. Run `scripts/node_agent.py` on the configured executor with its normal heartbeat options and `--patrol` or a local `patrol.enabled` file in the node work directory. The control plane and both nodes must share the node credential. Keep the model on loopback. Start Ollama with the model named in `scripts/patrol_worker.py` before starting the batch.

Run from the deployed checkout. Supply the operator token at the prompt. Use the HTTPS origin and trusted certificate for this deployment.

```text
python scripts/patrol_batch.py submit --url <origin> --cert <certificate>
python scripts/patrol_batch.py status --url <origin> --cert <certificate> --revision <commit>
python scripts/patrol_batch.py retry --url <origin> --cert <certificate> --ticket <ticket> --epoch <epoch>
```

Submit uses one stable message ID per revision and target. Status reconciles those IDs against separate tickets. Retry only a blocked edit after correcting the tool. A new scope or question requires another revision. Inspect the pinned targets in `scripts/patrol_targets.yaml` and the ordered role questions in `ai_new/modules/agent/nodes/data/patrol.yaml`.

Under the node work directory, inspect `patrol/<commit>/trace/<ticket>` for the exact model inputs and responses. Each checkout has its own Git directory. The local `review.git` repository holds feature branches and the shared candidate. Only distinct review index keys can be merged automatically. Stop on a conflicting source edit. Test the candidate independently before deciding whether to publish it.

## Batch dispatch

Operators can distinguish a queued Hive patrol from a branch ready for human review by checking the Hive state for 'awaiting_review', which requires both a feature commit and a candidate commit, neither of which grants permission to publish. A branch requires explicit human approval.

For a dynamic candidate or runtime iteration, use `--owner ID` with the full ID from the findings. Check the parent selector and its file hash. A runtime buffer may start empty and be populated before the assertion loop. Inspect each recorded write. A file and a wrapper can share a module name. Compare the exact source paths with the trusted loader before declaring any test missing.

Add `--batch-size 8` to a scan above except elements. Read the printed `dispatch.json`. Each eligible row belongs to one assignment. A generated roster proves no worker has read it. Send each new assignment once. Record actual handoffs separately. Check existing replies before retrying a batch.

Repeat with `--verify-scan` and the same size. Read `verification.json` even on failure. Unchanged batches retain their replies. Missing replies, invalid evidence and inventory gaps fail verification. A verified gap remains open. A rule can supply a fact for one target only when the question authorizes that rule and the source identity is present. Review its applicability for each row.
| API, architecture or implementation | [Assignment guide](README.md) | Scope the source, allowed changes and acceptance evidence before implementation. |

Business covers enabled requirements with missing answers or incomplete independent acceptance. Pass `--reviews FILE --authority PUBLIC_KEY_FILE` to both collection and verification when signed reviews are available. Count QA failures and outstanding acceptance separately because they overlap. Quality includes tests and gates discovered by the default QA rules. Discovery does not run their commands. Ask what should have failed but could pass.

The browser uses isolated synthetic responses. Inspect actual frames, component parts and clipping before asserting a visual defect. Measure against the painted control, distinguish a label from its icon group and report signed offsets in CSS pixels. A repeated element counts once per state. A hidden node still needs a reason. A DOM count cannot establish complete coverage of pixels, interaction sequences or production states.

## Repository ownership

Use `--owner PATH_OR_ID` before editing. Read the owning requirement, consumer and failure guidance.
Use `--scan ownership` after adding, moving or removing a file, test or gate. Tracked and new non-ignored
files count. Git administration and ignored local state are outside this source inventory.
Compare the exact missing and new IDs before proposing any change to an owner. Treat a removed check
as a potential loss of protection. Use `--verify-scan ownership` after review. Remaining discrepancies
still fail verification even with complete replies. Issue a separate implementation assignment for fixes.
Recollect after repair. Run `--scan demands` separately for answer and evidence gaps.

## File review

The [file collector](repository.py) is a separate inventory. It excludes its own output tree and records link metadata without following links. Some entries receive metadata only. Names and paths can still be sensitive. Keep runs local.

Dispatch each printed assignment once to a fresh worker using the message below. Each partition has a single writer. Run `python -B tools/inspection/repository.py --verify SNAPSHOT` after both reviews. Read the two review notes, check changed and missing rows in `review.csv`, then reconcile `additions.jsonl`. A normalized match may conceal header or whitespace differences. Record ownership, data retention and unresolved consumers before proposing a move. No review authorizes removal. The patrol.py lifecycle flags below apply only to patrol.py scans.

## Dispatch

1. Use the current run path only. Check coverage, exclusions, withdrawals and missing states. A failed collection is a gap. Never substitute an older directory. For a new domain, identify the source population and exclusion rule before commissioning a collector.
2. For each group or device with pending work, launch a fresh Subagent with `fork_turns="none"`. Send only `Execute <generated inspect.md path> in this repository.` Use one writer per reply file. If slots are busy, wait. When dispatch is unavailable, report the waiting assignments. Generation alone is not delegation.
3. Record the worker, snapshot, reply path and open issues. Only rows with `dispatch=true` are assigned. Verify existing replies before dispatch. Keep earlier snapshots intact. To withdraw a row use `patrol.py --retire ID --reason "reason"` with its work ID and notify its worker. Use `--reactivate ID` to restore it, then rescan.

## Verify

Repeat the original command with `--verify-scan` in place of `--scan`. Reconcile each object ID, snapshot, question set and evidence line. Report missing, extra, repeated and withdrawn IDs. Distinguish scripted checks from direct visual inspection. Explain the limits of the population, including unsupported surfaces. Look for a counterexample to each major conclusion.

For elements, open the verified run's `index.html`. Select a row to locate its reference box and text range in the original frame. Search by instance ID or literal label. Filter by device, state, outcome or evidence type. A snapshot is local. Never publish a report that contains private data.

Inspect `summary.md` in the verified run directory. A valid receipt confirms structure only. Route gaps for evidence and deviations for reproduction. Escalate a choice with concrete alternatives only when existing intent and authority cannot resolve it. Never sign acceptance, change the product or close a business requirement as part of patrol.

## Question sources

- [Design questions](../../docs/design-questions.yaml) preserves the English catalog and conditional interview. Select by domain and parent decision. Keep source links, question kinds and revision history.
- [Patrol questions](../../ai_new/modules/agent/todos/data/questions.yaml) provides prompts with evidence, independent review and escalation guidance. Use only relevant follow-ups. Recollect affected inventories after changes.
- [Requirement rules](../../docs/demand-question-bank.yaml) remains the source for applicability and stable IDs in existing business QA. Patrol prompts do not add mandatory business answers.

Historical and retired questions are retained for traceability. Record a reason when retiring a question. Runs are local to `tools/inspection/runs/`.
