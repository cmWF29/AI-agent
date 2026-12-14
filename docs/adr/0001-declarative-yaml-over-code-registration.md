# ADR 0001 — Express business behavior in declarative YAML

**Adopted** in December 2026. Reviewed on 2026-12-12, when the team recorded the consequences.

**Scope** covers `ai_new/modules/agent_common/demand_engine/` and all `data/demands/*.yaml` files.

## Context

A business operation such as saving a cloud profile used to require a Python function, a `ctx.api.register(...)` call, documentation and a test. If someone updated only three of the four, checks could still pass.

People relied on memory and comments to explain what each requirement promised. No tool could check those promises one by one. Some documented behavior was missing from the implementation. Other behavior exceeded the documented scope, with nobody responsible for authorizing it.

## Decision

Each requirement has a YAML file, an implementation and an acceptance case.

- In YAML, `what` states the external commitment through `claim`, `promise`, `observable`, `forbidden`, `inputs`, `errors` and `nfr`. The execution plan in `how` includes the `do` statement tree, `io`, `errors` and `storage`.
- The engine loads the YAML and interprets `how.do`. Each service call names its target in the tree's `call` field.
- Declare writes in `effects` and persist them through `runtime.apply`.
- Within the engine, reserve handwritten `ctx.api.register` calls for engine operations such as `run`, `batch`, `list` and `manifest`. Business operations no longer need individual route registrations there.

See the [architecture contract](../ARCHITECTURE.md) for module capability registration, one-way `send` statements and the storage routes that carry out writes.

## Why code alone cannot establish intent

You can run and debug `if not company: return err("bad_company")`. It proves the implementation checks the value. Is a required `company` field part of the public promise? Comparing intent with behavior requires an independent statement of intent.

The extra file buys three things.

1. A gate can ask each question in the bank and mark a gap as `unspecified`.
2. A reader can trace service dependencies statically from the `call` names in `how.do` without reconstructing the implementation.
3. A retirement record lets the loader skip the requirement during execution without leaving a dangling route.

## Observed consequences

In the review run, 185 of 199 active requirements cleared the clarification gate on the first pass. The remaining 14 accounted for all 58 unanswered questions. Defining four categories of shared commitments once and using `inherit: [platform-contract]` reduced gaps in those categories from 424 to 10. See the [metrics snapshot](../metrics.json) for later counts.

Drift ran in both directions. A documented promise could lack an implementation (`missing`), and an implementation could do something the requirement omitted (`undeclared`). Two independent gates were necessary. `--clarify` checks for gaps in the requirement and `--impl` checks for drift.

The incentive to turn `unspecified` into `na` just to pass required four distinct states, `answered`, `partial`, `na` and `unspecified`. Each `na` must record `by`. See the [design philosophy](../DESIGN-PHILOSOPHY.md) for the reasoning behind applicability decisions.

A one-sentence profile save took 3 KB of YAML. Put shared commitments in the platform requirement `platform-contract` and use `inherit`. Do not duplicate them in each requirement.

## Rejected alternatives

| Alternative | Reason |
| --- | --- |
| Code registry with docstrings | Docstrings receive no systematic question-by-question review, so gaps remain invisible. |
| Metadata-driven YAML without an implementation | The behavior already exceeded what configuration could express. A template engine would have to take over the logic. |
| Generate code from YAML | Mixing generated and handwritten code obscures where to make a change. The generator becomes a second source of truth to maintain. |
