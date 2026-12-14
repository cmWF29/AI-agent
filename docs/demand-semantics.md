# Requirement semantics and boundaries

How can a requirement make sense to a reader and support mechanical checks? This design applies to `demand_engine/data/demands/*.yaml` and describes a proposed clarification stage in `qa/*.yaml`. See [Design philosophy §§1–8.5](DESIGN-PHILOSOPHY.md) for the principles, the [architecture contract §5](ARCHITECTURE.md) for execution and the [requirement format](demand-yaml.md) for current fields and answer checks.

## 1. What the original call lists left out

A typical record in the original review contained `id`, `title`, three `call` steps in `do`, the expected call order and payloads in `expect`, and one prose `promise`. Configuration held the threshold for cold data, `_policy.py` held the predicate, routes held the failure codes and a lock held the idempotency key.

Consider this translated example of an archive operation. Scan for cold candidates, compress and archive them, register the index and summarize observations. Understanding those four actions took at least four Python files. The requirement had become an index into the code. The requirement should define the behavior that the code implements.

In that 204-requirement sample, `required` appeared 16 times, `optional` five times and `when` twice. No requirement declared an exception path. In 89 records `description` repeated `title`, and 138 had an empty `expect.given.input`. Readers could see who called whom but could rarely find the decision or what happened when it failed.

The design goal is to put the meaning in YAML. A call is one way to implement that meaning.

## 2. Meaning comes from use

A term acquires meaning through the way people use it in a particular practice. Three consequences follow for requirement authors.

**Give every noun an operational meaning.** Cold data is just a label until the record identifies the quantities, thresholds and comparisons. Readers will supply their own interpretations if nothing can violate the definition. Better phrasing alone cannot resolve that ambiguity.

**Make the rule evaluable.** An instruction to consult configuration leaves the next reader to interpret it. Write an expression that yields true or false for concrete values so a change of person, model or time does not silently change the rule.

**Make the result reproducible.** Someone else must be able to recompute it. Give each criterion a positive and a negative example. That pair lets other readers test an interpretation that would otherwise exist only in the author's head.

### 2.1 Family resemblance across categories

A session, a trace and an artifact can all be cold at different thresholds. Their rules share a structure involving duration, size, grace periods and exclusions. Specify the criterion for each category separately. A global definition would hide the differences as surely as an average across six categories.

The [default configuration](../ai_new/modules/agent_common/config/data/config.default.yaml) provides six sets of thresholds under `archive.categories.<category>`. Show readers how that family of criteria works for each category. A generic instruction to follow configuration omits the distinction.

## 3. What and How describe one decision

| Aspect | Question | Consequence of omission |
| --- | --- | --- |
| **What** | Which quantities, thresholds, inclusive or exclusive bounds and AND/OR combinations decide the result? | Without a criterion, any implementation can claim success. |
| **How** | Where do the quantities come from and where does the action take effect? | A criterion with unavailable inputs cannot produce a verdict. |

Every quantity used by What must exist in a reference under How. Every quantity How obtains for that decision must participate in the expression under What. This link prevents a rule from pointing to nothing and a mechanism from collecting values with no defined purpose.

- **W→H.** List each quantity from What in `ground` under How for the same object. If a quantity has no source, revise the criterion.
- **Respect the dependency.** While What is `open` or `vague`, How, Normal and Exception for the same object cannot be `grounded`. Resolve What first. A detailed account of which keys are read and which files are written can conceal an unanswered question about intent.

## 4. Normal and Exception cover both outcomes of `do`

Once an action runs, it can succeed or fail. Describe both outcomes for the same How.

- **Normal** specifies the observable postcondition that proves success.
- **Exception** identifies the step that can break, the returned code, the fate of any partial writes and who performs compensation.

Pair the two so each can challenge the other. Trace every exception code to a violated What criterion or a failed How mechanism. For every Normal assertion, supply an Exception example that would falsify it. When authors cannot describe an exception, check whether they considered failure at all. The original 204 records had zero declared exception paths.

## 5. The three boundaries a design must draw

1. **Decidable behavior.** Write an expression and assign it to `code` or `config`.
2. **Human choices.** Mark a product or user decision `open`, set `by: product|user` and identify whose decision is pending. This is a legitimate boundary.
3. **Unsupported behavior.** State the condition for rejection and the returned code.

Explicitly mark what remains unresolved. Silence can look like implemented support at the next handoff.

## 6. Formal criteria for an unanswered question

The proposed checks over `qa/<demand-id>.yaml` measure formal completeness. They cannot establish semantic correctness. The counterexamples below are English illustrations.

| Rule | Check | Counterexample |
| --- | --- | --- |
| **E1 Empty** | After removing banned terms, `rule` must retain a quantity, threshold or enumeration that can be evaluated. | Decide reasonably according to configuration. |
| **E2 Missing source** | `ground` must be nonempty. Resolve each `config:`, `fn:`, `route:` and `file:` reference. | It exists in the system. |
| **E3 Missing evidence** | Provide at least one pair in `check` with both true and false outcomes. | All three examples give true. |
| **E4 Missing owner** | `status: grounded` requires a nonempty `by`. | A criterion nobody owns. |
| **E5 Premature grounding** | If What is ungrounded, How, Normal and Exception for the object must remain ungrounded. | Empty What with a complete How. |
| **E6 Broken pair** | Normal and Exception for the same verb must both be `grounded` or both `open`. | Only the success path is present. |
| **E7 Circular evidence** | Reject cycles whose `ground` consists only of `q:` references. | A cites B and B cites A. |
| **E8 Count** | The actual slot count must equal `4 × noun count + 4 × verb count + 5`. | An object was never questioned. |
| **E9 Incomplete resolution** | Follow `next` to depth ≤ 3. A record marked complete may contain no `open` or `vague` entries. | A record marked complete with an open issue. |
| **E10 Banned wording** | Fail on any term in the list below. | A banned phrase standing in for an answer. |

