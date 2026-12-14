# ADR 0002 — Align the Python runtime minimum with local development and CI

**Adopted**

## Context

Contract O11 requires startup to fail immediately on an unsupported interpreter. The new guard in [agent_start.py](../../agent_start.py) set `MIN_PYTHON = (3, 13)`. The environments had fallen out of sync.

- [`.python-version`](../../.python-version) pinned developer machines and tools to 3.11.
- Nine settings in `.github/workflows/*.yml` specified `python-version: "3.11"`.
- The deployed VPS ran Ubuntu 20.04 with only Python 3.8. At the time, deadsnakes offered no 3.13 build for focal.

A passing run on 3.11 gave no evidence that the application worked on its declared runtime. The VPS lacked even 3.11.

## Decision

1. **Keep Python 3.13 as the sole minimum.** O11 requires startup to fail and report the minimum version. The [platform contract](../../ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml), question bank and gate for answer structure already captured that criterion. Installation convenience cannot lower the minimum.
2. Set `.python-version` and all 9 CI `python-version` settings in scope to `3.13`. Use that same Python version for development, CI and both deployment hosts.
3. On the VPS, install a prebuilt CPython distribution from **python-build-standalone** in `/opt/python313`. Leave the distribution's `python3` intact. On Windows, use winget to install Python 3.13 for the current user in `%LOCALAPPDATA%\Programs\Python\Python313`. Keeping each system interpreter intact protects other services on the host.

## Consequences

CI exercises the production Python version. CI images must fetch 3.13, with a cold cache on the first run. Older distributions whose system Python falls below the minimum need a separate interpreter.

`.python-version` specifies the development and CI version. The runtime minimum comes from `agent_start.MIN_PYTHON` and the dependency baseline in `platform-contract.yaml`. Change them together.

The nine settings were the scope of the original change. The [current workflows](../../.github/workflows/) also pin 3.13.

## Rejected alternatives

- **Lower `MIN_PYTHON` to 3.11.** Avoiding one installation on the VPS would weaken the contract to suit the environment. The O11 questions had never covered 3.11 as the minimum.
- **Upgrade the VPS to Ubuntu 24.04.** Replacing the distribution carried disproportionate risk for a single interpreter.
- **Keep CI on 3.11 and use 3.13 locally.** Both environments could pass different checks, defeating the goal of equivalent local and CI gates.
