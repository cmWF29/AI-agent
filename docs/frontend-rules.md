# Console frontend rules

These rules cover `ai_new/modules/agent/web/data/console/**` and the view specifications in `ai_new/modules/agent_common/demand_engine/data/console.yaml` and the adjacent `demands/*.yaml` files. The console uses native HTML, CSS and JavaScript with no build step. It ships its component library locally and needs no CDN at runtime. See the [architecture contract](ARCHITECTURE.md) for how the renderer consumes view specifications.

## 1. Shoelace 2.15.1 (MIT)

Use Shoelace Web Components for interactive controls. Keep `shoelace.js`, `themes/light.css`, `themes/dark.css`, the required subset of `assets/icons/`, `SHOELACE-LICENSE.md` and `ICONS-LICENSE.md` in `console/assets/shoelace/`.

| Control | Required component |
| --- | --- |
| Button | `sl-button` |
| Icon button | `sl-icon-button` |
| Dialog | `sl-dialog` |
| Drawer | `sl-drawer` |
| Tabs | `sl-tab-group` / `sl-tab` / `sl-tab-panel` |
| Badge | `sl-badge` |
| Input | `sl-input` |
| Dropdown | `sl-select` / `sl-option` |
| Switch | `sl-switch` |
| Tooltip | `sl-tooltip` |
| Collapsible section | `sl-details` |
| Loading indicator | `sl-spinner` |

- Map `--fg`, `--bg`, `--card`, `--line`, `--line-2`, `--fg-2`, `--accent`, `--ok`, `--warn` and `--danger` to the corresponding `--sl-*` theme variables. Follow `prefers-color-scheme` for dark mode. Do not add a manual switch.
- Commit only icons in use. Check `assets/icons/` before adding a missing icon.
- Keep the console's own styles for layout, cards, tables and DAG containers. The inline `<style>` in `manage.html` serves as `console.css`.

### Prohibited changes

- Do not recreate library controls with `.btn`, `.modal`, `.drawer`, `.tab`, custom backdrops, drawers or tab implementations. Replace legacy controls one page at a time.
- Wire up events with each replacement. Preserve keyboard handling, focus states and accessibility. Do not invent a `data-*` protocol to bypass the component API.
- Never load scripts or styles from a CDN at runtime. Vendor new component assets in `assets/shoelace/` first.

## 2. Copy that names the object or action

### Phrases and patterns to avoid

- Remove introductory filler such as `This page is for…`, `Here are…`, `Note:…`, `Please note…`, `Here you can…` and `This feature aims to…`.
- Avoid empty promotional words such as `smart`, `one-click` and `brand new`. Avoid exclamation marks in any script.
- Keep backend field definitions, requirement descriptions and implementation rationale out of the page body. Put necessary explanations in an `sl-tooltip` or help drawer.
- Give the page and each section distinct headings. Describe an empty state in a single sentence.

### Length limits

- Use 2–6 characters per button label.
- Limit each help message to 40 characters.
- Use one sentence per empty state.

### Consistent terminology

These English equivalents describe the preferred console terms. Inspect the current view for exact labels.

| Use | Avoid as aliases |
| --- | --- |
| Public / Project | public space, project space |
| Ticket | record, task order, issue |
| Role | persona, position |
| Demand | work item, requirement |
| State machine | workflow, transition diagram |
| Knowledge base | knowledge, entry library |
| Deliverable | output, attachment, artifact |

## 3. Layout across devices

- Use multiples of 4 or 8 for spacing (4, 8, 12, 16, 20, 24). Keep cards at the same level equal in height and type size.
- Prevent horizontal scrolling at 360px. Truncate long text and provide a tooltip. Stack table rows as cards on narrow screens.
- Keep zooming and dragging within the graph container so the page stays at its original scale.
- Use the existing `foldBox` / `foldAttr` protocol for collapsible content. Do not add another marker.

## 4. Keep lists scannable and remove filler

- A list card shows the title, status, count, up to two lines of metadata and actions. Move paths, creation times and recent activity to the detail view. Put longer explanations behind a help button, popover or drawer.
- Limit each section note to one line giving a count or current state. Avoid repeating the heading or using `This is……` or `You can……`.
- Use solid colors for brand marks. Avoid gradients, glows and decorative shadows.
- Users must be able to open help, close it and return to where they were. Keep the entry point accessible without hovering.
- Run [the L0 frontend gate](../scripts/gate_frontend.py) first after a page change. It checks static properties including the two-line limit on grid metadata, 24 visible characters for grid section notes, 32 for deck card notes and restrictions on brand styling. Check interaction and layout in the browser as well.

## 5. Acceptance commands

Run these commands from the repository root in an isolated test environment.

```bash
# 1. Start the stub on port 8787 and confirm HTTP 200.
AI_NEW_STUB=1 setsid nohup python3 agent_start.py > /tmp/srv8787.log 2>&1 < /dev/null &
curl -s http://127.0.0.1:8787/api/health/live

# 2. Check the pages.
CHROME=/usr/local/bin/chromium python3 scripts/verify_ui.py http://127.0.0.1:8787

# 3. After DOM changes, rescan before reconciling the inventory with --check.
python3 scripts/ui_inventory.py http://127.0.0.1:8787
python3 scripts/ui_inventory.py --check

# 4. Run the full set of checks listed for this review.
for g in gate_inventory gate_ops gate_screens gate_controls gate_copy gate_frontend \
         gate_views gate_demand_tests gate_wiring gate_deadcode; do
  python3 scripts/$g.py
done
```

Check every changed page at desktop width 1440px and mobile width 390px. Require `document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1`, a visible body element count above the applicable threshold, zero `pageerror` events and zero console errors. [verify_ui.py](../scripts/verify_ui.py) uses a 1100 × 1000 viewport and records `pageerror`. Verify the other widths, element counts and console errors separately. Register every new control in `console.yaml` under `controls` or `gate_controls` will fail.

Run `python3 scripts/verify_controls.py http://127.0.0.1:8787` for real clicks. Reload the page before clicking each safe control, check `data-ctl`, click type and state value, and report unexpected navigation and page exceptions.
