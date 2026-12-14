# Following a request through the demand engine

> This reading guide traces the request path. It leaves signatures and symbol lists in the source, where they can evolve independently.

## Overview

A demand is a pluggable unit of business logic in `agent_common/demand_engine/data/demands/*.yaml`. Its `what` section describes the external promise and `how.do` combines service calls into a plan. The engine loads, routes and interprets structured statements without needing domain knowledge.

## From request to result

```
Frontend or caller
   │  demand_engine.run  {id, input}
   ▼
_route_run            Require a nonempty string id and an input object.
   │                  Invalid arguments raise ApiError bad_id / bad_input 400.
   ▼
Engine.arun_callable  (private/_engine.py)
   │  1. Look up the loaded demand by id.
   │  2. Interpret how.do in order. For each call, evaluate argument
   │     templates and invoke api.call.
   │  3. Gather the declared effects for runtime.apply to apply together.
   ▼
Target module route (such as cloud.profile_save)
   ▼
runtime.apply         Execute and measure writes, audit appends and file deletions.
```

The distinction between steps 2 and 3 matters. **A demand performs no I/O itself.** It can say to call A for a value x and then call B with x. `runtime.apply` performs the actual writes. The same demand supports execution and static inspection because the call names in `how.do` expose all dependencies.

## Loading executable YAML

`Engine._load` scans `data/demands/*.yaml`. Each record contains `what` for the external promise, `how` for the execution plan, `effects` for writes and `enabled`/`callable` for availability. A record with `inherit:` merges the parent's `what` into its semantic view. **Each demand always runs its own `how.do`.**

`_signature` fingerprints the entire file set so hot reload can decide whether to rebuild. After a demand YAML save, `notify_write` triggers reloading and marks dependent views (`_views_using`) dirty.

## Public routes registered in `setup()`

| Route | Behavior |
|---|---|
| `demand_engine.run` | Run one demand by ID with `{id, input}`. |
| `demand_engine.batch` | Run several peer demands in one round trip with `{calls:[{id,input}]}`. Each failure produces its own `{ok:false,code}` while the other calls continue. |
| `demand_engine.list` / `manifest` | Return the demand list and manifest summary. |
| `demand_engine.resolve` | Look up a specification by view key. |
| `demand_engine.views_index` / `view_spec` | Return the view index or an individual view specification. |
| `demand_engine.console` / `chrome` / `click_machine` | Return console data, shell specifications and the click state machine. |

A single console page can need several data sets. Over a public network, sending a separate request for each can add seconds. `batch` combines them in one round trip.

## Retiring a demand

Keep the **original ID** and turn the YAML into a tombstone with `enabled: false`, `callable: false`, `retired{reason, by, date}` and `migration`. The loader, QA gate, demand-to-test mapping and contract tests skip `enabled:false` during loading. Remove remaining routes at the same time. Retiring the code-docs family required removing two routes in `__init__.py`, nine private helpers and the `setup()` registration block to avoid a runtime NameError.

## Related gates

- `scripts/gate_demand_qa.py --clarify` checks whether the demand text covers all active questions.
- `scripts/gate_demand_qa.py --impl` checks for implementation drift against written answers using only the drift entries in verify.json.
- `scripts/gate_demand_tests.py` checks that every active demand has corresponding cases.
- `scripts/gate_coverage.py` checks line and branch coverage of the public API.

## Changing a demand

Update the external promise in `what` first, then the execution plan in `how.do`, then the implementation and tests. Reversing that order risks retrofitting the promise to the implementation or forcing the implementation to fit a stale promise. Either weakens the gates.
