# Requirement tools

[Hive](../../README.md) · [Requirement format](../../docs/demand-yaml.md) · [Question bank](../../docs/demand-question-bank.yaml) · [Patrol](../inspection/PATROL.md)

Run commands from the checkout root. Use `--help` for the options accepted by each entry point. Where supported, `--root` selects the checkout and `--ai-root` selects the external workspace, which defaults to the checkout's parent.

| Task | Start here |
| --- | --- |
| Find the relevant questions and code | [Questions](demand_questions.py), [scope](code_scope.py), [input packet](input_packet.py) |
| Understand requirement groups | [Hierarchy](hierarchy.py), [templates](templates/README.md) |
| Inspect tests and gates | [Quality inventory](quality.py), [quality tasks](../inspection/quality_packets.py) |
| Prepare a new batch | [Generate the queue](fresh_queue.py), [make a plan](make_batches.py), [export gaps](b_export_gaps.py) |
| Review one answer | [Validate the draft](validate_req_draft.py), [check evidence](verify_spec_out.py), [record the verdict](semantic_verdict.py) |
| Apply reviewed updates | [Guarded writeback](write_back_safe.py), [verify the result](verify_req_writeback.py) |

## Check the tools in isolation

```sh
python tools/demand/demand_questions.py --selftest
python tools/demand/code_scope.py --selftest
python tools/demand/write_back_spec.py --selftest
python tools/demand/split_demand_yaml.py --selftest
python tools/demand/merge_spec.py --selftest
python tools/demand/clarify_counts.py --selftest
```

The [QA checker](../../scripts/gate_demand_qa.py) can inspect the requirement body or external clarification and implementation records. Check the input directory and the actual question set before interpreting a result. Keep unresolved answers open. When a failure reveals a missing question, update the relevant bank and rerun the affected review.
