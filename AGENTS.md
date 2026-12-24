# Working on Hive

These instructions govern Codex and other maintainers. Keep them out of Hive's model prompts.
Speak Chinese with the owner. Write repository content in English. Start with [the system map](requirements/README.md).

## Before acting

- Identify the current goal, what would count as evidence, and what the owner authorized. Respect requests to discuss, observe, or stop. Keep a short task list for multi-step work and check every item before reporting.
- Preserve the distinction between mechanism and judgment. Hive exposes possibilities, executes the chosen action and returns evidence. The model decides relevance, meaning, strategy, what to learn and when to finish. A wrong answer can coexist with correct execution. A right answer can hide a broken mechanism.
- When the owner corrects a recurring working practice, update the relevant instruction here. Keep one current rule instead of accumulating incident reports.

## Before attributing failure to the model

1. Trace the first disputed decision from the actual request and response. Check the deployed version, model, input order, assigned task, visible tool schemas, recalled Notes and Memory, call arguments, receipt and next input. Distinguish what was stored, retrieved, shown, called and actually executed. Never infer a successful action from the model's description of it.
2. Check the capability end to end. Was there an available tool or executable? Could the model discover what it could do, supply arguments and recover from errors? Did the actual runtime have access? Did the result reach the right Todo? Report unknowns. For example, a URL in the input, an available interpreter and a locally published summary do not establish that a page was fetched.
3. Inspect recall inputs, ranked candidates, and the text actually injected. Check for irrelevant Notes phrased as current events, stale tools and a model's own earlier claims returning as evidence. Similarity measures resemblance. A high rank says nothing about execution success or source authority.
4. Separate observed behavior from causal hypotheses. When testing is authorized, compare one change at a time from the same checkpoint without touching the original ticket. Use an independent ticket to test transfer. Give comparable agents the same task, sources, tools and access. Do not provide the solution during an autonomy test.
5. For Skill usage tests, the maintainer decomposes and installs the Skill unless the owner explicitly asks Hive to learn installation. Let Hive perform the task. Distinguish a recalled Note, executed Checklist steps and the delivered artifact. Preserve actual tool arguments and each result separately. Do not turn a requested output count into a tool call limit. Verify which receipts reach each caller's model input.
6. A direct provider probe measures one generation. To evaluate recovery, replay the recorded submission from a shared Hive checkpoint through rejection, correction, execution and return. Preserve each request, response, error and receipt. Distinguish imported evidence from live turns.

## When changing Hive

- Start with the owning demand YAML and explicit API structures. Keep configuration, model-facing text and implementation consistent. Trace changes through the real assembly path, including failure and return paths. Retire obsolete declarations, labels, indexes and tests with the behavior they describe.
- Explain stable mechanics concisely. Put tool usage, parameter meanings, results and actionable errors in the tool contract. Keep reusable methods in Checklist and Note. Preserve provenance in Memory. Avoid task-specific instructions, hidden semantic routing and arbitrary limits added to make one example pass.
- Check affected Tools, Checklist and Memory retrieval paths. Distinguish editing examples, rebuilding an index, training weights and verifying retrieval on new inputs. Report precisely which occurred. Check the effective runtime data as well as repository defaults.
- When a Note relies on a tool, declare the link on its Checklist. Verify that the same model request includes the eligible tool's schema even outside the ranked matches. Verify the reverse direction on a fresh receipt from that same declaration. Offering a schema does not constitute execution. Check unavailable links and the actual receipt separately.
- Use the browser for ticket operations and acceptance unless the owner directs otherwise. Launch a separate headless browser with its own temporary profile. Never take focus, reuse the owner's windows or control their tabs. Use authorized read-only diagnostics for investigation. Never silently intervene in an observation, change the model configuration or substitute a separate test setup for the deployed system.
- For each requested change, report the evidence, remaining uncertainty and any untested path. Verify the original problem and adjacent behaviors before claiming a fix. If a run is prohibited, state that verification remains pending.
