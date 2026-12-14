---
version: "1.0.0"
changelog:
  - "2026-12-12 v1.0.0. First release. Defined geom as the shared baseline and term as client differences. Aimed for O(elements) authored answers by avoiding O(elements × clients) copies."
last-verified: "2026-12-12. The first edition covered the rule, rationale, steps and counterexamples. A script checked all three fields and found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 14 Treat the client as a dimension of one requirement

## Rule

Desktop, mobile, touch, resolution and input method are dimensions of a shared requirement. Describe common geometry and behavior once. Record each client's deviations against that baseline.

## Why

Copying a requirement for each client multiplies checklists, answers and cases. Repeated “same on both clients” entries inflate apparent coverage and hide important differences in touch targets, narrow-screen reflow, platform capabilities and input methods. A change to the baseline then needs N synchronized edits. Use the client as a parameter or tag.

The goal of O(elements) applies to shared answer and test definitions when exceptions are limited. Count deviations separately. Executions and reported rows can still scale as O(elements × clients). The current [question bank](../demand-question-bank.yaml) asks for a row per element and device in `Q.ui.term.variant`. Mark shared values as inherited. Keep those rows even when all values come from the baseline.

## How to use it

1. **Write the baseline first.** Choose the smallest common presentation, usually desktop or the narrowest usable range. Cover geometry, behavior, states and errors. Run the baseline assertions on all clients.
2. **Record deviations.** Label the device dimension with the client name, for example `device:<name>`. For each exception, identify the baseline clause by ID or exact wording, give the trigger (viewport width, pointer type, capability or resolution) and state the changed assertion.
3. **Organize by element.** Key questions, answers and cases by component, interface or state. Tag or parameterize by client. Attach differences to the element's single baseline answer.
4. **Use two levels of assertions.** Parameterize the baseline across clients. Run a deviation only on its designated client. Define a fallback for every missing capability.
5. **Make parity testable.** “Same on both clients” needs a shared assertion such as the same size range, return semantics or error code.

### Prompt

```
Treat the client as a dimension of the requirement.
- Give the full common baseline for geometry and behavior. Apply it across clients.
- Record each deviation by client, trigger, affected baseline clause and changed assertion. Do not duplicate the baseline text.
- Organize answers and cases by element with client tags or parameters. Aim for O(elements) shared definitions. Avoid O(elements × clients) copies.
- Tie every parity claim to a shared assertion. For “depends on the environment,” list environments, values and corresponding behavior.
```

## Counterexamples

- **“Same on both clients.”** Is it the size, behavior, return value or error code? Under which viewport and input conditions? Specify “Baseline clause X has the same value on desktop and mobile” and give that value.
- **“Supports all platforms.”** List the supported clients, breakpoints, capability differences and fallback strategies. Give the dimension values and deviations for each client.
- **“Depends on the environment.”** Enumerate OS, browser, viewport, pointer, network and version as relevant. Specify behavior per value and fallback for absent capabilities.
- **Identical copies for desktop and mobile.** These inflate question and test counts and can diverge after an edit. Maintain one baseline and a table of deviations.
- **“Optimized for mobile.”** Which touch target, font size, reflow rule, gesture or offline behavior changes? Give the baseline value and breakpoint. Use [pattern 13](13-visual-geometry-assertable.md) to express all five parts as geometry or behavior assertions.
