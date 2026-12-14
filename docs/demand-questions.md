# Demand clarification template

Use this template for any demand. See `docs/demand-qa.example.yaml` for a worked archive-gc example and `docs/demand-semantics.md` for the rationale. This guide defines the questions, the criteria for an answer and how to apply the results.

## 0. Usage

```sh
cp docs/templates/demand-qa.template.yaml qa/<demand-id>.yaml
```

Follow these steps in order.

1. **Extract objects.** Derive noun and verb lists mechanically from the demand YAML as described in section 1. If extraction fails, revise the demand text first.
2. **Ask four questions per object.** Answer What, How, Normal and Exception for each noun and verb using section 2. Keep the four answers together. What depends on the source identified in How, and Normal defines the boundary with Exception. Writing these independently invites contradictions.
3. **Ask five questions about the whole demand.** Use section 3.

Compute the expected count as `4 × nouns + 4 × verbs + 5`. A mismatch signals a missing object. Use this count to assess completeness.

## 1. Extract objects

| Object | Source | Recognition rule |
| --- | --- | --- |
| Noun | `title`, `description`, `expect.promise`, conditions in `when` and the input and output names of each `call` | Include anything that can have a property such as cold, hot, valid, expired, duplicate, complete, active, abnormal, failed or archivable. Include countable or measurable quantities such as records, bytes, duration and rounds. |
| Verb | Predicates of `call` statements in `do`, the meaning of `completion` and side effects declared in `effects` | Include actions that change state, such as writing, deleting, sending, compressing, registering, waking or decrementing. |
| Boundary noun | Configuration keys, enum values and state fields | Treat each configuration key as a noun. Identify its readers and how they interpret it. |

Use two rules to catch overlooked questions.

- **Nouns** need an evaluable criterion or an explicit reference to an existing definition using `config:`, `fn:`, `route:` or `file:`. Record a gap when neither exists.
- **Verbs** need a destination for writes or sends, an affected state, or an explicit read-only declaration. Record a gap when none applies.

## 2. Four questions per object

Answer all four questions consistently. Every quantity used in What must exist at the source named in How. A single criterion in What must explain both a positive Normal example and a negative Exception example.

### 2.1 Nouns

| Aspect | Question | Inadequate answers |
| --- | --- | --- |
| **What** | What expression classifies the noun? Which quantities and thresholds apply? Are bounds inclusive or exclusive? Do conditions combine with AND or OR? | “Follow configuration”, “a reasonable threshold”, “business judgment” |
| **How** | Where does each quantity come from? Name the key, field or function. What default applies when a key is missing? | “Read configuration”, “the system has it” |
| **Normal** | Give two concrete inputs, one true and one false. What result follows for each? | Only a positive example or “usually true” |
| **Exception** | If a value is empty or out of bounds, units differ or conditions conflict, does the criterion return true, false or an error? | “There is a fallback”, “cannot happen” |

### 2.2 Verbs

| Aspect | Question | Inadequate answers |
| --- | --- | --- |
| **What** | What state must hold before and after the action? Which observable file, index entry or changed state field proves the postcondition? | “Processing complete”, “saved successfully” |
| **How** | Which module, path and key receive the result? In what format? How do temporary files and renaming, transactions or locks ensure atomicity? Which copy is authoritative? Can another copy rebuild it after corruption? | “Write to disk”, “store in the database”, “send a notification” |
| **Normal** | What assertion proves the final state on success? Which steps depend on ordering? | “Expected call order”, “returns success” |
| **Exception** | What code accompanies each failure? Does execution stop or skip? Which partial writes remain? Who compensates? | “Roll back on error”, “handled upstream” |

### 2.3 Check consistency

The gate checks four relationships.

- **W→H.** Each quantity in What must appear in `ground` for How on the same object. A missing quantity leaves the rule unsupported.
- **Respect prerequisites.** When What is `open` or `vague`, How, Normal and Exception cannot be `grounded`. Establish semantics before supplying implementation details.
- **Pair N/E.** Normal and Exception for one verb must have the same status class. Describing only success implicitly assumes failure is impossible.
- **Account for every error.** Trace each error code to a violated What criterion or a failing How step. Other codes are speculative.

## 3. Five questions about the whole demand

| Slot | Question | Applies to |
| --- | --- | --- |
| **G1 Trigger** | Who triggers the action? Are there entry points beyond manual API calls? Why retain a demand with no entry point? How often does it run? Can concurrent runs interfere? | All demands |
| **G2 Limits** | What limits apply to batch size, object size and elapsed time? On excess, reject, split into batches or skip? | All demands |
| **G3 Observability** | How can an observer tell whether the action ran, how much it processed and how many items failed? Name the log level, trace fields, metric names, alert thresholds and observers. | Writes or asynchronous work |
| **G4 Replay and concurrency** | Which business fields form the idempotency key independently of timestamps? Which errors qualify for retries, how many and with what backoff? Which concurrent update to the same object wins? | Writes |
| **G5 Recovery** | After termination at any step, how does a restart decide to resume, skip or repeat? Can partial state remain? Is reentry automatic or does someone need to act? | Writes or asynchronous work |

