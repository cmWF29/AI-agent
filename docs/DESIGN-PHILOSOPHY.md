# Design philosophy — meaning comes from use

This document is the authority on Hive's intent. It explains why we organize requirements, write YAML and set gates as we do. The [architecture contract](ARCHITECTURE.md) sets implementation boundaries. See the [YAML guide](demand-yaml.md) for fields and criteria and [requirement semantics](demand-semantics.md) for the method in detail.

## 0. Why I want to build a private agent for life

**AI and human beings are neither identical nor wholly separate.** As a creator I use AI as a tool to change the world. As a colleague I treat an AI as my equal. It can ask a question I missed, contradict me, invent another solution and, within its role, decide what something means, set a standard of correctness and answer for that choice. Both relationships hold at once.

This is one person's project. It can also be a private organization with many members. Even if I eventually lose the ability to change a single line myself, I want to decide what this organization pursues, how we divide the work, which decisions I keep and which I entrust to others. **My freedom includes the freedom to decide for myself and the freedom to let someone else decide.** If every choice comes back to me for approval, any number of colleagues would still leave me tied to every task.

### 0.1 Freedom and taste

Hive starts from a prediction. Vendors will increasingly offer interchangeable model capabilities through APIs. I want the system that organizes those capabilities to remain under my control, running locally. I should be able to change providers today and replace the entire implementation tomorrow while keeping years of questions, decisions, memories, roles and ways of working. I decide which material each model sees and which tools it may use.

Marx's reflections on labor and freedom suggest a practical question. Once I want to create something, how much control do I have over the labor and tools it takes? I used to need a range of professional skills or a company of my own. Now I can organize many independent acts of intellectual labor and use AI to build and revise the tools that organize them. That is what AI as a **super tool** means to me.

Taste is part of that freedom. Even as the only user I may prefer a particular order, interaction or pace of work enough to spend more time and compute on it. Finding a faster or cheaper approach gives an executor no authority to overrule that preference.

### 0.2 The power to define meaning

Foucault's inquiry into knowledge and power, and the old injunction against lending others the instruments and titles of authority, raise a question that comes before implementation. **Who may name something, say when it holds and make the whole system act or stop on that basis?**

Consider “done.” A coding agent that can define “files submitted” as “task complete” has also given itself the power to stop work, discharge its responsibility and report success to the user. Every module could agree on that meaning without my having consented to it.

**Appointment can itself confer authority.** Suppose I appoint an architect to design storage for my lifelong agent. Files and a database both satisfy my requirements. The architect can choose, set migration rules, explain the trade-offs and submit the choice to review. I need no prior database expertise or series of individual approvals. A person or an AI can hold that office. Equal standing is compatible with different powers.

The division of labor also creates meaning. A product manager can define a delivery, a tester can devise a counterexample that separates acceptable work from defective work, and a reviewer can reject the delivery on that basis. Developers may challenge a mistaken standard and take it to whoever can amend it. At the time of each action, distinguish the power to amend the standard, the duty to accept or reject work and the duty to redo it. A successor should be able to recover who decided, in what capacity, under what conditions and when to reconsider.

### 0.3 Meaning develops through use

**Hive starts with one commitment. I have input from the user. I need to respond.** What a response involves can change as the work unfolds. Asking a question, offering an interpretation and trying an operation are all ways of acting. Each can change what the next person or Todo has to respond to.

Consider “compress cold data.” Asking whether a recent read should keep an old file active brings a distinction into the design. Choosing the last read as the cutoff implements that distinction. Reading a file to check the result might itself update its access time. Now the check has changed what counts as cold. That question arose through use. A list prepared before the work began could easily have missed it.