The following English examples illustrate the proposed vocabulary. Match the actual wording in each source language. Treat a hit as an empty answer and rewrite it.

`reasonable`, `appropriate`, `necessary`, `relevant`, `in general`, `usually`, `where possible`, `take care of`, `fallback`, `the system will`, `by the layer above`, `by the caller`, `handled`, `several`, `some`, `and so on`.

A structural check cannot decide whether `rule` is sound, whether the `expect` in each `check` will occur or whether the right party owns the threshold. Run the checks and have a person or designated role review them. A model score alone leaves the verdict unverifiable.

## 7. Proposed gate placement

- Validate the intermediate `qa/*.yaml` records without editing requirement YAML.
- Require existing records to meet E1–E10. Never mark an open record complete. The original coverage ratio divided requirements with a QA file by 204. Allow that ratio only to increase or stay constant.
- Below 100%, record the work as incomplete. The proposal would block delivery at its L4 profile while allowing development to continue. Blocking every change on day one would make the gate too noisy to use. The current [test runner's L4](testing-layers.md) covers resilience.
- Allow no exemptions by requirement ID. If a criterion needs to change, revise it and document the change here.

The current [business QA script](../scripts/gate_demand_qa.py) evaluates answers in requirement records. The intermediate-file proposal above does not describe its active checks.

## 8. Return resolved semantics to YAML

Use clarification records temporarily. Once questions converge, transfer the decisions into the requirement in one direction so the file stands on its own.

| Requirement field or content | Source |
| --- | --- |
| `means` with per-category criteria for nouns | What |
| Destination and error codes for each `do` step | How + Exception |
| `on_fail` specifying stop, skip, compensate or report | Exception |
| Final-state assertions in `expect` beyond the call order | Normal |
| Where code reads `enabled`-style switches | G1 / What |

Archive the clarification record as evidence of who decided what, when and on what grounds. It takes no part in execution. If readers still see only a call chain, the clarification failed regardless of the quality of the supporting record.

Keep meaning, orchestration, outcomes, gaps and assertions in one [requirement file](demand-yaml.md). Separate maintained descriptions and implementations drift apart and can leave a convincing account of behavior that no longer exists.

## 9. Questioning and convergence

Use the [requirement question bank](demand-question-bank.yaml) to examine assumptions. [Design philosophy §§4–6](DESIGN-PHILOSOPHY.md) explains the method.

### 9.1 Ask even when relevance looks unlikely

The Socratic approach assumes neither an answer nor relevance. Ask first. A conclusion that something is irrelevant needs evidence that the question helps uncover.

A project manager can ask a developer whether a dependency matters and get a quick negative answer because the implementation is already familiar to that developer. A written answer must expose the reason. For `irrelevant`, specify which data the requirement never reads, which destination it never writes, which side effect it cannot produce or which error code it cannot return.

### 9.2 How language can obscure a requirement

Wittgenstein traced many philosophical problems to taking words out of their ordinary context and asking what they really denote. Familiar terms such as archive, cold data and valid can lose their meaning in requirements the same way.

Return each word to the action. In which step does it occur? Which quantity does it evaluate? Which key supplies that quantity? Where does it write the result? If no one can answer, the requirement has yet to give the term a use.

### 9.3 Three legitimate responses

1. **Applicable and answered.** Record the answer in YAML using `answer_shape`.
2. **Inapplicable.** Give the reason and criterion that rule out the read, write, side effect or code.
3. **Undecided.** Record the question in `gaps` and identify the decision owner.

Skipping a question leaves it unanswered. A documented exclusion shows that someone examined the possibility. These are design responses. The [QA classifications](demand-yaml.md) separately track incomplete evidence.

### 9.4 Why the questions converge

A run can perform a finite set of elementary actions. It reads data, evaluates a predicate, writes to a destination, returns a code, emits an event or logs a record. Questions about those actions have a bounded scope.

Watch where new questions concentrate. As the same objects recur, more answers already exist or have a documented reason for exclusion. New questions increasingly concern a few new actions and objects. The bank may reach thousands of entries before it levels off.

### 9.5 Compare all pairs without pruning by assumed relevance

Any two questions may interact. Discarding a pair on intuition risks hiding precisely the coupling the review should uncover. The proposal accepts the N² token cost because missed constraints can be more expensive. Adding a question and rescanning hundreds of requirements may turn the entire report red. That result makes the outstanding answers countable.

Save review effort by recording an exclusion after examination. Once an answer establishes inapplicability with a criterion, later scans can reuse it. Keep the question in the bank. For actual scans follow the [current applicability and layer rules](demand-yaml.md).

### 9.5.1 Keep each question atomic and independent of the business case

The small set of elementary actions also includes taking a lock. Write questions about those actions and put business vocabulary in the answers.

For example, ask where a threshold comes from, whether the bound is inclusive and whether conditions use AND or OR. That question can apply 204 times. Asking how to identify cold session data during archival would lead to a distinct variant for each business case.

The analogy is to a finite set of physical quantities. Many situations can share the same underlying measures. Treating a particular situation as the question itself loses that reuse.

### 9.6 How the bank helps an agent reason

An agent can reason, iterate and test implications by answering a sequence of explicit questions. An enumerable and auditable bank makes that work repeatable. Count unanswered questions, find categories that repeatedly resist answers and track which requirements accumulate more `gaps`.

The trade-off is token cost. A model can revisit this many questions at a cost that made the same process impractical as manual work.