Check G1 and G5 together. Without an automatic entry point, recovery may be technically possible yet never run.

## 4. Evaluating an answer

An answer must be **falsifiable**. Require all four elements.

1. `rule` gives an expression that evaluates to true or false with concrete inputs. Thresholds, enums and sets work. Terms such as “reasonable”, “appropriate” and “normally” do not.
2. `ground` holds references only. Use `config:<key>`, `fn:<module>.<function>`, `route:<module>.<route>`, `file:<path>` or `q:<other question id>`. Prose alone provides no source.
3. `by` identifies who controls changes. Use `product` for a product decision, `config` for a configurable value, `code` for a fixed implementation choice or `user` for a value supplied on each call.
4. `check` supplies contrasting `given → expect` examples. Include at least one positive and one negative case.

| Status | Meaning | Assessment |
| --- | --- | --- |
| `grounded` | All four elements exist, references resolve and each check has one conclusion. | Automation checks reference existence. A person runs the checks. |
| `vague` | Text exists but a counterexample leaves multiple possible conclusions under the same rule. | Contrasting examples expose the ambiguity. |
| `open` | The answer is missing or depends on another decision. | Automation detects missing elements. Name the pending decision maker in `next`. |

Automation can establish whether each ground target exists and whether checks are present and executable. Run the checks to evaluate semantic correctness. Avoid model-generated scores that reviewers cannot reproduce.

Section 6 of `docs/demand-semantics.md` gives the details and rationale for ten structural checks.

| ID | Finding |
| --- | --- |
| E1 | The rule has no evaluable quantity after prohibited terms are removed. |
| E2 | Grounds are empty or a reference fails to resolve. |
| E3 | Checks lack a contrasting pair or all lead to the same conclusion. |
| E4 | A grounded answer has no `by` owner. |
| E5 | How is filled in while What is blank. |
| E6 | Normal exists without Exception. |
| E7 | The ground references form a cycle. |
| E8 | The question count differs from the expected total. |
| E9 | An `open` item remains. |
| E10 | Prohibited wording remains. |

**Clarification requires closure.** One remaining `open` item keeps the demand unresolved. A decision to leave a boundary to someone else requires an owner under `by: product|user`. Close it before the end of the day with a decided record containing the conclusion, evidence and conditions for reconsideration.

## 5. Recording answers

Use one companion file at `qa/<demand-id>.yaml` per demand. Keep it separate from executable demand YAML because clarification has its own rounds, owners and pending decisions.

Use `docs/templates/demand-qa.template.yaml` and observe three rules.

1. Keep `id` stable with the form `<aspect>.<object>.<subquestion>`, for example `W.<noun>.threshold`. The script enumerates IDs once and never asks the same question twice.
2. Store only references in `ground`. A runtime placeholder such as `<...>` requires an existing parent.
3. Resolve `next` within `closure(next, depth≤3)`. No `open` or `vague` items may remain. If this takes more than three levels, split the demand.

## 6. Applying resolved answers

Project answers once from QA into demand YAML. This transformation is one-way and cannot recover the original QA process.

| Slot | Destination |
| --- | --- |
| What (noun criterion) | Pure predicate and configuration key |
| How (source or destination) | Read interface, `effects` and `touch` |
| Normal | Terminal assertions in `expect` and test cases |
| Exception | `required`, `optional`, `when`, error codes and compensation steps |

Use examples in `check` directly as test cases.

## 7. Answers that leave work unresolved

Mark each of these responses `vague`. They fall short of `grounded` for the reasons given.

1. “Follow configuration” omits the key, default and change authority.
2. “Report an error on failure” omits the code, whether execution stops and which writes survive.
3. “Let the caller decide” omits the information available to the caller.
4. “The system handles it” omits the module and step.
5. “Safe to repeat” omits the idempotency key.
6. “A fallback exists” omits the final state after fallback.

## 8. Growing the question bank

The template defines the structure. `docs/demand-question-bank.yaml` is an append-only source of questions.

When reading a demand raises a necessary question, add it immediately and identify the originating demand in `raised_while`. For example, ask what a log body contains or whether truncation counts characters or bytes. Avoid a separate cost review for each addition. Automated collection can absorb repetitive work at the cost of extra tokens.

1. **Define applicability.** Include `applies_to` for every question. Supported examples include `all`, `has_write`, `route_like:logs.*`, `mentions:日志` and `param:<key>`. Applying every question to all 204 demands would overwhelm readers.
2. **Keep answers in the demand.** Use `answer_at` to select the intended section, such as `means`, `on_fail`, `outcomes.fail`, `trigger.reality` or `gaps`. The bank contains questions only.
3. **Rescan earlier demands.** For each new question, evaluate `applies_to` again. Add newly missing answers to `gaps` and mark affected demands as pending migration again. Previous review does not exempt a demand.

The migration covers two dimensions, **204 demands × N questions**. Reviewers advance through demands while code reading expands the question set. Rescanning carries new insights back to earlier work.
