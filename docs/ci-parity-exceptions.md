# Exceptions to CI and local check parity

This register covers checks that belong exclusively to the local workflow and should stay outside the GitHub Actions merge gate. [The parity checker](../scripts/gate_ci_parity.py) requires each bullet to begin with a backticked `scripts/...py` path and include `Reason:` followed by a reason on that same line. [The governance registry generator](../scripts/gen_governance_registry.py) reads the expiry date after `Expires:`. Keep both machine-readable labels intact. Remove any entry already invoked by CI.

## Registration rules

- Add every gate that can reach a consistent verdict from repository inputs in a clean checkout to `.github/workflows/*.yml`.
- Only shared libraries, local report generators and clarification or drill tools that depend on external artifacts qualify.
- Remove an exception when CI adopts the check, its input constraint disappears or its justification expires.

## Local exceptions

The PM recorded all four entries. At expiry, a role with authority over the decision must review whether each reason still holds.

- `scripts/gate_semantics.py` — Reason: This shared library formats four-part gate diagnostics. It defines only `problem()` and `short()` and has no standalone CLI verdict. Callers include `gate_coverage.py`, `gate_deadcode.py` and `gate_demand_qa.py`. CI exercises the library through callers in its workflow. Running the library directly produces no gate result. Expires: 2026-12-31
- `scripts/gate_test_gap.py` — Reason: This local question coverage analyzer always exits with code 0. It generates `docs/test-gap.md` by default for a human or an AI to assess. CI enforces the required mappings through `gate_demand_tests.py`. Generating the report cannot block a merge. Expires: 2026-12-31
- `scripts/gate_demand_qa.py` — Reason: Authors use this local tool to review requirement answers and clarification artifacts outside the repository in `E:/AI/spec-out`. CI already checks requirement-to-case mappings with `gate_demand_tests.py` and lifecycle rules with `gate_demand_lifecycle.py`. Keep the authors’ progress check local until the backlog is resolved and default mode exits 0 with clean CI inputs. Then add it to the static matrix in `ci.yml` and remove this exception. For the register, CI and manual reruns, explicit directory arguments take precedence. Otherwise `--clarify` prefers `spec-out/_mech` and `--impl` prefers `spec-out/_impl`. Each held 199 applicable artifacts at the baseline, including 199 verification results in `_impl`. The old files at the root of `spec-out` are a fallback. Check the printed `clarify dir:` and `verify dir:` paths. **Baseline on 2026-12-12 after correcting directory selection** — `--clarify` recorded 199 red, 2,145 unspecified, 0 partial and 3 without anchors. `--impl` recorded 201 demands, 199 verdicts, 190 instances of drift (41 missing, 30 undeclared, 119 conflicts), 111 red, 2 unverified and 90 passing. Expires: 2026-12-31
- `scripts/gate_demand_answer_shape.py` — Reason: This local clarification check verifies the value, override chain and affected scope of each D26 answer. Its default input, `E:/AI/spec-out/_mech/*.clarify.json`, lies outside a clean CI checkout. `--selftest` checks positive and negative script examples only. Add the check to `ci.yml` once CI supplies fixed fixtures or an artifact directory and the real check consistently exits 0 without `--selftest`. Expires: 2026-12-31
