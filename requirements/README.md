# Hive requirements

Start with the behavior you are changing. Each branch leads to the source that implements it.

| Branch | Find |
| --- | --- |
| [Product](product/README.md) | Runtime behavior by domain, parent and child. Open the linked YAML for the promise and actions. |
| [System](system/) | Platform capabilities, application modules, console assets, documentation, operations and patrol itself. |
| [Tests](tests/) | Suites and their individual cases, including acceptance, manual checks and drills. |
| [Gates](gates/) | Blocking rules, helper checks, workflows and the self-tests embedded in those files. |

## Before editing

From the checkout root, ask for the owner of a file or the exact requirement ID.

```sh
python -B tools/inspection/patrol.py --owner web-chat-reply
python -B tools/inspection/patrol.py --owner tools/inspection/ownership.py
python -B tools/inspection/patrol.py --owner gate:scripts/gate_demand_tests.py
python -B tools/inspection/patrol.py --owner "test:ai_new/modules/agent_test/private/test_gate_demand_tests.py::GateDemandTestsTest.test_bench_label_without_case_fails"
```

Read the promise and failure instructions. Follow the source and the relevant [questions](../docs/design-questions.yaml).
Name the counterexample, the expected observation and what remains unknown before changing behavior.

## When the source population changes

Run `python -B tools/inspection/patrol.py --scan ownership`. Follow the [patrol playbook](../tools/inspection/PATROL.md).
After reviewing the change, run `python -B tools/inspection/patrol.py --verify-scan ownership`.

A declaration owns itself. Use `id`, `what`, `how`, `expect` and `on_failure` in each suite or system YAML.
The ID follows the relative path. For example, [gates.wiring](gates/wiring.yaml) owns the gate and its inline self-test.
List each source once under `how`. For a check, give its `file`, exact `tests` selectors and/or `gate: true`.
A gate and its embedded tests share a file and retain distinct IDs. A product YAML already owns its runtime demand.
Change its parent there and regenerate the product links with `python -B tools/demand/hierarchy.py --write`.

A match establishes responsibility only. Use `--scan demands` for missing answers and evidence.
Inspect the [quality reviews](../tools/demand/quality/README.md) before relying on any extracted predicate.