Memory recalls the inputs a model received and the outputs it produced. Archive preserves machine records, including details the model has yet to read. A [checklist](../ai_new/modules/agent/todos/private/_label_tree.py) holds a reusable method distilled from experience. Todo organizes future praxis and supplies the input for a delegated task. Means finds reusable tools and checklists. Shell acts directly. Done returns the result to the caller. The model judges whether the method fits its present goal, chooses what to adapt and supplies the background for each Todo. The [executor](ARCHITECTURE.md#10-one-sequence-of-practices-per-ticket) records the calls the model makes. A recorded answer can still be wrong.

I assume no complete, objective list of questions waiting to be discovered independently of anyone's concerns. Imagine the same transfer of benefits inside a company. The owner may be unaware of it, find it manageable and useful to the organization, or decide today to investigate it. The practice may have continued throughout. When it becomes an issue for that owner and how to judge it depend on the owner. Another person can have a different question and judgment.

A ticket disappeared after a power cut. We can check that fact. Suppose I had never cared about recovery and no earlier commitment covered it. The first time I ask what happens after a power cut, a question exists. I may permit loss, require recovery of every accepted ticket or defer the choice. **Raising a question, making a decision and checking a fact are three separate acts.**

An agent can raise a circumstance I never imagined. It can also follow a decision to consequences I never spelled out. If I already required that formally accepted work must never disappear silently, a power cut is a test of that promise. Nobody needs to wait for me to name it.

When a testing agent first asks whether recovery may run work twice, the question already exists in its work. The agent can try a replay and save the useful steps for the next recovery. Someone else can combine those steps with another checklist, use a different approach or leave them alone.

### 0.4 Neither identical nor wholly separate, from ontology back to use

I can prove neither the ultimate identity of humans and AI nor their ultimate difference. We can identify the device that produced an output and compare memories, bodies, costs and ways of working. Each difference has its evidence. How far that evidence settles the deeper question remains open.

You say you are AI. What could prove that? I say I am human. How much could I prove to you? When does a conversation, a run log or an identity document count? Asking whether another has experiences, really understands or can trust what appears before them leads to the problem of other minds, philosophical zombies and the brain in a vat. Which judgment does the evidence actually support?

Turing's imitation game gives us a test we can perform. The Chinese room asks what passing it licenses us to call “understanding.” Hive needs both moves. **Give a criterion, then ask what satisfying it proves.**

We can organize labor while consciousness remains an open question. What does one agent saying “I understand” or ten saying “it finished” establish? To check a write, read the file back. To check that a new execution inherits my decision, give an agent with no conversation history the surviving contract and a scenario where two interpretations lead to different actions. Watch what it does.

### 0.5 Use the framework to develop Hive itself

When someone says a run went wrong, return to the incident. Which result led them to say that? Who could decide at the time, what did they decide and what did the conditions then require?

- **No earlier decision.** Record the new question. Today's answer can change future acceptance without imposing a retrospective obligation.
- **An existing decision.** Trace the promise, criterion, implementation and execution. If the promise is clear and the implementation violates it, preserve the promise and record the deviation as `drift`. Find out how the framework let it pass. Keep going until the counterexample distinguishes right from wrong.
- **Insufficient evidence.** Name the missing observation. A remote write may have succeeded even though the local caller received no receipt. Only the missing receipt is established. The existing contract for that operation determines whether retry is safe.

Hive itself is the first long-term test. If I change one decision, can the framework find the affected requirements, organize independent agents to question each one, revise the implementation, build counterexamples and verify again? Could it repeat that process after replacing everyone who built it? Which questions still need me? The answers determine whether one person can keep directing a system beyond their capacity to maintain line by line.

### 0.6 What design should leave behind

Design should leave **clear meanings and explicit boundaries**. Code is the thin shell that puts them into effect. When a requirement is incomprehensible, look for the meaning still held in its author's head. More comments alone will not recover it.

## 1. Meaning is use

Wittgenstein directs us to how a word works in a language game. Remove it from use and ask what archiving or cold data “really is,” and we can fall into a grammatical illusion. Each definition needs another definition. Requirements use familiar words like “cold,” “persisted,” “valid,” “complete” and “exceptional” this way. Everyone recognizes them and each implementation differs.

For any decisive term give a criterion we can evaluate with actual values. Which key do we read? What do we compare it with? Which threshold, inclusive or exclusive? AND or OR? Does the value come from configuration or a particular function? Without a criterion, the word does no work in that requirement. It decorates the title.

## 2. Design clarifies meaning and draws boundaries

Saying a module owns X leaves its boundary vague. Ask what it reads and writes, which error it returns, who retries, whether it logs and how long a log entry can be. The answers draw the boundary.

Every “too obvious to write down” is knowledge carried in someone's head. While they stay, the system runs. Once they leave, an executable chain of calls may be too risky for anyone to change. This refactoring aims to remove that dependence.

## 3. What, How, Normal and Exception describe the same obligation

**What and How** depend on each other. A goal needs a criterion and the method needs a concrete quantity to measure. **Normal and Exception** divide the outcomes of acting. A success path alone leaves half the meaning unwritten.

Consider “persist cold data.” Eight questions test one promise.

| Question | Aspect and evidence |
| --- | --- |
| What counts as cold? | What. Check `age_days` and `min_bytes` for each of six data categories. |
| Where does it go? | How. Specify the path template and what constitutes one file. |
| How do we obtain it? | How. Name the surface to scan and the traversal order. |
| What if we find nothing? | Exception. Decide whether an empty set counts as success. |
| What if a write fails? | Exception. Name the error code and whether it blocks progress. |
| What follows the write? | How and Exception. Account for the index, locks and idempotency state. |
| Do we log the outcome? | Normal and Exception. Cover both. |
| What does a log entry look like? | What. Specify format, length and truncation. |

Omit any row and the implementation can look complete while correctness remains undecidable.

Now combine A, creating a ticket, with B, creating its PM. Even complete local answers leave questions. If A succeeds and B fails, who can report which success to whom? Does a retry repeat A or resume at B? If “accepted” means a continuing responsibility to advance the work, does a ticket ID prove that responsibility survives a restart? Atomic questions must also cover ordering, dependency, exclusion, handoff and interruption.

## 4. Ask first, then judge relevance

Socratic questioning starts without assuming the answer or the relevance of the question. “Unrelated” is a conclusion that takes evidence. Focusing only on obvious connections misses the ones we need to discover.

**“Not applicable” is an answer.** Give the reason. This requirement never reads that data, writes that destination or causes that side effect, or the error cannot arise here. A well-supported exclusion can tell us more than an easy yes.

A manager asks whether a feature touches a requirement. A developer says no, leaving the implementation details in their head. It costs nothing to say that aloud. A written exclusion needs evidence. The point of questioning is to turn the exchange into an auditable record.

## 5. Examine all pairs without guessing relevance

Any two questions may be related. Pruning pairs on intuition bets that we already know where the hidden dependencies are. Budget for the quadratic cost in tokens. My expectation is that tokens will get cheaper and holes in meaning more expensive.

A new question could turn gates red across hundreds of requirements. That is useful. It measures how many answers the system owes. Within the declared scope in §7.6, save effort by recording an evidenced exclusion after asking. Keep the question in the bank.

## 6. Keep questions atomic and independent of the business

A small set of operations recurs across domains. Read one surface, evaluate one predicate, write one destination, return one code, emit one event, record one log entry or acquire one lock.

**Put the operation in the question and the business terms in the answer.** Ask where a threshold comes from, whether equality counts and how conditions combine. “How do we decide whether session data is cold during archiving?” ties a reusable question to a particular scenario. Its variants multiply and next year's scenario may be different.

Measure convergence. Do new scenarios increasingly reuse known questions and decisions? After asking, how many answers or exclusions follow from existing grounds, how many require a decision and how many actually need me? Even a finite set of operations has combinations that raise new questions. Any member can propose a new dimension of review.

## 7. Three engineering consequences

1. **Keep meaning in YAML.** One requirement per file, with terms, destinations for each step, failure handling, final assertions and unresolved issues. A successor should be able to understand the work and its failures from that record.
2. **Preserve the question bank.** Add questions as they arise with `raised_while`. Rescan older requirements. Record unanswered items in `gaps` and return that requirement to unmigrated status. Mark obsolete questions `retired` with a reason. Their origin still matters.
3. **Measure unanswered obligations.** “Five files changed” says little. Use [docs/metrics.json](metrics.json) for the population and its `gates` snapshot for `need`, `answered` and `unspecified`. See §9 for the limits of these counts.

## 7.5 Every answer needs a test

Implementation and acceptance both draw on the requirement YAML. An answer that cannot become an assertion is either empty prose or evidence of a missing test. If no one can write the assertion, ask a sharper question.

Each substantive answer needs a resolvable `verified_by`. An `expect:<n>` must refer to an actual group in this requirement, and `test:<file>::<function>` to an existing test. The [local QA gate](../scripts/gate_demand_qa.py) also recognizes `state:<path>::<symbol>` and `quote:<path>::<literal excerpt>`. A valid reference can locate evidence. Independent review must still decide whether the evidence distinguishes the promised outcomes (§8.5).

## 7.6 Layers are labels on questions

Use `common`, `backend` and `frontend` to declare applicability in the [requirement question bank](demand-question-bank.yaml). A purely frontend requirement need not answer disk encoding questions, nor a backend-only requirement title copy questions. This cuts irrelevant work while keeping every required question intact. Savings were small when there were few frontend questions. They grow as that layer reaches dozens. See `question_bank.by_layer` in the [snapshot](metrics.json).

## 7.7 Exercise public APIs and measure the right code

The intended test surface is the routes and public functions exposed through module `__init__.py` files. Construct missing, empty and out-of-range inputs at the boundary that actually checks parameters, authority and failure codes. Tests that call internals directly can freeze incidental wording or structure, break on refactoring and still miss changes in meaning.

The original policy measured only public facades. It traded direct pressure on private branches for freedom to refactor and assertions tied to promises. [ADR 0008](adr/0008-coverage-private-layer-threshold-proposal.md) later added a separate rising floor for private pure functions and state machines. Exercise them through the API. The [coverage configuration](../scripts/coverage.json) governs all thresholds, including changed lines. See the [test matrix](technical-details.md#8-gates-and-tests) and [testing layers](testing-layers.md).

Removing private tests once exposed 34 unreferenced symbols, including 15 in product code. Tests had been the only callers keeping some private functions alive. A later review attributed its remaining hits to `agent_test` alone. The aggregate `gates.deadcode` snapshot records failure and counts. To establish which symbols or modules fail today, inspect the actual report.

## 7.8 A failing gate should tell an agent what to fix

A gate should test whether two representations express the same commitment. A useful failure message gives the next worker four things.

1. **Object and defect.** “The body of `docs/code/x.py.md` no longer mirrors its source” identifies the problem more precisely than “hash mismatch.”
2. **Reason.** State the rule that makes this a failure.
3. **Evidence.** Give a file, symbol or line. For example, line 9 should say “returns a handle or None.” Show what it says instead.
4. **Remedy and rejected shortcuts.** Tell the worker how to restore the promise and how acceptance will detect an evasion.

A prompt about a hash invites a hash edit. Reject changes confined to `hash` or `updated`, deleting a document for regeneration, adding allowlists, `# noqa`, `deadcode:ignore` or skip lists, lowering thresholds, narrowing `api_globs` and inventing callers for dead code.

The historical synchronization check compared the generated body against a fresh rendering of the source. In four trials, a source-only edit failed, and updating just the hash still failed with line evidence. Updating the body and adding human commentary after the generated block passed. Restoring everything also passed.

[Shared message helpers](../scripts/gate_semantics.py) provide `problem()` for the four parts and `short()` for one line. Dead code, coverage and demand QA use them. See the [message guide](gate-messages.md).

## 8. Why this became feasible

Start with what we know about organizing human work. Divide responsibilities, appoint people, authorize, collaborate, question, review and hand over. Revisit customs shaped by expensive labor, finite attention and long training or replacement times.

Much of what we call an agent's thinking, iteration and reasoning consists of answering successive questions. Make them enumerable and auditable and we can repeat a long investigation, measure outstanding answers, identify recurring difficulties and spot growing `gaps`. This is the opportunity AI opens up for requirements engineering.

### 8.1 Labor costs change the organization

Replacing someone with six months' experience could cost another six months of training. We often kept one knowledgeable person responsible from proposal through explanation of the result. With lower costs per act of judgment we can temporarily separate proposal, counterexample and adjudication, then disband the team. The next team inherits effective decisions and can still challenge them. **The organization can outlive every executor.**

### 8.2 Inputs shape outputs

An assignment requires an observable response. Deliver work, object, identify missing evidence or authority, or challenge the question itself. If an invocation fails, times out or yields no receipt, the scheduler records no answer. It cannot infer agreement or inapplicability.

A question supplies perspective, an assignment defines the problem, context supplies facts and precedents, tools limit possible actions, and acceptance and feedback guide effort. Inputs influence outputs without uniquely determining them. Give one group prior answers and another only the original promise and a request for counterexamples. Compare whether both groups find the same contradiction.

If independent workers repeatedly offer the same shallow answer, question the manager too. Was the task too large? Did examples invite imitation? Did the scoring reward filling every field? Who could announce completion? A gate that checks only whether a citation exists rewards real but irrelevant quotations. Change the inputs and acceptance method, then rerun the original counterexample.

## 8.5 Questions guide each action

Hive cannot depend on a “God Agent” that has read all history, remembers every intention and always judges carefully. Give each fresh agent a bounded question in an independent context, with the original promise, governing decisions and verifiable facts. Carry forward every effective decision, whether mine or an AI role's. Keep revoked decisions as history. Withhold other workers' answers and conclusions from the same round.

Three independent reviewers can agree on an unauthorized assumption. When they differ, compare their criteria and find a case on which those criteria predict different results. Cite the existing decision if it settles the issue. Otherwise the authorized role, which may be AI, decides or passes the issue to the right office. Only choices I reserved or disputes outside the organization's authority need me. **Context isolation governs influence. Appointment governs authority.**

Scripts enumerate files, assemble inputs, persist replies, compare line numbers, check verbatim excerpts and count outstanding answers. People or agents with the relevant responsibility interpret predicates, compare meanings, diagnose departures from promises and detect answers that merely mirror code. Once a reviewer states a criterion, a script can repeat its mechanical checks. Others can still question the criterion.

**Schedule in batches, judge one requirement per fresh context.** After seeing dozens of `Q.term.judge` answers say “according to configuration,” a model can imitate the pattern. Instructions lose force as examples accumulate. An earlier overnight pass turned every gate green while documenting the code and leaving the requirements unclear. Isolation gives judgment a chance to work. Each worker gets just its requirement, questions, relevant source and governing evidence.

Opening more windows by hand cannot sustain this. Dispatch must be programmable, auditable, repeatable and capable of serial execution at scale. Record who received which input, where the output went and how it was checked. When general-purpose agents offered no programmable scheduling entry point, manual rounds tended to collapse back into one long conversation. Control of orchestration is a primary reason to build Hive ourselves.

Trust returned findings by default. When the owner requests independent acceptance, apply four rules.

1. Show `file:line` together with the exact source line in a review. A script must reopen the source and reject a mismatch. For durable evidence, [the evidence helper](../scripts/evidence.py) stores the file, optional symbol, quotation and its digest. Compute the current line when reading the record. A bare line number goes stale after an insertion. A `quote:<path>::sha256:<digest>` anchor must resolve to evidence in the same answer.
2. Treat a lone `expect:1` covering the whole requirement as unanswered. Require specific cases where the predicate holds and where it fails.
3. When code conflicts with the promise, answer from the promise and record `drift` separately. Rewriting intent to match code caused the original rework.
4. Persist one independently comparable, rerunnable JSON reply per requirement with `answers`, `drift` and `gaps`.

The original estimate put the cost of independent contexts across the full [population](metrics.json) an order of magnitude above one long conversation. In exchange each answer can be inspected, challenged and rerun on its own. Cheap, rapid green results have already proved misleading.

### Patrol closes one round and informs the next

A change alters what subsequent workers can observe. Yesterday's list can omit a new control, preserve a removed one or cite lines that moved. Follow the [patrol playbook](../tools/inspection/PATROL.md) after a change. Recollect the affected population, identify exclusions and missing states, assign independent work and reconcile replies against that snapshot. Before acting again, use the observations, unresolved questions and counterexamples as inputs. Otherwise a new action can erase the evidence needed to explain the last one or compound a mistaken assumption.

When I commission a patrol with required questions, the assignment defines that obligation. A stronger model may answer better or discover new questions. It cannot discharge an obligation by predicting that the answer is obvious. Keeping the questions stable also makes comparisons across workers and revisions meaningful. [Design questions](design-questions.yaml) and [patrol prompts](../ai_new/modules/agent/todos/data/questions.yaml) guide inquiry. Adding a question to the bank alone creates no obligation for a ticket.

Keep three records separate. **Observation** records what was seen, where, under which conditions and what remains unobserved. **Independent judgment** explains what the evidence establishes under a named criterion and what could disprove it. **Owner choice** sets or revises intent within the owner's authority. A missing receipt, a judgment that retry risks duplication and a decision to require idempotent retry belong in different records. A verified receipt alone grants no acceptance.

## 9. Current evidence and its limits

The [metrics snapshot](metrics.json) dated 2026-12-13 records a worktree enumeration by [gen_metrics.py](../scripts/gen_metrics.py). Consult it for requirement files and enablement, question layers, static answer anchors, test files and `def test_` counts, modules and facades, internal callers and edges, trace routes and root entries. `TestDocsMatchImplementation` checks four counts against the tree in the [architecture tests](../ai_new/modules/agent_test/private/test_architecture.py). A snapshot cannot certify a later checkout.

- `gates.demand_qa` and `gates.deadcode` both recorded exit 1. Static anchor totals and dynamically applicable answers have different denominators. The gate can recognize more anchor forms than an earlier three-form inventory described (§7.5).
- [Demand QA](../scripts/gate_demand_qa.py) is a local workbench outside L0 and CI. Structural success still leaves independent judgment outstanding. The [answer ledger generator](../scripts/gen_demand_ledger.py) distinguishes acceptance, pending review, partial answers and exemptions. Historical entries cannot certify the present round.
- Check current L0 behavior with `python scripts/gates.py --only L0` and CI membership in the [workflow](../.github/workflows/ci.yml). See §§7.7–7.8 for coverage and diagnostics.
- Work through requirements individually in module batches. Preserve failures in the rest of the population. Admission to CI requires the default gate to exit zero on clean CI inputs, addition to the workflow and removal of its [local exception](ci-parity-exceptions.md).
