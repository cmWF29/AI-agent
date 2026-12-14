# Open decisions

> Describe the consequences of each option, including behavior by scenario, cost and difficulty of reversal. Leave recommendations and rankings out of this record.
> People make these decisions. This document gives them enough context to weigh the options without reading the code first.

---

## OD-001 Applying `assertion_freeze` to a dirty working tree

**Recorded context.** `gate_assertion_freeze` freezes assertions once written so subsequent implementation changes cannot move the assertions with them. Each freeze binds `commit + test blob + impl blob`. Under the **no commit / no push** constraint, all 1,379 test anchors were unfrozen (`未冻结`), leaving the gate permanently red.

| Option | Concurrency | Failure | Restart after outage | Multiple nodes | Cost | Difficulty of reversal |
|---|---|---|---|---|---|---|
| A. Keep the current rule, with dirty trees always failing | Unchanged | Unchanged | Unchanged | Unchanged | None. L0 can never pass, making failure an ordinary signal. | Low. Can change at any time. |
| B. Allow a local freeze using `sha256(assertion block) + file mtime + explicit --freeze-local`, then verify against the commit | Unchanged | Manipulating mtime can bypass the freeze, so review must catch forged records. | Unchanged | Unchanged | One day plus a CI check to require commit freezes to replace local freezes. | Low |
| C. Check only that assertions and implementations change in separate diffs, independent of commit identity | Unchanged | Catches changes in one batch. Later batches can still follow implementation changes. | Unchanged | Unchanged | Half a day. Splitting changes into two commits circumvents this weaker rule. | Medium. Withdrawing a weaker rule after release is difficult. |
| D. Exempt this round and record it in `ci-parity-exceptions.md` | Unchanged | Unchanged | Unchanged | Unchanged | None. This removes the gate's protection for the round. | Medium. Temporary exemptions can persist. |

---

## OD-002 Centralizing persistence declarations

**Recorded context.** The behavior inventory yielded `route=385 / event=3 / errcode=48 / idem=0 / field(contract)=1872 / facade=98`. It could not enumerate the physical schema of tables, columns and DDL. Calls to `store.write_*` are distributed across module `private/*.py` files without central declarations. `idem=0` also reflects a lack of central registration for idempotency key construction.

| Option | Concurrency | Failure | Restart after outage | Multiple nodes | Cost | Difficulty of reversal |
|---|---|---|---|---|---|---|
| A. Leave declarations distributed and have `gate_spec_conformance` report that persisted fields cannot be enumerated | Unchanged | Unchanged | Existing tests cover restarts. | No static checks for shared storage consistency. | None. `undeclared` covers only contracts. | Low |
| B. Require each module to declare tables, fields, types and idempotency keys in `data/schema.yaml`, with `store.write_*` referencing those entries | Declarations introduce no blocking between writes to different fields. | Undeclared writes fail checks, exposing writes on exception paths. | Fields can be checked after restart and declarations guide migrations. | A shared schema makes potential conflicts visible. | 43 modules × half a day, about three weeks. Maintain both sets of declarations during migration. | Medium. Once enforced, all historical write sites need declarations to pass. |
| C. Centralize only idempotency keys and leases or locks, addressing `idem=0` while leaving the rest of the schema in prose | Static checks for concurrency and idempotency. | Missing idempotency fails the gate. | Lease takeover can be verified. | Explicit mutual exclusion points. | About three days. Field drift remains unchecked. | Low |

---

## OD-003 Mutation inventory coverage

**Recorded context.** `gate_mutation_discrimination` supported a shadow tree and a baseline, mutation and rerun sequence. At the time of this decision, `docs/demand-mutants/` was empty, so CI marked the `mutation` job `skipped` and the primary check did no work. A full mutation run across 2,052 files and 152 test modules was estimated at 20–40 times the cost of the unit suite.

