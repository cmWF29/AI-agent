# Requirement YAML format

Keep each requirement in one file. A reader should be able to find the behavior, the meaning of each term, the calls that implement it, the response to failure, the remaining questions and the assertions together. Separate sections let people and tools read the same record. Maintaining a description and an implementation in separate files lets the explanation drift away from the behavior.

Consult the [architecture contract §5](ARCHITECTURE.md) for the executable language and [requirement semantics](demand-semantics.md) for the design behind the annotations. The annotated format in §§1–6 is a design proposal. To edit a live record, compare [llm-chat.yaml](../ai_new/modules/agent_common/demand_engine/data/demands/llm-chat.yaml) with [the schema adapter](../ai_new/modules/agent_common/demand_engine/private/_schema.py).

## 1. Reading order

```text
id → title → description → means → trigger → do (annotated steps) → outcomes → gaps → expect
```

The first seven sections should give a new reader enough information to take over. Read `gaps` for unresolved decisions. Tests and gates consume `expect`, which a human reader may skip. If a missing section forces readers to reconstruct the meaning from Python, the record has failed its purpose.

## 2. Fields

This English rendering shows the proposed flat template. The placeholders illustrate content. See §4 for the runtime layout.

```yaml
id: <kebab-id>
title: <one sentence describing the work>  # One segment per do step
description: <two or three sentences explaining the need without repeating the title>

means:                                    # Define every predicate and count
  <term>: "<evaluable condition> (source config:<key> / fn:<module>.<function>)"

trigger:                                  # What initiates the work
  on: [<event>]                           # Use [] when no event applies
  view: <view key | none>
  timer: <interval | none>
  callable: true
  reality: <whether it runs autonomously and who reads the switch>

do:                                       # Purpose, destination and failure per step
- call: <route>
  as: <variable>
  why: <plain-language purpose of this step>
  reads: <config:/fn:>                    # Inputs to the decision
  writes: <file:/route:>                  # What changes, or none for a read
  on_fail: <what happens on failure, consistent with required or optional>
  required: true                          # Or optional: true

outcomes:
  done: <observable evidence of the final state>
  fail:
    <error code>: <trigger → scope of impact → responsible party>
  partial: <what counts as partial success, or record the decision in gaps>

gaps:                                     # State unresolved issues explicitly
- "<question> — <current state> → <decision owner>"

expect:                                   # Machine assertions
  ...
```

## 3. Rules for the annotated format

1. Give `title` as many segments as `do` has steps. Four promised actions backed by three steps mislead the reader.
2. Define every judgment in `means`, including cold, hot, valid, expired, duplicate, complete and exceptional. Trace every quantity in the expression to `reads`.
3. Supply `on_fail` for every step. Saying failure is unlikely gives the reader no recovery behavior.
4. Use only codes the actual routes return in `outcomes.fail`. Identify the violated condition or the failed operation for each code.
5. A nonempty `gaps` makes pending decisions visible. Do not leave it empty while decisions remain open.
6. A read-only requirement may omit `writes`. It still needs `means` and `on_fail`.

## 4. Engine compatibility

Current split records use `what.claim` and `what.promise` for meaning and `how.do`, `how.expect`, `how.view` and `how.route` for execution and verification. `flatten()` maps these to the flat `description`, `expect.promise`, `do`, `expect` (`given`, `calls`, `payload`), `view` and `route` fields. It also accepts legacy flat records. Keep actual `on` and `callable` declarations at the root. The illustrative `trigger` block cannot activate a requirement.

`means`, `trigger`, `outcomes`, `gaps` and the step fields `why`, `reads`, `writes` and `on_fail` are annotations. The [interpreter](../ai_new/modules/agent_common/demand_engine/private/_lang.py) dispatches statements by `call`, `send`, `when`, `foreach` and `append`. Unrecognized annotation keys do not change execution. Preserve the actual `required` and `optional` flags when documenting failures.

Even within one file, an annotation can fall behind its implementation. The proposed gates compare annotations with `do`, route contracts and configuration keys.

## 5. Proposed checks for `gate_demand_semantics.py`

The following rules describe planned checks. This script is absent from the current repository.

