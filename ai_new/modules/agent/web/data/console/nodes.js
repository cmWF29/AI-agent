import { LitElement, html } from "./assets/lit.js";

function token() {
  return localStorage.getItem("ai_new_token") ||
    (document.cookie.match(/hive_token=([^;]+)/) || [])[1] || "";
}

async function rpc(route, payload) {
  const resp = await fetch("/api/rpc/" + route.replace(".", "/"), {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Auth-Token": token() },
    body: JSON.stringify(payload || {})
  });
  const text = await resp.text();
  let body;
  try { body = JSON.parse(text); } catch (e) { body = { ok: false, error: "Invalid response format" }; }
  if (!resp.ok || !body.ok) throw new Error(body.error || body.code || "Request failed");
  return body.result || {};
}

const labels = {
  entry: "Entry", executor: "Executor", held: "Assigned", alive: "Online",
  released: "Released", offline: "Offline", dead: "Offline", failed: "Failed",
  verified: "Verified", ok: "Healthy", completed: "Complete", pending: "Pending"
};

function badge(value) {
  const variant = ["alive", "verified", "ok", "completed"].includes(value) ? "success"
    : ["held", "entry"].includes(value) ? "primary"
    : ["failed", "offline", "dead"].includes(value) ? "danger" : "neutral";
  return html`<sl-badge variant=${variant} title=${value || ""}>${labels[value] || value || "—"}</sl-badge>`;
}

const tables = [
  {
    key: "nodes", route: "nodes.nodes_view", title: "Nodes", empty: "No nodes",
    columns: ["Node", "Type", "Address", "Transport", "Health", "Running", "Assigned projects"],
    cells: n => [n.id, badge(n.role),
      html`${n.endpoint_masked || "—"} ${n.public_exposed ? "" : html`<small>Private network only</small>`}`,
      n.transport, badge(n.health), n.load?.running, (n.projects || []).join("、") || "—"]
  },
  {
    key: "assignments", route: "nodes.assignments", title: "Project assignments", empty: "No assignments",
    columns: ["Project", "Node", "Epoch", "Status", "Tier", "Expires"],
    cells: a => [a.project, a.node, a.epoch, badge(a.state), a.tier, a.expires_at]
  },
  {
    key: "backups", route: "nodes.backups", title: "Backup status", empty: "No backups",
    columns: ["Project", "Snapshot", "Verification", "Entries"],
    cells: b => [b.project, b.snapshot_id, badge(b.state), (b.entries || []).length]
  },
  {
    key: "migrations", route: "nodes.migrations", title: "Migration history", empty: "No migrations",
    columns: ["Project", "From", "To", "Reason", "Epoch", "Status", "Time"],
    cells: m => [m.project, m.from_node, m.to_node || "—", m.reason, m.epoch, badge(m.state), m.migrated_at]
  }
];

class HiveNodes extends LitElement {
  static properties = {
    sections: { state: true }, lookingUp: { state: true }, message: { state: true }
  };

  constructor() {
    super();
    this.sections = {};
    this.lookingUp = false;
    this.message = "";
  }

  createRenderRoot() {
    this.replaceChildren();
    return this;
  }

  firstUpdated() {
    for (const table of tables) this.load(table);
  }

  async load({ key, route }) {
    this.sections = { ...this.sections, [key]: null };
    try {
      const result = await rpc(route);
      this.sections = { ...this.sections, [key]: { rows: result[key] || [] } };
    } catch (err) {
      this.sections = { ...this.sections, [key]: { error: err.message } };
    }
  }

  async lookup() {
    if (this.lookingUp) return;
    const input = this.querySelector("#project-lookup");
    const project = input.value.trim();
    if (!project) {
      this.message = "Enter a project name";
      input.focus();
      return;
    }
    this.lookingUp = true;
    this.message = "Looking up project…";
    try {
      const { assignment } = await rpc("nodes.project_node", { project });
      this.message = assignment
        ? `Assigned node: ${assignment.node} (${labels[assignment.state] || assignment.state} · Tier ${assignment.tier})`
        : "No node is assigned to this project";
    } catch (err) {
      this.message = "Lookup failed: " + err.message;
    } finally {
      this.lookingUp = false;
    }
  }

  section(table) {
    const { key, title, columns, cells, empty } = table;
    const result = this.sections[key];
    const rows = result?.rows;
    return html`<section id=${key} aria-busy=${String(!result)} aria-labelledby=${key + "-title"}>
      <h2 id=${key + "-title"}>${title} <span>${rows?.length}</span></h2>
      <table aria-label=${title}>
        <thead><tr>${columns.map(label => html`<th scope="col">${label}</th>`)}</tr></thead>
        <tbody id=${key + "-body"}>
          ${rows?.length ? rows.map(row => html`<tr>${cells(row).map((cell, i) =>
            html`<td data-label=${columns[i]}>${cell ?? "—"}</td>`)}</tr>`)
          : html`<tr><td colspan=${columns.length} role="status">
            ${result?.error ? html`<span class="error">Could not load data: ${result.error}</span>
              <sl-button size="small" @click=${() => this.load(table)}>Retry</sl-button>`
              : result ? empty : "Loading…"}
          </td></tr>`}
        </tbody>
      </table>
    </section>`;
  }

  render() {
    return html`<div class="lookup">
      <sl-input id="project-lookup" label="Find a project assignment" placeholder="Enter a project name"
        ?readonly=${this.lookingUp} @sl-input=${() => { this.message = ""; }}
        @keydown=${e => { if (e.key === "Enter" && !e.isComposing) this.lookup(); }}></sl-input>
      <sl-button id="lookup-btn" variant="primary" ?loading=${this.lookingUp}
        @click=${this.lookup}>Look up</sl-button>
      <span role="status" id="lookup-result">${this.message}</span>
    </div>
    ${tables.map(table => this.section(table))}`;
  }
}

customElements.define("hive-nodes", HiveNodes);
