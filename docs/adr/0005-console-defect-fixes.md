# ADR 0005 — Define acceptance for four console defects

Examples of interface text, error messages and requirement wording are translated. Consult the linked sources for literal matches.

**Adopted** on 2026-12-12.

Four console behaviors affected users. For each one, the team had to specify the expected behavior in a requirement before changing the implementation, then verify the result from the user's perspective.

## 1. Retired links silently opened the projects page

Opening `?view=code-doc` used to send the user to the projects page. [`demand_engine.resolve`](../../ai_new/modules/agent_common/demand_engine/__init__.py) now keeps the requested key in `view` and returns a notice in the same response.

- A requirement declaring `retired` and `view_key` yields `retired: {key, reason, migration, alternative, alternative_label}`.
- Any other unrecognized key yields `unknown: true`.

Both cases return HTTP 200. The frontend renders the explanation in place and preserves the URL. If no views are registered at all, the resolver cannot build the shell and returns HTTP 404 with `no_view`.

**Acceptance.** A retired link shows `This view has been retired` and a link to the alternative. An unknown view shows the `Unknown view` error page. Neither silently opens the projects page.

**Rejected.** A frontend retirement table would duplicate view names and embed business rules in the client. See the [architecture contract](../ARCHITECTURE.md).

## 2. An empty secretary queue looked like a read failure

The queue section in [view-project-detail](../../ai_new/modules/agent_common/demand_engine/data/demands/view-project-detail.yaml) separates `empty.text` (`No secretary queue yet`) from `error.text` (`Cannot read the secretary queue. Open it to inspect the entries.`). In `render.js`, `queueState()` returns `missing` when the source supplies no data and `empty` when it returns zero entries.

**Acceptance.** A queue with 0 entries shows `No secretary queue yet` and never `Read failed`. Only a failed fetch shows the failure message. Users can still open the queue in either case.

## 3. The page, gate and disk reported different requirement counts

The page once reported 206 requirements, the gate 201 and the disk scan 204. [`demand_engine.manifest`](../../ai_new/modules/agent_common/demand_engine/private/_engine.py) now supplies `status: active|retired|disabled` for each record and three totals in `counts`. The count line in [view-arch](../../ai_new/modules/agent_common/demand_engine/data/demands/view-arch.yaml) reads `Active X / Retired Y / Disabled Z (Total N)`.

**Acceptance.** Each figure has a clear meaning and `Active + Retired + Disabled = Total`. The decision assigned active, callable requirements to the gate and file counts to the disk scan. See [`docs/demand-counts.md`](../demand-counts.md).

**Current check.** In [gate_demand_qa.py](../../scripts/gate_demand_qa.py), `--impl` scans requirement YAML files, skips `enabled: false` and checks verification records. It does not filter on `callable: true`. Its denominator alone cannot establish how many requirements are callable.

**Rejected.** Filtering the manifest to active records would hide retirement history. Counting retired records in a gate intended to verify execution would undermine that check.

## 4. A cold first visit took 10 seconds

The login page used to wait for 350+ Shoelace chunks before `sl-input` hydrated. The page now uses native `input` and `button` elements with static fallback text and loads no Shoelace bundle. The console shows a CSS-only skeleton in `#view-body` on first paint.

**Acceptance.** Clear the HTTP cache and open the login page. Users must be able to type and submit as soon as the HTML arrives. The console must show its skeleton immediately and avoid a prolonged blank screen.

**Rejected.** A skeleton alone would leave the fields waiting for hydration and the first view taking 10 seconds. Preloading Shoelace would start downloads earlier without reducing the chunk count.

## Test changes

- [`scripts/verify_api_e2e.py::scenario_retired_view`](../../scripts/verify_api_e2e.py) previously expected the default page with `fallback_from`. It now expects the original `view` key and a `retired` or `unknown` marker.
- [test_console_view_notice.py](../../ai_new/modules/agent_test/private/test_console_view_notice.py) added checks for all four acceptance criteria.
