---
version: "1.0.0"
changelog:
  - "2026-12-12 v1.0.0. First release. Required the value, rationale and override order for every default. Made the effective setting observable through responses or logs."
last-verified: "2026-12-12. The first edition covered the rule, rationale, steps and counterexamples. A script checked all three fields and found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 15 Make defaults explicit and observable

## Rule

For every default, give the **value, rationale and override order**. Make the effective setting observable through a response, structured log or diagnostic interface.

## Why

A caller may believe a configured value applies while code silently uses a fallback. An unnoticed default change becomes difficult to diagnose if nobody can see the active value. “Has a default” leaves precedence, source and current behavior unknown. Visibility supports assertions, regression tests and consistency checks across nodes.

## How to use it

1. **Value.** Supply a specific default, type, unit and domain. For example, the timeout defaults to 10.0 seconds (`float`, `>0`). Avoid “reasonable” and “appropriate.”
2. **Rationale.** Identify the platform contract, configuration key, code constant or external standard and explain why this value was chosen. Point to the exact clause or setting.
3. **Override order.** State precedence. One example is explicit argument > configuration file > environment variable > code fallback. Specify the fallback and warning policy for missing configuration, invalid types and out-of-range values.
4. **Visibility.** Include `effective_<key>` and a source marker such as `config`, `env` or `default` in a response or diagnostic field. Record overrides in structured logs. Use the same diagnostic interface to compare nodes. For secrets, preserve [Hive's credential safeguards](../../README.md) and expose only safe source or status information.
5. **Tests.** Cover the default taking effect, an explicit override, an invalid value falling back to the default, and the behavior and warning for missing configuration. Also exercise concurrent loads, refresh and restart. Confirm that the source survives restart. Test hot reload or explicitly rule it out.

### Prompt

```
Document each default in three parts.
- Value — Give the exact value, type, unit and domain. Reject “reasonable,” “appropriate” and “has a default.”
- Rationale — Cite a contract, key, constant or standard and explain the choice.
- Override order — Specify precedence, fallbacks and warnings for absent, invalid or out-of-range values.

Show the effective setting and source in a response or structured log. Record overrides.
Test default use, explicit override, invalid-value fallback and missing configuration. Include restart and multi-node consistency checks.
```

## Counterexamples

- **“Has a default.”** What value and type? Who can override it? Which value is active? Document all three parts so a tester can assert it and an operator can diagnose it.
- **“Use the configuration.”** Name the key, define absence and invalid values, and resolve conflicts with the code fallback. The file itself may be missing.
- **“Choose a reasonable default.”** Different implementations can choose arbitrary values. Give a concrete value and domain a gate can check.
- **“Depends on the environment.”** List the environment variables or configuration keys, behavior for each value and fallback when absent. See [pattern 16](16-dependencies-mechanically-verifiable.md).
- **A code-only default hidden at runtime.** Callers and operators cannot see a silent fallback. Make it observable and record overrides and fallbacks.
