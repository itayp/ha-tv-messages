// TV Messages card: type a message, pick TVs, send. Registered automatically
// by the TV Messages integration; add it from the dashboard card picker.

const CARD_VERSION = "0.1.0";

const STYLE = `
  ha-card { padding: 16px; }
  .header { font-size: 1.2em; font-weight: 500; margin-bottom: 12px; }
  textarea {
    width: 100%; box-sizing: border-box; min-height: 3.2em; resize: vertical;
    font: inherit; padding: 8px 10px; border-radius: 8px;
    border: 1px solid var(--divider-color); color: var(--primary-text-color);
    background: var(--card-background-color);
  }
  textarea:focus { outline: 2px solid var(--primary-color); border-color: transparent; }
  .tvs { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 0; }
  .tv {
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px;
    border-radius: 16px; border: 1px solid var(--divider-color); cursor: pointer;
    user-select: none;
  }
  .tv.off { opacity: 0.55; }
  .tv input { margin: 0; }
  .row { display: flex; align-items: center; gap: 12px; margin-top: 12px; }
  button {
    font: inherit; font-weight: 500; padding: 8px 20px; border: none;
    border-radius: 18px; cursor: pointer;
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  button:disabled { opacity: 0.5; cursor: default; }
  .status { flex: 1; color: var(--secondary-text-color); }
  .status.error { color: var(--error-color); }
  .status.ok { color: var(--success-color, var(--primary-text-color)); }
`;

async function loadInfo(hass) {
  try {
    return await hass.callWS({ type: "tv_messages/info" });
  } catch (err) {
    return { tvs: [], webhook_url: null, error: err.message || String(err) };
  }
}

class TvMessagesCard extends HTMLElement {
  setConfig(config) {
    this._config = { title: "Message the TV", ...config };
    if (this._hass) this._refresh();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._build();
      this._refresh();
    } else {
      this._updateOnOff();
    }
  }

  getCardSize() {
    return 3;
  }

  static getConfigElement() {
    return document.createElement("tv-messages-card-editor");
  }

  static getStubConfig() {
    return {};
  }

  async _refresh() {
    const info = await loadInfo(this._hass);
    const only = this._config.tvs;
    this._tvs = info.tvs.filter(
      (tv) => tv.supported && (!only || !only.length || only.includes(tv.entity_id))
    );
    this._error = info.error;
    this._checked = new Set(this._tvs.map((tv) => tv.entity_id));
    this._render();
  }

  _build() {
    this._root = this.attachShadow({ mode: "open" });
    this._root.innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
    this._tvs = [];
    this._checked = new Set();
  }

  _isOn(entityId) {
    const s = this._hass.states[entityId];
    return !!s && !["off", "standby", "unavailable", "unknown"].includes(s.state);
  }

  _render() {
    const card = this._root.querySelector("ha-card");
    const title = this._config.title;
    card.innerHTML = `
      ${title ? `<div class="header"></div>` : ""}
      <textarea placeholder="Type a message" rows="2"></textarea>
      <div class="tvs"></div>
      <div class="row">
        <div class="status"></div>
        <button>Send</button>
      </div>`;
    if (title) card.querySelector(".header").textContent = title;

    const tvBox = card.querySelector(".tvs");
    if (this._tvs.length > 1) {
      for (const tv of this._tvs) {
        const label = document.createElement("label");
        label.className = "tv";
        label.dataset.entity = tv.entity_id;
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = this._checked.has(tv.entity_id);
        box.addEventListener("change", () => {
          box.checked ? this._checked.add(tv.entity_id) : this._checked.delete(tv.entity_id);
        });
        const name = document.createElement("span");
        name.className = "name";
        label.append(box, name);
        tvBox.append(label);
      }
    } else {
      tvBox.style.display = "none";
    }

    this._text = card.querySelector("textarea");
    this._button = card.querySelector("button");
    this._status = card.querySelector(".status");
    this._button.addEventListener("click", () => this._send());
    this._text.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && !ev.shiftKey) {
        ev.preventDefault();
        this._send();
      }
    });
    if (this._error) this._setStatus(`TV Messages isn't available: ${this._error}`, "error");
    else if (!this._tvs.length) this._setStatus("No TVs set up in TV Messages.", "error");
    this._updateOnOff();
  }

  _updateOnOff() {
    if (!this._root) return;
    for (const label of this._root.querySelectorAll(".tv")) {
      const id = label.dataset.entity;
      const on = this._isOn(id);
      const tv = this._tvs.find((t) => t.entity_id === id);
      label.classList.toggle("off", !on);
      label.querySelector(".name").textContent = on ? tv.name : `${tv.name} (off)`;
    }
    if (this._tvs.length === 1 && this._status && !this._status.textContent) {
      if (!this._isOn(this._tvs[0].entity_id)) this._setStatus("The TV is off.", "");
    }
  }

  _setStatus(text, kind) {
    this._status.textContent = text;
    this._status.className = `status ${kind || ""}`;
  }

  async _send() {
    const message = this._text.value.trim();
    if (!message) {
      this._setStatus("Type a message first.", "error");
      return;
    }
    const tvs =
      this._tvs.length > 1 ? this._tvs.filter((t) => this._checked.has(t.entity_id)).map((t) => t.entity_id) : this._tvs.map((t) => t.entity_id);
    if (!tvs.length) {
      this._setStatus("Pick a TV.", "error");
      return;
    }
    this._button.disabled = true;
    this._setStatus("Sending…", "");
    try {
      const res = await this._hass.callWS({
        type: "call_service",
        domain: "tv_messages",
        service: "send",
        service_data: { message, tvs },
        return_response: true,
      });
      this._setStatus(res.response.summary, "ok");
      this._text.value = "";
    } catch (err) {
      this._setStatus(err.message || String(err), "error");
    } finally {
      this._button.disabled = false;
    }
  }
}

class TvMessagesCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) loadInfo(hass).then((info) => {
      this._info = info;
      this._render();
    });
  }

  _changed(config) {
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true })
    );
  }

  _render() {
    if (!this._config) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const tvs = (this._info && this._info.tvs) || [];
    const only = this._config.tvs || [];
    this.shadowRoot.innerHTML = `
      <style>
        label { display: block; margin: 8px 0; }
        input[type=text] { width: 100%; box-sizing: border-box; font: inherit; padding: 6px 8px; }
        .hint { color: var(--secondary-text-color); font-size: 0.9em; }
        code { word-break: break-all; }
      </style>
      <label>Title<br><input type="text" class="title"></label>
      <div>TVs on this card <span class="hint">(none ticked = all)</span></div>
      <div class="tvs"></div>
      <p class="hint webhook"></p>`;
    const title = this.shadowRoot.querySelector(".title");
    title.value = this._config.title ?? "Message the TV";
    title.addEventListener("change", () => this._changed({ ...this._config, title: title.value }));

    const box = this.shadowRoot.querySelector(".tvs");
    if (!tvs.length) box.textContent = this._info ? "No TVs set up in TV Messages." : "Loading…";
    for (const tv of tvs) {
      const label = document.createElement("label");
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = only.includes(tv.entity_id);
      cb.addEventListener("change", () => {
        const set = new Set(this._config.tvs || []);
        cb.checked ? set.add(tv.entity_id) : set.delete(tv.entity_id);
        const config = { ...this._config, tvs: [...set] };
        if (!config.tvs.length) delete config.tvs;
        this._changed(config);
      });
      label.append(cb, ` ${tv.name}${tv.supported ? "" : " (not supported)"}`);
      box.append(label);
    }
    if (this._info && this._info.webhook_url) {
      const p = this.shadowRoot.querySelector(".webhook");
      p.textContent = "Phone webhook URL (home Wi-Fi only, keep it private): ";
      const code = document.createElement("code");
      code.textContent = this._info.webhook_url;
      p.append(code);
    }
  }
}

if (!customElements.get("tv-messages-card")) {
  customElements.define("tv-messages-card", TvMessagesCard);
  customElements.define("tv-messages-card-editor", TvMessagesCardEditor);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "tv-messages-card")) window.customCards.push({
  type: "tv-messages-card",
  name: "TV Messages",
  description: "Type a message and show it on your TVs.",
  preview: false,
  documentationURL: "https://github.com/itayp/ha-tv-messages",
});
console.info(`%c TV-MESSAGES-CARD %c ${CARD_VERSION} `, "color:white;background:#03a9f4", "");
