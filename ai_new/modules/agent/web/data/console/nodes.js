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
  try { body = JSON.parse(text); } catch (e) { body = { ok: false, error: "响应格式无效" }; }
  if (!resp.ok || !body.ok) throw new Error(body.error || body.code || "请求失败");
  return body.result || {};
}

const labels = {
  entry: "入口", executor: "执行", held: "已分配", alive: "在线",
  released: "已释放", offline: "离线", dead: "离线", failed: "失败",
  verified: "已校验", ok: "正常", completed: "完成", pending: "等待中"
};

function badge(value) {
  const variant = ["alive", "verified", "ok", "completed"].includes(value) ? "success"
    : ["held", "entry"].includes(value) ? "primary"
    : ["failed", "offline", "dead"].includes(value) ? "danger" : "neutral";
  return html`<sl-badge variant=${variant} title=${value || ""}>${labels[value] || value || "—"}</sl-badge>`;
}

const tables = [
  {
    key: "nodes", route: "nodes.nodes_view", title: "节点", empty: "暂无节点",
    columns: ["节点", "类型", "地址", "传输", "健康", "在跑", "持有项目"],
    cells: n => [n.id, badge(n.role),
      html`${n.endpoint_masked || "—"} ${n.public_exposed ? "" : html`<small>仅内网</small>`}`,
      n.transport, badge(n.health), n.load?.running, (n.projects || []).join("、") || "—"]
  },
  {
    key: "assignments", route: "nodes.assignments", title: "项目归属", empty: "暂无分配",
    columns: ["项目", "节点", "Epoch", "状态", "档位", "过期时间"],
    cells: a => [a.project, a.node, a.epoch, badge(a.state), a.tier, a.expires_at]
  },
  {
    key: "backups", route: "nodes.backups", title: "备份状态", empty: "暂无备份",
    columns: ["项目", "快照", "校验", "条目"],
    cells: b => [b.project, b.snapshot_id, badge(b.state), (b.entries || []).length]
  },
  {
    key: "migrations", route: "nodes.migrations", title: "迁移记录", empty: "暂无迁移记录",
    columns: ["项目", "从节点", "到节点", "原因", "Epoch", "状态", "时间"],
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
      this.message = "请输入项目名称";
      input.focus();
      return;
    }
    this.lookingUp = true;
    this.message = "正在查询…";
    try {
      const { assignment } = await rpc("nodes.project_node", { project });
      this.message = assignment
        ? `归属节点：${assignment.node}（${labels[assignment.state] || assignment.state} · 档位 ${assignment.tier}）`
        : "该项目无归属节点";
    } catch (err) {
      this.message = "查询失败：" + err.message;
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
            ${result?.error ? html`<span class="error">加载失败：${result.error}</span>
              <sl-button size="small" @click=${() => this.load(table)}>重试</sl-button>`
              : result ? empty : "正在加载…"}
          </td></tr>`}
        </tbody>
      </table>
    </section>`;
  }

  render() {
    return html`<div class="lookup">
      <sl-input id="project-lookup" label="查询项目归属" placeholder="输入项目名称"
        ?readonly=${this.lookingUp} @sl-input=${() => { this.message = ""; }}
        @keydown=${e => { if (e.key === "Enter" && !e.isComposing) this.lookup(); }}></sl-input>
      <sl-button id="lookup-btn" variant="primary" ?loading=${this.lookingUp}
        @click=${this.lookup}>查询</sl-button>
      <span role="status" id="lookup-result">${this.message}</span>
    </div>
    ${tables.map(table => this.section(table))}`;
  }
}

customElements.define("hive-nodes", HiveNodes);
