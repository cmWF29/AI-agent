---
version: "1.0.0"
changelog:
  - "2026-12-12 v1.0.0. First release. Made six dependency classes testable. Required a three-way comparison of declarations, locks and the live environment."
last-verified: "2026-12-12. The first edition covered the rule, rationale, steps and counterexamples. A script checked all three fields and found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 16 Make dependencies verifiable by automated checks

## Rule

List runtimes, toolchains, third-party libraries, system capabilities, external services and isolation boundaries. Verify versions, presence, connectivity, permissions and boundaries. Compare **declared constraints, locked values and the actual environment**.

## Why

A sentence saying an application needs a runtime, library or service cannot detect a version mismatch, an unreachable endpoint, a missing system library or a broken isolation boundary. Those failures may first surface in production. Version checks, lockfile comparisons, health checks, contract tests and boundary tests can catch them in CI and before deployment.

A three-way comparison exposes three common failures. A declared dependency may be absent from the lockfile. A locked one may never have been installed. An installed version may differ from the lock.

## How to use it

Register a check for each class.

1. **Runtimes.** Name the language, interpreter or runtime, version constraints and required features. Compare output such as `--version` with the constraints.
2. **Toolchains.** List build, test, packaging and deployment tools. Verify that each command exists and its version is supported.
3. **Third-party libraries.** Include direct and transitive dependencies, version constraints, locked versions, hashes and licenses. Check the lockfile against declarations and installed packages against the lockfile.
4. **System capabilities.** Check OS, architecture, libraries, ports, file permissions, time zone and character set with a probe or startup check.
5. **External services.** Record endpoint, protocol, authentication, timeout, retries, fallback and health check. Test connectivity and the contract. Define visible failure and degraded behavior in concurrency, interruption and recovery cases.
6. **Isolation boundaries.** Specify allowed and forbidden access across processes, containers, networks, filesystems, credentials and tenants. Test that unauthorized access fails, credentials stay private and network access defaults to denial.

Provide an executable command or automated case per class. Identify the missing dependency and the expected and actual results in failures. Run the checks in CI and again before deployment. Keep results reproducible and auditable.

Fail on any mismatch between requirement or manifest constraints, locked values and detected runtime values. Include negative tests for unreachable services, timeouts, failed authentication and unauthorized access. Test reconnection and idempotency after service interruption and restart.

### Prompt

```
Register and verify all six classes of dependency.
Cover runtimes, toolchains, third-party libraries, system capabilities, external services and isolation boundaries.
- Provide runnable checks for version constraints, lockfile consistency, health, contracts and boundaries as applicable.
- Compare declared constraints, lockfile and actual environment. Fail on disagreement and report missing items.
- Test external services and isolation boundaries for unreachability, timeouts, failed authentication, forbidden access and recovery after interruption or restart.
- Treat a dependency without a check command or automated case as undeclared. Documentation alone is insufficient.
```

## Counterexamples

- **“Install dependencies for your environment.”** Machines may differ. List all six classes, version constraints and checks.
- **“Needs the relevant libraries” or “supports mainstream systems.”** Name the dependencies, supported versions, lockfiles and probe commands.
- **“The external service just needs to be available.”** State its endpoint, protocol, authentication, timeout, health check and fallback. Verify connectivity, the contract and fault behavior.
- **Documentation with no three-way comparison.** CI must detect missing pins, missing installations and runtime version drift.
- **Isolation by convention alone.** “Stay out of this directory or network” supplies no evidence of enforcement. Test denials, credential protection and default network denial.
