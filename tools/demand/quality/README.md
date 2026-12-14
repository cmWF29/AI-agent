# Quality demands

## Find and review a record

From the Hive repository root in PowerShell, inspect either [the orphan bench label test](test-bench-label.yaml) or [the demand-to-test mapping gate](gate-demand-tests.yaml).

```powershell
$env:PYTHONUTF8 = '1'
$gate = 'scripts/gate_demand_qa.py'
$id = 'gate:scripts/gate_demand_tests.py'
py -3.13 -B $gate --quality --list --limit 10000 | Select-String 'bench|gate_demand_tests'
py -3.13 -B $gate --quality --explain $id
py -3.13 -B $gate --quality --only $id
py -3.13 -B $gate --quality | Select-Object -First 15 -Wait
py -3.13 -B $gate
```

The default gate audits business and quality records together. Use `--dem-dir ai_new/modules/agent_common/demand_engine/data/demands` for the business baseline. Existing `--only` and `--explain` use business IDs unless paired with `--quality`. Clarification and implementation checks retain their original inputs.

`--list` and `--explain` are navigation. Only an audit gives a pass or failure. Exit 0 means closed, 1 means gaps or broken discovery links, and 2 signals invalid invocation or missing gate inputs. A single-record audit still reports inventory errors. The ordinary audit prints every PARTIAL, UNSPEC and DEFINITION line even at `--limit 0`. The first counts include all selected records. Definition gaps count records and are independent of question counts.

1. Inspect the source file, symbol and actual assertions. Use the original reason from a verifiable source. Check the expected behavior and the fix for a failure with the owner where necessary.
2. Write one UTF-8 YAML file in this directory for that ID. Use the live `record.source.sha256` as `sha256` only after reading the current source. Supply `reason`, `reason_by` (a `quote:path::verbatim text` anchor), `check`, and `on_failure`. Add `related` IDs for concrete dependencies. Helpers need an executable consumer. A source edit, deleted link or duplicate review requires reconciliation.
3. Use the questions and exclusions in `--explain`. Write each answer under `answers` with a specific `value` and resolvable `verified_by`. If only part is known, name the remainder in `gap`. Leave an unknown question unanswered. Use `na` and `by` only when the demand body explicitly excludes the question and the exact text is present. Both examples intentionally retain open questions.
4. Rerun the single-record audit and the default gate. A disappearing source with a surviving declaration or review is an error. Removing an unreferenced source removes its derived record. This inventory compares live links and has no historical deletion ledger.

## What is measured

The adapter parses Python source in the working tree, including new files, outside Git metadata, bytecode caches, `.venv` and `node_modules`. It discovers test function and class-method definitions, embedded selftest functions, static scenario functions and literal OK labels, decorated governance cases, named check calls, and test or verification script entry points without finer selectors. Gate identities include registry entries and `gate_*.py` files. Registration is checked within the registry's scripts scope. Helper and report categories remain visible. The scanner checks registry and case links, including the existence of referenced demand filenames. The separate mapping gate checks live demand IDs and bench semantics.

The derived description and first predicate are navigation aids. An empty predicate can reflect delegated assertions. No human answer is generated. `evaluate_demand` applies the normal question bank and pairing rules. These quality definitions describe checks, without inferred Hive calls, views or product writes. The audit does not infer the behavior of the product under test, measure executed coverage, expand runtime-generated tests or parameter combinations, or verify the truth of prose. The source hash covers the selected definition including decorators, the label call for a label, or the whole file for a script or gate, normalized to LF. Other fixture or dependency changes require separate review.

## Check computed answers

Read `record.answers` in `--quality --explain ID`. A fact marked `origin: computed` is regenerated in memory by [quality_facts.py](../quality_facts.py). It cannot replace a supplied answer, an explicit gap or the rationale for a check. Never paste a computed answer into a review. To contest one, document the counterexample and unresolved question in the review. An existing review takes precedence.

* `Q.life.owner` requires the exact test selector or gate and its source file to have the same unique owner. The module receives the failure. A separate registry role is reported only when present. This does not identify a person.
* `Q.bound.input` describes the two arguments to the unittest adapter and the method signature. The method digest must match a plain synchronous method with only `self`, and the command, file, selector and parser must match the reviewed interface. This says nothing about whether a fixture can start, which payloads it sends or which cases passed.

Changes to either question version invalidate its rule. After a parser change, test valid and invalid arguments before revisiting the parser digest. Renew affected assignments whenever evidence or rules change. The [supplementary case inventory](../DYNAMIC.md) reports static candidates, collected methods and observed subtests separately.

## Run a selected check

Discovery parses sources without running them. Review the source and its prerequisites before invoking anything. For a selected record, resolve `source.cwd` relative to the repository, then pass the individual `source.python_args` arguments to `py -3.13 -B`. The unittest adapter adds the test module directory for sibling imports and keeps the repository root on the import path. A local example is

```powershell
py -3.13 -B -m tools.demand.quality ai_new/modules/agent_test/private/test_gate_demand_tests.py GateDemandTestsTest.test_bench_label_without_case_fails
```

Confirm the runner selected the expected test and inspect the assertions. Script and scenario selectors may run an entire script or group. Pytest-style functions need pytest. Some gates need prepared artifacts or concrete revisions in place of registry placeholders. Browser, API and deployment-facing checks may require services, credentials or isolated environments. Never run a whole inventory to inspect its definitions. Discovery establishes neither runtime availability nor passing results.
