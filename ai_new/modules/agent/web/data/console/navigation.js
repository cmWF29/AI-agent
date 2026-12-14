import { LitElement, html } from "./assets/lit.js";

// Keep controls in light DOM so the shell's click dispatcher, audit and
// keyboard navigation see the same controls on desktop and mobile.
class HiveNavigation extends LitElement {
  static properties = { model: { attribute: false } };

  createRenderRoot() {
    this.replaceChildren();
    return this;
  }

  groupButton(group) {
    const icon = ({ "工作": "folder2", "资产": "book", "系统": "check-lg" })[group.name];
    const selected = group.name === this.model.group.name;
    return html`<sl-button variant="text" class=${selected ? "nav-group-btn on" : "nav-group-btn"}
      data-clk="nav_group" data-group=${group.name} aria-pressed=${String(selected)}
      data-ctl=${"ctl.nav_group." + ctlSlug(group.name)} data-ctl-state="idle">
      <span class="nav-group-main">
        <span class="nav-group-ico" aria-hidden="true">${icon
          ? html`<sl-icon name=${icon}></sl-icon>` : [...group.name][0]}</span>
        <span class="nav-group-label">${group.name || "全部页面"}</span>
        <em class="nav-group-count">${group.items.length}</em>
        <span class="nav-group-arrow" aria-hidden="true">›</span>
      </span>
    </sl-button>`;
  }

  pageButton(menu, tab = false) {
    const key = menuNavKey(menu);
    const label = (tab && menu.short) || menu.label || menu.key;
    const current = key === this.model.active;
    const name = TAB_ICON_BY_KEY[menu.key];
    return html`<sl-button variant="text"
      class=${(tab ? "tab" : "nav-leaf") + (current ? " on" : "")}
      data-clk="nav" data-nav=${key} aria-current=${current ? "page" : "false"}
      data-ctl=${"ctl.nav." + ctlSlug(label)} data-ctl-state="idle">
      ${tab ? html`<span class="tab-ico" aria-hidden="true">${name
        ? html`<sl-icon name=${name}></sl-icon>`
        : html`<span class="ico-ph">${[...String(label)][0]}</span>`}</span>
        <span class="tab-label">${label}</span>` : label}
    </sl-button>`;
  }

  render() {
    if (!this.model) return null;
    const { groups, group, tabs, pool } = this.model;
    if (this.id === "tabbar") return tabs.map(menu => this.pageButton(menu, true));
    if (this.id === "tab-config") {
      return html`<div class="tcfg-head">
        <b>${uiText("tab_config") || "底栏入口"}</b>
        <span class="muted">${uiText("tab_config_note") || "最多 5 个，侧栏始终保留全部入口"}</span>
      </div>
      <div class="tcfg-list">${pool.map(menu => html`<label class="tcfg-row">
        <sl-checkbox data-tab-key=${menu.key} .checked=${tabs.includes(menu)}
          @sl-change=${event => {
            const box = event.currentTarget;
            toggleTab(menu.key, box.checked);
            box.checked = activeTabKeys(NAV_MENUS).includes(menu.key);
          }}>${menu.label || menu.key}</sl-checkbox>
        <span class="muted">${menu.group}</span>
      </label>`)}</div>`;
    }
    return html`<div class="nav-primary">${groups.map(item => this.groupButton(item))}</div>
      <div class="nav-secondary">
        <div class="nav-sec-head">
          <sl-button variant="text" class="nav-back" data-clk="nav_group" data-nav-back="1"
            data-ctl="ctl.nav_group.返回" data-ctl-state="idle"
            title=${uiText("nav_all") || "全部分组"}>←</sl-button>
          <span>${group.name || "全部页面"}</span><em>${group.items.length}</em>
        </div>
        <div class="nav-items">${group.items.map(menu => this.pageButton(menu))}</div>
      </div>`;
  }
}

customElements.define("hive-navigation", HiveNavigation);
