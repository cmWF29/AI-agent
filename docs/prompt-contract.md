# Prompt contract

Everything a model reads must help it make a decision. Empty claims consume tokens, make unsupported conclusions look credible and hide unfinished work.

**What would make this claim false?** If no possible result could contradict it, the claim conveys nothing. Remove it. A bare `expect:1`, an empty `state`, a generic success message and `assertIsNotNone(x)` can all leave the behavior under review completely untested. See [Design philosophy §§7.5–8.5](DESIGN-PHILOSOPHY.md).

## 1. Input channels and their contracts

| # | Channel | Writer | Required content | Implementation and earlier observations |
| --- | --- | --- | --- | --- |
| 1 | System section | Framework | Freeze the entire section. Business code may change no line. Changes require an ADR and a version number. | The original review recorded the section as frozen and cited `docs/architecture/prompt-layers.md`. That path is absent from this checkout. Consult the [architecture contract](ARCHITECTURE.md) for current boundaries. |
| 2 | Task input (requirement `what`) | Requirement YAML | Say what to do, how to recognize completion and what would count as failure. Exclude implementation details and hashes. | `what` contains `claim` and `promise`. The earlier review still counted 7,305 free-text answers. |
| 3 | Tool results and gate failures | Individual gates | Supply `rule`, `where` (`file:line:col` and entity), `expected`, `actual` (structured differences), `fix`, `forbidden_fix` and `why`. | `gate_inventory` uses structured diagnostics. `gate_deadcode` uses the shared [four-part format](gate-messages.md). Migration of older gates remains incomplete. |
| 4 | Runtime error codes | Module implementation | Require an actionable `hint=` before registration. Keep `code` stable even when the wording changes. | `gate_prompt_semantics.py` limits regressions against a baseline. Full enforcement remains outstanding. |
| 5 | Compressed history | Compressor role | Preserve decisions, rejected alternatives, open questions and evidence locations. Remove only repetition and pleasantries, and shorten long evidence as in §5. | The compressor role exists. A template keyword check cannot establish that each summary retains rejected alternatives. |
| 6 | Retrieved material and documentation | Retriever | Attach `file:line` or a stable ID to each citation. Discard unsourced conclusions. | Repository documents often include line references. External retrieval lacks universal enforcement. |

## 2. Falsifiability across all channels

Every assertion entering the context must answer both questions.

1. **What would make it false?** Describe a counterexample.
2. **Which decision would change?** Delete anything that affects no decision.

The first question catches `expect:1`, an empty `state`, a bare HTTP 200 or success claim, and `assertIsNotNone` when the wrong business result could still satisfy the assertion. The second catches duplicate summaries, irrelevant history and error counts with no remedy.

## 3. Six parts of a gate failure

[diagnostics.py](../scripts/lib/diagnostics.py) groups `expected` and `actual` as one comparison. Its `Diagnostic` constructor takes seven fields. The renderer prints `forbidden_fix` as `forbidden`. This English template illustrates the output.

```text
✗ [RULE-01] RULE-01 <what the rule protects and how>
  rule      : RULE-01 <what the rule protects and how>
  where     : file:line:col <requirement ID, step, route or field>
  expected  : <structured set of expected members>
  actual    : <named missing and unexpected members with counts>
  fix       : <smallest actionable command or patch>
  forbidden : <changing hashes, weakening checks, deleting assertions,
               skipping checks or editing only the signature file>
  why       : <consequence of leaving the failure unresolved>
```

Local runs and CI use the same message. With `GITHUB_ACTIONS=true` the same diagnostic also produces an annotation of the form `::error file=…,line=…,col=…,title=RULE::…`.

## 4. Error codes

- Callers branch on the stable `code`, for example `no_route` or `platform_caller_unregistered`.
- Every `hint` must name the next step, such as which file to edit, where to register an item or which command to run.
- A missing hint violates the contract. A generic instruction to check the parameters also counts as missing. The current scanner checks for a `hint` keyword on calls with a literal `code`. Review the wording independently.

## 5. Compressed summaries

Compression may remove duplicates, remove pleasantries and replace long evidence with its location and conclusion. Retain all of the following.

- Decisions and their reasons, so the next turn can continue the work.
- Rejected alternatives, so the next turn avoids repeating failed approaches.
- Open questions and blockers.
- The evidence location for every conclusion (`file:line` or a requirement ID), so another reader can verify it.

## 6. A check for every input

**Which decision does this information change?**

Delete material that cannot answer the question. Apply the same test to this document. Keep items that change how someone writes a prompt, identify a failure or save tokens. Omit slogans, declarations and repeated principles.

## 7. Automated checks

The [L0 registry](../scripts/lib/layers/l0_static.py) and [CI workflow](../.github/workflows/ci.yml) show which checks run. The earlier proposal included sampled mutation testing in L0. The current workflow runs that sample separately in CI.

| Gate | What it checks | Integration |
| --- | --- | --- |
| `scripts/gate_prompt_semantics.py` | Missing hints, empty or numeric-only `what`, hash-only output without a fix, compression templates missing the markers for decisions or rejected options (see [PS-04](../scripts/gate_prompt_semantics.py) for exact tokens) | L0 + CI |
| `scripts/gate_demand_assertion.py` | Assertions that can pass for every outcome | L0 + CI |
| `scripts/gate_mutation_discrimination.py` | Whether assertions detect mutants, the main test of their ability to discriminate | CI, `--sample 5` |
| `scripts/gate_spec_conformance.py` | Differences in both directions between code and requirements (`ghost` / `undeclared`) | L0 + CI |
| `scripts/gate_change_coupling.py` | Changes to behavior and YAML must travel together. Editing only the assertion is insufficient. | L0 + CI |
| `scripts/gate_evidence_change.py` | INV-02 flags hash or count changes without substantive changes. | L0 + CI |
| `scripts/gate_assertion_freeze.py` | Frozen assertions must stay fixed while the implementation changes. | L0 + CI |
| `scripts/gate_assertion_diversity.py` | The distribution of assertion forms can reveal fragmentation used to inflate counts. | L0 + CI |

## 8. Token cost in the original comparison

The earlier comparison estimated an extra 60–90 tokens per failure when moving from a one-line hash or count to a six-part diagnostic. It tracked the extra turns needed to find a repair.

| Format | Tokens per failure | Extra turns | Total cost |
| --- | ---: | --- | --- |
| Earlier output (`sig=a computed=b` / `matches 3`) | ~10 | 3–5 to read files and infer a fix | High, with a risk of editing the wrong place |
| Structured diagnostic with named differences | ~80 | 0–1 to follow `fix` directly | Low |

In that comparison the longer diagnostic saved tokens overall by making a single repair turn possible. Trim repeated statistics that offer no remedy and keep the actionable fix.
