// ZTE Router Icons card: shows the router's login-page status icons in a dark bar.
// Auto-loaded by the zte_router_icons integration. Usage:
//   type: custom:zte-router-icons-card
//   background: "#3A4252"   # optional, defaults to the router's header colour
//   show_hidden: false      # optional, also show icons the router currently hides
//   align: right            # optional: left | center | right
const ORDER = ["sms", "voice", "wifi", "ethernet", "sim", "wan", "network_type", "signal"];

class ZteRouterIconsCard extends HTMLElement {
  setConfig(config) {
    this._config = { background: "#3A4252", show_hidden: false, align: "right", ...config };
    this._sig = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _items() {
    const items = [];
    for (const [entityId, st] of Object.entries(this._hass.states)) {
      const key = st.attributes.zte_icon;
      if (!key || !entityId.startsWith("sensor.")) continue;
      if (this._config.prefix && !entityId.startsWith(this._config.prefix)) continue;
      if (st.state === "unavailable") continue;
      if (!st.attributes.visible && !this._config.show_hidden) continue;
      items.push({ entityId, key, st });
    }
    return items.sort((a, b) => ORDER.indexOf(a.key) - ORDER.indexOf(b.key));
  }

  _render() {
    if (!this._config || !this._hass) return;
    const items = this._items();
    const sig = JSON.stringify(items.map((i) => [i.entityId, i.st.state, i.st.attributes]));
    if (sig === this._sig) return;
    this._sig = sig;

    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const justify = { left: "flex-start", center: "center", right: "flex-end" }[this._config.align] || "flex-end";
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
    const body = items.length
      ? items.map(({ entityId, st }) => {
          const a = st.attributes;
          const tip = esc(`${a.friendly_name}: ${a.tooltip || st.state}`);
          const inner = a.entity_picture
            ? `<img src="${esc(a.entity_picture)}" alt="${tip}">`
            : `<span class="txt">${esc(a.text || st.state)}</span>`;
          return `<div class="item" title="${tip}" data-entity="${esc(entityId)}">${inner}</div>`;
        }).join("")
      : `<span class="txt muted">ZTE router unavailable</span>`;

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { background: ${esc(this._config.background)}; overflow: hidden; }
        .bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: ${justify};
               gap: 5px; padding: 8px 12px; min-height: 40px; }
        .item { cursor: pointer; display: flex; align-items: center; justify-content: center;
                min-width: 40px; height: 33px; }
        .item img { width: 38px; height: 30px; display: block; }
        .txt { color: #fff; font-size: 18px; font-weight: bold; }
        .muted { opacity: .6; font-size: 14px; }
      </style>
      <ha-card><div class="bar">${body}</div></ha-card>`;

    this.shadowRoot.querySelectorAll(".item").forEach((el) =>
      el.addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("hass-more-info", {
          detail: { entityId: el.dataset.entity }, bubbles: true, composed: true,
        }));
      })
    );
  }

  getCardSize() { return 1; }
  static getStubConfig() { return {}; }
}

if (!customElements.get("zte-router-icons-card")) {
  customElements.define("zte-router-icons-card", ZteRouterIconsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "zte-router-icons-card",
    name: "ZTE Router Icons",
    description: "Status icons from the ZTE router login page.",
  });
}
