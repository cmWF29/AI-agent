# ADR-0007 — Distinguish instants, numeric axes and counters

Examples of interface text, error messages and requirement wording are translated. Consult the linked sources for literal matches.

**Status** `accepted` on 2026-12-12 under D17.

The requirements author made this decision. Implementers may not redefine the categories on their own.

## Decision

1. **Instants** identify a specific moment, such as an occurrence, creation, update, expiry or deadline. Use ISO 8601 strings with the `+08:00` offset across modules, in external responses and on screen. For example, `2026-12-12T09:30:00+08:00` must reach the user without further timezone conversion by the frontend. Persistent records and audit ledgers retain epoch seconds for internal ordering and comparison only. Format the fields at the module route's output boundary with [`clock.iso_value` and `clock.iso_fields`](../../ai_new/modules/agent_common/clock/private/_clock.py). The same lease must have the same representation in lists, details and trees.
2. **Numeric axes** express relative quantities. A trace's `spans[].start` measures milliseconds from the start of the trace. Keep these fields numeric and skip ISO formatting.
3. **Counters** are monotonically increasing integers used to resolve conflicts. The fencing `epoch` is a version checked before a node writes. `nodes-renew` preserves both token and epoch (`keep token and epoch`). `nodes-fence-check` rejects writes with stale epochs.

## Exceptions to ISO formatting

Paths below are relative to the [requirement data directory](../../ai_new/modules/agent_common/demand_engine/data/).

| Field | Category | Requirements | Basis |
| --- | --- | --- | --- |
| `spans[].start` | Numeric axis, relative offset in milliseconds | `demands/trace-get.yaml` | The requirement specifies `start is a relative offset` and pairs it with `dur_ms`. |
| Fencing `epoch` | Counter, version checked before a write | `demands/nodes-renew.yaml`, `nodes-acquire.yaml`, `nodes-reassign.yaml`, `node-bind.yaml`, `nodes-fence-check.yaml` | Renewal preserves `epoch and token remain unchanged`. A stale write must fail under `reject stale writes from an expired epoch`. |
| File `mtime` | Filesystem metadata in epoch seconds | `demands/cloud-sync-plan.yaml`, `cloud-sync-run.yaml` | D14 requires direct comparison of epoch seconds, independent of the display timezone. |

Each affected requirement must record the exemption in `how.io` using the rule `a non-time value exempt from timezone conversion` (outside the scope of display time and timezone conversion). An entry in this table alone is insufficient.

**Current gap.** [nodes-fence-check.yaml](../../ai_new/modules/agent_common/demand_engine/data/demands/nodes-fence-check.yaml) promises to reject stale writes and passes `epoch` to `nodes.fence_check`. Its `how` block lacks the required `io` exemption.

## Review criteria

- If the requirement uses terms such as `UTC`, `local time`, `timestamp` or `ts` without specifying the ISO representation, flag a gap and return it to the requirements author.
- If it treats `epoch` as a display instant, as in `display epoch seconds as local time`, flag a conflict. Specify an ISO instant field and a separate epoch metadata field.
- For a new field, ask whether it identifies a moment. If it does, use ISO. For a relative quantity, use a numeric axis. For a version used only to resolve conflicts, use a counter. Add either of the latter two to the exception table.

## Revision history

- 2026-12-12 — First issued after D17. Incorporated the D14 rule for `mtime` into the exception table.
- 2026-12-13 — [Renumbered to 0007](README.md) to resolve a collision with 0001.
