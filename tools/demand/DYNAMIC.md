# Dynamic cases

Use the supplementary collector from the checkout root with Python 3.13 and the usual quality adapter dependencies. The CLI parses source only. It never imports the selected test modules or runs a loader. To limit the report, pass repository-relative Python files.

```powershell
py -3.13 -B -m tools.demand.dynamic tools/demand/test_semantic_dispatch.py
py -3.13 -B -m tools.demand.dynamic scripts/verify_governance.py
py -3.13 -B -m tools.demand.dynamic
py -3.13 -B tools/inspection/patrol.py --scan dynamic --batch-size 50
py -3.13 -B -m unittest -v tools.demand.test_dynamic
```

The default population is `test*.py`, `*_test.py` and `verify_governance.py`, excluding Git metadata, bytecode caches, `.venv`, `node_modules` and `tools/inspection/runs`. JSON on stdout contains normalized UTF-8 source hashes in `files`, candidate rows, counts by family and gaps. Exit 1 retains valid siblings alongside gaps. Rerun the affected source paths after review. Exit 0 covers detected sites in scope only. Invalid CLI syntax exits 2.

## Interpreting evidence

The patrol attaches the parent selector's declared owner to each candidate. Missing parents and unresolved sites remain gaps. A local literal `setattr` on a test class with a named local method yields a `generated` candidate. Simple equality and membership guards filter literal loop values. Unresolved guards and matrices above 10,000 combinations require separate review.

* `parent` uses the existing quality selector. A candidate ID includes the parent, family, digest of the normalized label expression and row, and duplicate occurrence. Use `file`, `line` and `site` with the matching file digest to inspect original syntax. Candidate IDs do not add runnable selectors, quality reviews or ownership obligations.
* Compare IDs even when counts match. Replacing `shm` with another `tcp` in a transport table removes one ID and produces a new ID with `duplicate_occurrence: 2`. Empty recognized assertion tables produce a gap while sibling checks stay visible. Arbitrary loop inputs may be unevaluable.
* `runtime_iterations` lists ordinary assertion loops over initially empty lists with intervening `append`, `extend` or `insert` calls on the same name. Each observation records possible write lines, including local callbacks. A matching name may refer to a different binding or an uncalled helper. These observations require runtime review and contribute no static cases. Explicit `cases` tables still report a gap when empty or unresolved.
* For a local helper forwarding a governance label, the candidate includes the entire normalized invocation, including keyword arguments. A changed event under the same label changes its ID. `line` locates the invocation and `site` the forwarded check. Helper defaults and external fixtures still require review.
* `prior_returns` points to earlier direct returns and simple conditional return branches that can prevent reaching a site. It records source lines and, for a branch, its condition and truth value. This is a structural hint. It cannot establish that a given run skipped a check or account for every exit path.
* `subTest` covers standalone and table-driven unittest subtests. `table` covers ordinary assertion loops over recognized data and named `cases` loops. `governance` covers `sub(...)` in decorated cases, including simple local label forwarding. Supported shapes include direct list and tuple rows, dictionary keys and items, `enumerate`, direct generator yield sites and finite products. Values such as `OSError(...)` stay as expressions.
* A row can be unreachable. For example, an earlier exception can prevent a later yield. Mutations, filtering, nested scopes and repeated calls can invalidate apparent cardinality. Ordinary loops may be setup or retries. External inputs, unknown helpers, conditional products, framework hooks, arbitrary generated methods, inherited methods, embedded JavaScript and live recorder output require separate inspection. Some patterns are outside detection. A clean scan cannot establish completeness.
* Keep reports local. Expressions, loader diagnostics and runtime labels can contain sensitive data.

## Trusted runtime evidence

In a disposable interpreter with staged data and stub providers, call `collect_files(root, reviewed_paths, selectors)` for a reviewed list of unittest modules and the keys from `quality.discover(root)`. Importing a file can execute its top-level code. Never pass an unreviewed scan to this function. The file path disambiguates a test module from a wrapper with the same basename. Inspect `absent`, `extra` and `gaps` even when the counts agree. Compare hashes again after edits. Sources outside the supplied paths, such as a standalone load script, remain outside this comparison. Collection does not invoke test methods.

Use `collect_suite(suite, origin, loader.errors)` only inside an already reviewed unittest harness with a fresh loader. Imports, loader hooks and custom suite iteration can execute code. Record a source path and revision or digest in `origin`. The report lists runtime leaf IDs before execution and flags duplicates, empty suites and failed loads. Pass the same origin to `ObservedResult` when execution is separately authorized. Keep `testsRun`, `wasSuccessful()` and `events` together. A failing subtest need not emit a second parent failure event. Ordinary assertion rows do not emit subtest events.

The following isolated example uses a specific offline validator. Review changes to the fixture and its dependencies before repeating it.

```powershell
@'
import sys, unittest
from tools.demand import dynamic
sys.path.insert(0, "tools/demand")
from test_semantic_dispatch import DispatchTest
path = "tools/demand/test_semantic_dispatch.py"
report = dynamic.scan(".", [path])
origin = path + "@" + report["files"][path]
suite = unittest.TestSuite([DispatchTest("test_refusal")])
print(dynamic.collect_suite(suite, origin))
result = dynamic.ObservedResult(origin)
suite.run(result)
print(result.testsRun, result.wasSuccessful(), result.events)
'@ | py -3.13 -B -X utf8 -
```

At the reviewed revision, six source rows map to one collected method. Its execution emits six successful subtests and a parent success. A separate duplicate-quote assertion runs outside the subtest loop and has no individual callback. The counterexample in `DynamicTests.test_runtime_collection_and_results` builds one method with `setattr` and observes one success, one failure and one skip. Its aggregate fails. The scanner recognizes that local literal assignment and leaves unsupported generators open.

The conditional matrix in `scripts/verify_governance.py` under `g01` schedules `--case G03`, `--case G04` and `--prove` only in the `exclude` branch. Multiplying all eight modes by three commands would overcount. In `g03`, a workflow error can return immediately after the first check and bypass ten later candidates. No governance commands are required for this inspection.