| Option | Concurrency | Failure | Restart after outage | Multiple nodes | Cost | Difficulty of reversal |
|---|---|---|---|---|---|---|
| A. Require at least one killed mutant per demand, targeting response fields, error codes, idempotency keys, locks or leases | One concurrency gate | One error path | One lease takeover | One lock | 201 demands × roughly one mutant × one module rerun, or several hours in CI. `--sample 5` limits cost. | Low. The inventory is editable. |
| B. Require one kill only for write demands and state machines, about 60 demands | As A | As A | As A | As A | One third of A. Read-only assertions can still go untested. | Low |
| C. Mutate at least three points per demand and enforce a mutation score | Finer coverage | Finer coverage | Finer coverage | Finer coverage | Three times A. CI may exceed 30 minutes. | Medium. Lowering a published CI threshold may be seen as a concession. |
| D. Keep `skipped` without an inventory | None | None | None | None | None. No check determines whether assertions kill mutants. | Medium. This implicitly accepts reusing anchors to meet counts. |

---

## OD-005 Do in-process capability routes count as external behavior?

**Recorded context.** The inventory found `undeclared_behavior=131（route 80 / event 3 / errcode 48）`. Three independent assessments agreed on only 26% of items (34 unanimous, 90 contested, 7 undecided). The same question accounted for disputes about 77 routes among the 90 contested items.

All three assessments confirmed two observations.

1. The routes appear in `api/data/capability-routes.yaml` and module `data/api.yaml` contracts. In-process code can invoke their handlers with `ctx.api.call(..., caller=None)`, and `_json_error` serializes exceptions.
2. The platform admission table omits them. `_registry._authorize` raises `no_effect_context` for `platform:http` calls, and `_server` rejects `internal=True` routes with `internal_route`. None of nine direct console calls targeted these routes.

| Option | Concurrency | Failure | Restart after outage | Multiple nodes | Cost | Difficulty of reversal |
|---|---|---|---|---|---|---|
| A. Require declarations for every contracted route | Unchanged. Declarations have no runtime effect. | Demand coverage extends to internal capability errors. | No additional semantics | Unchanged | Add 67–77 demand declarations and corresponding assertions, about two to three weeks. Many can never be exercised externally. | Medium. Removing registered declarations requires passing the ghost gate. |
| B. Exempt routes outside the `platform:http` admission table | Unchanged | Internal errors receive unit coverage only. | No additional semantics | Unchanged | About two days to record exemptions for 80 routes with evidence of HTTP inaccessibility. | Low |
| C. Require declarations for internal routes actually called by enabled demands, using a reverse lookup of `do.call` | Unchanged | Demand coverage includes errors on orchestrated paths. | Unchanged | Unchanged | About one week, including construction of a `do.call → route` reverse index. | Medium |

**A real request can challenge option A.** Send one HTTP request to a capability route and observe whether it returns `internal_route`, `no_effect_context` or 200. A refusal would contradict the claim that this route is externally visible. Option A would then demand an external assertion for behavior unavailable through that interface.

---

## OD-004 Raising private-layer coverage thresholds

**Recorded context.** ADR 0008 established a baseline with no agreed endpoint. `private_pure_globs` applies only to `_pure.py`. Thresholds were 86% for lines and 73% for branches, with measured coverage of 86.3% and 73.6%.

| Option | Concurrency | Failure | Restart after outage | Multiple nodes | Cost | Difficulty of reversal |
|---|---|---|---|---|---|---|
| A. Retain the baseline and allow increases only, without a fixed endpoint | Unchanged | Unchanged | Unchanged | Unchanged | None | Low |
| B. Increase by two percentage points per quarter until 95/85 | Unchanged | Unchanged | Unchanged | Unchanged | Add concurrency and exception branch tests every quarter. | Medium. Pausing a published schedule may appear to be a concession. |
| C. Move directly to 100/100 | Unchanged | Unchanged | Unchanged | Unchanged | High. Pressure to test implementation details solely for coverage conflicts with the public-API-only rule. | High. Difficult to relax. |