| Rule | Failure condition or requirement | How to check |
| --- | --- | --- |
| **Y1 Structure** | Require all seven core sections and equal counts of `title` segments and `do` steps. | Parse and count. |
| **Y2 Terms** | Define every predicate from `do` and `description` in `means` and use each defined term in the body. | Compare vocabularies. |
| **Y3 Traceability** | Trace each key or field in `means` to a `reads` or `config:` reference in the same requirement. | Match strings and look up the configuration tree. |
| **Y4 Destinations** | Each step with a side effect needs a resolvable `writes` path. | Parse the path. |
| **Y5 Failure pairs** | Every `call` needs `on_fail`. The codes in `outcomes.fail` must be a subset of those declared by the routes. | Enumerate the route contracts. |
| **Y6 Banned terms** | Any banned term anywhere in the file fails. | Match the vocabulary. |
| **Y7 Unused switches** | Code must read each `enabled`-style switch claimed by `trigger.note`. | Match configuration keys to code references. |
| **Y8 Open decisions** | Record `open` issues in `gaps`, including missing criteria and undecided partial success. | Reconcile against the clarification record. |
| **Y9 Falsifiable assertions** | Support `expect.promise` with an outcome in `outcomes.done` or `fail`. | Align the statements. |

Prioritize Y5 because it exposes omitted failure handling. Y3 comes next because it catches criteria built on nonexistent quantities. Y7 uses the proposed name `trigger.note` while the §2 template calls its explanatory field `trigger.reality`.

## 6. Migration plan

The original plan covered 204 requirements with a single script. Avoid editing each one by hand.

1. Generate a skeleton from `do` and the route contracts. Split `title`, derive each `why` from the route docstring, get `reads` and `writes` from capability contracts and populate `outcomes.fail` from enumerated error codes.
2. Extract candidate predicates from `description` and create empty `means` entries marked `# TODO criterion`. Leave the actual judgments and criteria to their owners. Move unresolved ones into `gaps`.
3. Write back the batch and run the gates. Expect most failures in `means` and `on_fail`, where people must make decisions.

The migration succeeds when each of the 204 records makes its omissions visible.

## 7. Version 2 answer contract and the `answers` block

Keep the readable semantics in `means`, the step annotations `why`, `reads`, `writes`, `on_fail` and `outcomes`. Give each answer an auditable index entry in `answers` so the gate can find it.

The following separate examples show the historical v2 alternatives. They illustrate the old decisions and are unsuitable as current evidence.

```yaml
answers:
  Q.put.encoding: "utf-8"             # Bare value, formerly reported as BARE
```

```yaml
answers:
  Q.put.encoding:
    value: "utf-8"
    verified_by: "expect:1"           # Passed under v2, now unspecified
  Q.bound.input:
    na: "The only parameter is path, so no default applies."
    by: "All fields in do[0].with are required and there is no branch."
```

The English `by` text translates the intended reasoning for illustration only. Copy the actual source fragment when writing a real `by`.

V2 recognized three outcomes.

1. `value` plus `verified_by` supplied an answer backed by an assertion.
2. `na` plus `by` supplied a reason and a criterion for inapplicability. No test anchor was required for `na` because it described something outside the requirement.
3. Empty values, bare values, `na` without `by` and all other invalid forms failed.

The original resolver checked `expect:<n>` against the requirement's one-based expectation groups and `test:<filename>::<function>` against a real case in `ai_new/modules/agent_test/private/`. An unresolved reference failed. Each applicable question needs an assertion. If none can address it, review the question or the missing test.

**Current behavior.** Follow [Design philosophy §8.5](DESIGN-PHILOSOPHY.md) and the local [QA gate](../scripts/gate_demand_qa.py). It distinguishes `answered`, `partial`, `na` and `unspecified`. A concrete answer with a resolvable anchor but an outstanding `gap` remains `partial`. Empty or `unknown` values, unresolved references and a lone `expect:1` remain `unspecified`. The gate also recognizes `state:<path>::<symbol>` and `quote:<path>::<literal fragment>`. For `na`, supply the reason and a verbatim `by` fragment from the requirement body as the gate renders it, excluding `answers` and `gaps`. A resolved reference alone cannot establish independent acceptance.

## 8. Domain tags in `layer`

Keep questions atomic. A layer tag helps decide which requirements must answer a question.

- Tag a question with `layer: [common]`, `[backend]`, `[frontend]` or several layers.
- A requirement may declare `layer: [backend]` explicitly. Otherwise infer `frontend` from a view and `backend` from called routes. Every requirement includes `common`.

The two layer sets must overlap. The current gate also checks status, `applies_to` and follow-up conditions in the [question bank](demand-question-bank.yaml).

The original sample had 74 questions (29 common, 37 backend and 8 frontend). Across 204 requirements, it produced 7,395 required answers (4,718 common, 2,437 backend and 240 frontend). With 30 view-only requirements and many mixed ones, layering cut the total by only about 1%. Its immediate benefit was to avoid asking backend questions of a view that had no backend behavior. A larger frontend bank would save more work on backend-only requirements.
