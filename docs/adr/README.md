# Architecture decisions

[Hive map](../../README.md) · [Design intent](../DESIGN-PHILOSOPHY.md) · [Implementation boundaries](../ARCHITECTURE.md)

| Record | Decision | Status |
| --- | --- | --- |
| [0001](0001-declarative-yaml-over-code-registration.md) | Express business behavior in declarative YAML | Adopted |
| [0002](0002-runtime-python-floor.md) | Align runtime, developer and CI Python versions | Adopted |
| [0003](0003-windows-service-supervision.md) | Supervise a single Windows instance and separate logs and data | Adopted |
| [0004](0004-cross-node-drill.md) | Exercise two nodes and authenticate the node channel | Adopted |
| [0005](0005-console-defect-fixes.md) | Define acceptance for four console defects | Adopted |
| [0006](0006-drill-findings.md) | Record five implementation decisions from deployment drills | Adopted |
| [0007](0007-time-semantics.md) | Distinguish instants, numeric axes and counters | Adopted |
| [0008](0008-coverage-private-layer-threshold-proposal.md) | Measure aggregate coverage of private pure functions | Baseline adopted |

See [coverage configuration](../../scripts/coverage.json) for the thresholds actually enforced. A proposal's status and a live threshold answer different questions.

Record an expensive or irreversible choice in `NNNN-short-title.md`. Include status, constraints, an actionable decision, costs and benefits, and rejected alternatives with reasons. Preserve published identifiers and titles. Mark a superseded record with its successor. The time record was renumbered to 0007 on 2026-12-13 to resolve a collision with 0001.

Keep local reversible choices with the change and implementation detail in [system design](../design/README.md). A direction without a decision belongs in [planning](../ROADMAP.md).
