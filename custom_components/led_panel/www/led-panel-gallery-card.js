/* LED Panel gallery card — part of the ha-led-panel integration.
 * Plain JS, no build step. Data comes from the led_panel/subscribe websocket command. */

const DEFAULT_TOPIC_ORDER = ["nature", "patterns", "motion", "info", "tools"];
const TOPIC_LABELS = { motion: "Space" };
const OTHER = "other";
const PEEK_PX = 28;
const GAP_PX = 12;
const PENDING_TIMEOUT_MS = 120000;
const URL_REUSE_MS = 12 * 3600 * 1000; // signed URLs live 24 h

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = (s) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

const STYLE = `
:host { display: block; }
ha-card { display: block; overflow: hidden; color: var(--primary-text-color); }
* { box-sizing: border-box; }
button { font: inherit; color: inherit; background: none; border: 0; padding: 0; margin: 0; cursor: pointer; text-align: inherit; }
button:disabled { cursor: default; }
button:focus-visible, a:focus-visible, select:focus-visible, input:focus-visible {
  outline: 2px solid var(--primary-color); outline-offset: 2px; }
ha-icon { --mdc-icon-size: 20px; display: inline-flex; }

.head { display: flex; align-items: center; gap: 12px; padding: 14px 16px; }
.round { width: 40px; height: 40px; border-radius: 50%; flex: none; display: grid; place-items: center;
  background: var(--secondary-background-color); color: var(--secondary-text-color); }
.round.on { background: color-mix(in srgb, var(--primary-color) 18%, transparent); color: var(--primary-color); }
.titles { flex: 1; min-width: 0; }
.title { font-size: 16px; font-weight: 500; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.status { font-size: 13px; color: var(--secondary-text-color); line-height: 1.3; }
.seg { display: inline-flex; border: 1px solid var(--divider-color); border-radius: 18px; overflow: hidden; flex: none; }
.seg button { min-height: 36px; min-width: 52px; padding: 0 14px; font-size: 13px; font-weight: 500;
  color: var(--secondary-text-color); text-align: center; }
.seg button[aria-pressed="true"] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.seg button:focus-visible { outline-offset: -2px; }

.now { display: flex; align-items: center; gap: 14px; padding: 12px 16px; border-top: 1px solid var(--divider-color); }
.thumb { width: 112px; height: 84px; border-radius: 6px; background: #000; flex: none; overflow: hidden;
  display: grid; place-items: center; }
.thumb.dim img { opacity: .4; }
.thumb img, .img img { width: 100%; height: 100%; object-fit: cover; image-rendering: pixelated; display: block; }
.nop { font-size: 12px; color: #9aa0a6; text-align: center; padding: 4px; }
.nowinfo { flex: 1; min-width: 0; }
.label { font-size: 11px; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
.nowname { font-size: 18px; font-weight: 500; line-height: 1.3; margin-bottom: 8px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.btns { display: flex; gap: 8px; flex-wrap: wrap; }
.btn { min-height: 40px; min-width: 40px; border-radius: 20px; border: 1px solid var(--divider-color);
  display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 0 10px; font-size: 14px; font-weight: 500; }
.btn.text { padding: 0 14px 0 10px; }
.btn:disabled { opacity: .4; }
.btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: transparent; }

.tabs { display: flex; overflow-x: auto; border-top: 1px solid var(--divider-color); border-bottom: 1px solid var(--divider-color);
  padding: 0 8px; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab { flex: none; min-height: 44px; padding: 0 14px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color);
  border-bottom: 2px solid transparent; margin-bottom: -1px; }
.tab[aria-selected="true"] { color: var(--primary-text-color); border-bottom-color: var(--primary-color); }
.tab:focus-visible { outline-offset: -2px; }

.scroller { overflow-y: auto; padding: 14px 16px 4px; scrollbar-width: thin; overscroll-behavior: contain; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: ${GAP_PX}px; padding: 3px 3px 0; }
.tile { position: relative; min-width: 0; }
.tile .start { display: block; width: 100%; }
.img { position: relative; aspect-ratio: 4 / 3; background: #000; border-radius: 6px; overflow: hidden;
  display: grid; place-items: center; }
.tile.running .img { box-shadow: 0 0 0 2px var(--primary-color); }
.tile.starting .img { animation: pulse 1.2s ease-in-out infinite; }
.tile.starting .img::after { content: ""; position: absolute; width: 22px; height: 22px; border-radius: 50%;
  border: 3px solid rgba(255,255,255,.35); border-top-color: #fff; animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes pulse { 0%,100% { box-shadow: 0 0 0 2px var(--primary-color); } 50% { box-shadow: 0 0 0 2px transparent; } }
.name { display: flex; align-items: center; gap: 6px; min-height: 32px; padding: 6px 2px 0; font-size: 14px; }
.name span.t { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--primary-color); flex: none; }
.cfg { position: absolute; top: 6px; right: 6px; width: 36px; height: 36px; border-radius: 50%;
  background: rgba(0,0,0,.55); color: #fff; display: grid; place-items: center; }
.cfg:focus-visible { outline-color: #fff; }
.pick { position: relative; display: flex; align-items: center; margin: -2px 0 0; color: var(--secondary-text-color); }
.pick select { appearance: none; -webkit-appearance: none; width: 100%; min-width: 0; height: 28px; border: 0; border-radius: 4px;
  background: transparent; color: inherit; font: inherit; font-size: 13px; padding: 0 22px 0 2px; cursor: pointer;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pick select:hover { color: var(--primary-text-color); }
.pick select:focus-visible { outline: 2px solid var(--primary-color); }
.pick select option { color: var(--primary-text-color); background: var(--card-background-color, #fff); }
.pick ha-icon { position: absolute; right: 0; --mdc-icon-size: 18px; pointer-events: none; }
.empty { padding: 28px 16px; text-align: center; color: var(--secondary-text-color); font-size: 14px; }

.sethead { display: flex; align-items: center; gap: 10px; padding: 8px 12px 8px 4px; border-top: 1px solid var(--divider-color); }
.sethead .back { width: 44px; height: 44px; display: grid; place-items: center; border-radius: 50%; }
.sethead .nm { flex: 1; font-size: 16px; font-weight: 500; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sethead .thumb { width: 48px; height: 36px; }
.setbody { padding: 4px 16px 0; flex: 1 1 auto; min-height: 0; max-height: 360px; overflow-y: auto; scrollbar-width: thin; }
.row { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 6px 0; border-bottom: 1px solid var(--divider-color); }
.row .rl { flex: 1; min-width: 0; font-size: 14px; }
.row .rc { flex: 1.2; min-width: 0; display: flex; align-items: center; gap: 8px; justify-content: flex-end; }
.row input[type=range] { flex: 1; min-width: 0; accent-color: var(--primary-color); height: 36px; }
.row .val { min-width: 36px; text-align: right; font-size: 13px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
.row select, .row input[type=text] { width: 100%; min-height: 36px; font: inherit; color: var(--primary-text-color);
  background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 6px; padding: 0 8px; }
.row input[type=checkbox] { width: 22px; height: 22px; accent-color: var(--primary-color); }
.link { display: block; padding: 14px 0 6px; font-size: 14px; color: var(--primary-color); text-decoration: none; }
.link:hover { text-decoration: underline; }
.note { padding: 18px 0; font-size: 14px; color: var(--secondary-text-color); }
.setfoot { padding: 10px 16px 16px; margin-top: auto; }
.setfoot .btn { width: 100%; min-height: 44px; border-radius: 22px; }
`;

class LedPanelGalleryCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { title: "LED Wall", rows: 2, topics: null };
    this._hass = null;
    this._data = null;
    this._error = null;
    this._topic = null;
    this._settingsKey = null;
    this._pending = null; // {key, at}
    this._lastKey = null;
    this._urlCache = {};
    this._picked = {};
    this._unsub = null;
    this._conn = null;
    this._subscribing = false;
    this._wantSub = false;
    this._sig = {};
    this._ctl = null; // settings controls {eids, updaters}
    this._ro = null;
    this._built = false;
  }

  static getStubConfig() { return {}; }

  setConfig(config) {
    this._config = { title: "LED Wall", rows: 2, topics: null, ...(config || {}) };
    this._sig = {};
    this._render();
  }

  getCardSize() { return 8; }
  // no `rows`: the sections view then sizes the card to its content instead of a fixed height
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  set hass(hass) {
    this._hass = hass;
    if (this._wantSub && hass.connection && hass.connection !== this._conn) this._subscribe();
    if (this._settingsKey) this._updateSettings();
  }

  connectedCallback() {
    this._wantSub = true;
    this._ensureBuilt();
    if (this._hass && this._hass.connection) this._subscribe();
    if (!this._ro && typeof ResizeObserver !== "undefined") {
      this._ro = new ResizeObserver(() => this._fitGallery());
      const g = this.shadowRoot.querySelector(".scroller");
      if (g) this._ro.observe(g);
    }
    this._render();
  }

  disconnectedCallback() {
    this._wantSub = false;
    this._unsubscribe();
    if (this._ro) { this._ro.disconnect(); this._ro = null; }
  }

  // ---- data subscription ------------------------------------------------

  async _subscribe() {
    if (this._subscribing) return;
    this._unsubscribe();
    const conn = this._hass.connection;
    this._conn = conn;
    this._subscribing = true;
    try {
      const unsub = await conn.subscribeMessage((snap) => this._onSnapshot(snap), { type: "led_panel/subscribe" });
      if (!this._wantSub || this._conn !== conn) unsub();
      else this._unsub = unsub;
      this._error = null;
    } catch (e) {
      this._error = (e && e.message) || "LED Panel integration not available";
      this._conn = null;
      this._render();
    } finally {
      this._subscribing = false;
    }
  }

  _unsubscribe() {
    if (this._unsub) { try { this._unsub(); } catch (_) { /* connection gone */ } }
    this._unsub = null;
    this._conn = null;
  }

  _onSnapshot(snap) {
    const now = Date.now();
    for (const t of snap.tiles || []) {
      if (!t.preview_url) continue;
      const c = this._urlCache[t.key];
      if (c && c.hash === t.preview_hash && now - c.at < URL_REUSE_MS) t.preview_url = c.url;
      else this._urlCache[t.key] = { hash: t.preview_hash, url: t.preview_url, at: now };
    }
    this._data = snap;
    const cur = snap.current || {};
    const curKey = cur.program ? this._key(cur.program, cur.subprogram) : null;
    if (curKey && snap.status === "RUNNING") this._lastKey = curKey;
    if (this._pending) {
      const done = snap.status === "ERROR" || (curKey === this._pending.key && snap.status === "RUNNING")
        || now - this._pending.at > PENDING_TIMEOUT_MS;
      if (done) this._pending = null;
    }
    this._render();
  }

  // ---- helpers ----------------------------------------------------------

  _key(p, s) {
    if (s && this._data && (this._data.tiles || []).some((t) => t.key === p && t.options)) return p;
    return s ? `${p}/${s}` : p;
  }
  // option picked on a picker tile: the user's choice, else what runs, else the first
  _choice(t) {
    if (!t.options || !t.options.length) return t.subprogram;
    const ids = t.options.map((o) => o.id);
    const mine = this._picked[t.key];
    if (mine && ids.includes(mine)) return mine;
    const cur = this._data && this._data.current;
    if (cur && cur.program === t.program && ids.includes(cur.subprogram)) return cur.subprogram;
    return ids[0];
  }
  _tile(key) { return key && this._data ? (this._data.tiles || []).find((t) => t.key === key) : null; }
  _call(domain, service, data) {
    if (!this._hass) return Promise.resolve();
    return this._hass.callService(domain, service, data || {});
  }

  _topics() {
    const tiles = (this._data && this._data.tiles) || [];
    const present = new Set(tiles.map((t) => t.topic || OTHER));
    if (Array.isArray(this._config.topics) && this._config.topics.length) {
      const out = this._config.topics.filter((t) => t && present.has(t.id)).map((t) => ({ id: t.id, name: t.name || cap(t.id) }));
      const known = new Set(out.map((t) => t.id));
      for (const id of present) if (!known.has(id)) out.push({ id, name: id === OTHER ? "Other" : cap(id) });
      return out;
    }
    const ids = DEFAULT_TOPIC_ORDER.filter((t) => present.has(t));
    const rest = [...present].filter((t) => !DEFAULT_TOPIC_ORDER.includes(t) && t !== OTHER).sort();
    ids.push(...rest);
    if (present.has(OTHER)) ids.push(OTHER);
    return ids.map((id) => ({ id, name: id === OTHER ? "Other" : TOPIC_LABELS[id] || cap(id) }));
  }

  _statusText() {
    const s = this._data && this._data.status;
    if (!this._data) return this._error ? "Unavailable" : "Connecting…";
    switch (s) {
      case "RUNNING": return "On · playing";
      case "IDLE": case "STOPPING": return "On · idle";
      case "POWERING_ON": case "STARTING": return "Starting…";
      case "SHUTTING_DOWN": return "Shutting down…";
      case "ERROR": return "Error";
      case "OFF": return "Off";
      default: return "Waiting for panel…";
    }
  }

  // ---- rendering --------------------------------------------------------

  _ensureBuilt() {
    if (this._built) return;
    this._built = true;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        <div class="head"></div>
        <div class="now"></div>
        <div class="main"></div>
      </ha-card>`;
    this.shadowRoot.addEventListener("click", (e) => this._onClick(e));
    this.shadowRoot.addEventListener("change", (e) => this._onPick(e));
  }

  _render() {
    if (!this._built) { if (!this.isConnected) return; this._ensureBuilt(); }
    this._renderHead();
    this._renderNow();
    this._renderMain();
  }

  _set(el, sigName, html) {
    if (this._sig[sigName] === html) return false;
    this._sig[sigName] = html;
    el.innerHTML = html;
    return true;
  }

  _renderHead() {
    const d = this._data;
    const power = !!(d && d.power);
    const html = `
      <div class="round ${power ? "on" : ""}"><ha-icon icon="mdi:television"></ha-icon></div>
      <div class="titles"><div class="title">${esc(this._config.title)}</div><div class="status">${esc(this._statusText())}</div></div>
      <div class="seg" role="group" aria-label="Power">
        <button data-act="power-on" aria-pressed="${power}" ${d ? "" : "disabled"}>On</button>
        <button data-act="power-off" aria-pressed="${d ? !power : false}" ${d ? "" : "disabled"}>Off</button>
      </div>`;
    this._set(this.shadowRoot.querySelector(".head"), "head", html);
  }

  _renderNow() {
    const d = this._data;
    const running = !!d && d.status === "RUNNING";
    const cur = d && d.current && d.current.program ? this._key(d.current.program, d.current.subprogram) : null;
    const key = cur || this._lastKey;
    const tile = this._tile(key);
    const starting = d && (d.status === "STARTING" || d.status === "POWERING_ON");
    let label = "Stopped";
    if (running && tile) label = "Now playing";
    else if (starting) label = "Starting";
    else if (tile) label = "Last played";
    let name = tile ? tile.name : "Nothing playing";
    if (tile && tile.options && d.current && d.current.program === tile.program) {
      const opt = tile.options.find((o) => o.id === d.current.subprogram);
      if (opt) name += ` · ${opt.name}`;
    }
    const thumb = tile && tile.preview_url ? `<img src="${esc(tile.preview_url)}" alt="">` : `<span class="nop">${tile ? "no preview" : ""}</span>`;
    const topic = this._topic;
    const html = `
      <div class="thumb ${running ? "" : "dim"}">${thumb}</div>
      <div class="nowinfo">
        <div class="label">${label}</div>
        <div class="nowname">${esc(name)}</div>
        <div class="btns">
          <button class="btn" data-act="stop" aria-label="Stop" ${running ? "" : "disabled"}><ha-icon icon="mdi:stop"></ha-icon></button>
          <button class="btn" data-act="shuffle" aria-label="Shuffle ${esc(topic ? "this tab" : "all")}" ${d && d.tiles.length ? "" : "disabled"}><ha-icon icon="mdi:shuffle-variant"></ha-icon></button>
          <button class="btn text" data-act="now-settings" ${tile ? "" : "disabled"}><ha-icon icon="mdi:cog"></ha-icon>Settings</button>
        </div>
      </div>`;
    this._set(this.shadowRoot.querySelector(".now"), "now", html);
  }

  _renderMain() {
    const main = this.shadowRoot.querySelector(".main");
    if (this._settingsKey) {
      if (this._lockH) Object.assign(main.style, { height: `${this._lockH}px`, display: "flex", flexDirection: "column" });
      this._renderSettingsView(main);
      return;
    }
    Object.assign(main.style, { height: "", display: "", flexDirection: "" });
    const d = this._data;
    if (!d) {
      this._set(main, "main", `<div class="empty">${esc(this._error ? `LED Panel unavailable: ${this._error}` : "Connecting…")}</div>`);
      return;
    }
    const topics = this._topics();
    if (!topics.length) { this._set(main, "main", `<div class="empty">No programs yet — waiting for the hub catalog.</div>`); return; }
    if (!this._topic || !topics.some((t) => t.id === this._topic)) this._topic = topics[0].id;

    const cur = d.current && d.current.program ? this._key(d.current.program, d.current.subprogram) : null;
    const tiles = d.tiles.filter((t) => (t.topic || OTHER) === this._topic);
    const pend = this._pending && this._pending.key;
    const tileHtml = tiles.map((t) => {
      const isCur = t.key === cur;
      const running = isCur && d.status === "RUNNING";
      const starting = (pend === t.key) || (isCur && (d.status === "STARTING"));
      const img = t.preview_url ? `<img src="${esc(t.preview_url)}" alt="" loading="lazy">` : `<span class="nop">no preview yet</span>`;
      const choice = this._choice(t);
      const pick = t.options && t.options.length ? `<label class="pick"><select data-key="${esc(t.key)}" aria-label="${esc(t.name)}: choose">${
        t.options.map((o) => `<option value="${esc(o.id)}" ${o.id === choice ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select><ha-icon icon="mdi:chevron-down"></ha-icon></label>` : "";
      return `<div class="tile ${running ? "running" : ""} ${starting && !running ? "starting" : ""}">
        <button class="start" data-act="start" data-key="${esc(t.key)}" aria-label="Start ${esc(t.name)}">
          <span class="img">${img}</span>
          <span class="name">${running ? '<span class="dot"></span>' : ""}<span class="t">${esc(t.name)}</span></span>
        </button>
        ${pick}
        <button class="cfg" data-act="settings" data-key="${esc(t.key)}" aria-label="Settings for ${esc(t.name)}"><ha-icon icon="mdi:tune-variant"></ha-icon></button>
      </div>`;
    }).join("");
    const html = `
      <div class="tabs" role="tablist">${topics.map((t) =>
        `<button class="tab" role="tab" data-act="tab" data-id="${esc(t.id)}" aria-selected="${t.id === this._topic}">${esc(t.name)}</button>`).join("")}</div>
      <div class="scroller"><div class="grid">${tileHtml}</div></div>`;
    const scroller = this.shadowRoot.querySelector(".scroller");
    const top = scroller ? scroller.scrollTop : 0;
    const prevTopic = this._sig.topicShown;
    if (this._set(main, "main", html)) {
      this._sig.topicShown = this._topic;
      const sc = this.shadowRoot.querySelector(".scroller");
      if (sc) {
        if (prevTopic === this._topic) sc.scrollTop = top;
        if (this._ro) { this._ro.disconnect(); this._ro.observe(sc); }
      }
      this._fitGallery();
    }
  }

  _fitGallery() {
    const sc = this.shadowRoot && this.shadowRoot.querySelector(".scroller");
    if (!sc) return;
    const grid = sc.firstElementChild;
    const first = grid && grid.querySelector(".tile");
    if (!first) return;
    const rows = Math.max(1, Number(this._config.rows) || 2);
    const cols = 2;
    const count = grid.children.length;
    const h = Math.max(...[...grid.children].map((el) => el.offsetHeight));
    if (!h) return;
    const cs = getComputedStyle(sc);
    const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
    const gridPad = 3; // top padding inside .grid
    const full = rows * h + (rows - 1) * GAP_PX + gridPad;
    const target = count > rows * cols ? full + GAP_PX + PEEK_PX : full + 3;
    const px = Math.round(target + pad);
    if (sc.style.height !== `${px}px`) sc.style.height = `${px}px`;
  }

  // ---- settings view ----------------------------------------------------

  _deviceEntities(deviceId) {
    const h = this._hass;
    if (!h || !deviceId) return [];
    const reg = h.entities || {};
    const ids = Object.keys(reg).filter((id) => reg[id].device_id === deviceId && !reg[id].hidden && h.states[id]);
    const order = { number: 0, input_number: 0, select: 1, text: 2, switch: 3, button: 4, sensor: 5, binary_sensor: 5 };
    return ids.sort((a, b) => {
      const da = order[a.split(".")[0]] ?? 9, db = order[b.split(".")[0]] ?? 9;
      return da - db || a.localeCompare(b);
    });
  }

  _renderSettingsView(main) {
    const tile = this._tile(this._settingsKey);
    if (!tile) { this._settingsKey = null; this._ctl = null; this._sig.main = null; this._renderMain(); return; }
    const eids = this._deviceEntities(tile.device_id);
    const sig = `settings|${tile.key}|${tile.name}|${tile.preview_url || ""}|${eids.join(",")}|${this._pending ? "p" : ""}`;
    if (this._sig.main === sig) return;
    if (this._ctl && this._ctl.key === tile.key && main.contains(this.shadowRoot.activeElement) && eids.join() !== this._ctl.eids.join()) {
      // don't rebuild under the user's fingers; try again on the next update
      return;
    }
    this._sig.main = sig;
    const thumb = tile.preview_url ? `<img src="${esc(tile.preview_url)}" alt="">` : "";
    const hasDevice = !!tile.device_id;
    main.innerHTML = `
      <div class="sethead">
        <button class="back" data-act="back" aria-label="Back to gallery"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
        <div class="nm">${esc(tile.name)}</div>
        <div class="thumb">${thumb}</div>
      </div>
      <div class="setbody">
        ${hasDevice && eids.length ? '<div class="rows"></div>' : ""}
        ${hasDevice ? `<a class="link" href="/config/devices/device/${esc(tile.device_id)}" data-act="device" data-device="${esc(tile.device_id)}">All controls on the device page</a>`
          : '<div class="note">This program has no settings.</div>'}
      </div>
      <div class="setfoot"><button class="btn primary" data-act="start-current" ${this._pending ? "disabled" : ""}>${this._pending ? "Starting…" : `Start ${esc(tile.name)}`}</button></div>`;
    this._ctl = { key: tile.key, eids, updaters: {} };
    const rows = main.querySelector(".rows");
    if (rows) for (const eid of eids) this._buildRow(rows, eid);
    this._updateSettings();
  }

  _label(eid) {
    const st = this._hass.states[eid];
    let name = (st.attributes && st.attributes.friendly_name) || eid;
    const reg = this._hass.entities && this._hass.entities[eid];
    const dev = reg && this._hass.devices && this._hass.devices[reg.device_id];
    if (dev && dev.name && name.startsWith(dev.name + " ")) name = name.slice(dev.name.length + 1);
    return name;
  }

  _buildRow(rows, eid) {
    const domain = eid.split(".")[0];
    const row = document.createElement("div");
    row.className = "row";
    const lid = `c_${eid.replace(/\W/g, "_")}`;
    row.innerHTML = `<label class="rl" for="${lid}"></label><div class="rc"></div>`;
    const rc = row.querySelector(".rc");
    const label = row.querySelector(".rl");
    const up = {};
    const mk = (html) => { rc.innerHTML = html; return rc; };
    if (domain === "number" || domain === "input_number") {
      mk(`<input id="${lid}" type="range"><span class="val"></span>`);
      const inp = rc.querySelector("input"), val = rc.querySelector(".val");
      inp.addEventListener("input", () => { val.textContent = inp.value; });
      inp.addEventListener("change", () => this._call(domain, "set_value", { entity_id: eid, value: Number(inp.value) }));
      up.fn = (st) => {
        const a = st.attributes;
        inp.min = a.min ?? 0; inp.max = a.max ?? 100; inp.step = a.step ?? 1;
        inp.disabled = st.state === "unavailable";
        if (this.shadowRoot.activeElement !== inp) { inp.value = isNaN(Number(st.state)) ? inp.min : st.state; val.textContent = st.state; }
      };
    } else if (domain === "select" || domain === "input_select") {
      mk(`<select id="${lid}"></select>`);
      const sel = rc.querySelector("select");
      sel.addEventListener("change", () => this._call(domain, "select_option", { entity_id: eid, option: sel.value }));
      up.fn = (st) => {
        const opts = st.attributes.options || [];
        if (sel.dataset.opts !== opts.join("\u0001")) {
          sel.dataset.opts = opts.join("\u0001");
          sel.innerHTML = opts.map((o) => `<option value="${esc(o)}">${esc(o)}</option>`).join("");
        }
        sel.disabled = st.state === "unavailable";
        if (this.shadowRoot.activeElement !== sel) sel.value = st.state;
      };
    } else if (domain === "text" || domain === "input_text") {
      mk(`<input id="${lid}" type="text">`);
      const inp = rc.querySelector("input");
      inp.addEventListener("change", () => this._call(domain, "set_value", { entity_id: eid, value: inp.value }));
      up.fn = (st) => {
        if (st.attributes.max) inp.maxLength = st.attributes.max;
        inp.disabled = st.state === "unavailable";
        if (this.shadowRoot.activeElement !== inp) inp.value = st.state === "unknown" ? "" : st.state;
      };
    } else if (domain === "switch" || domain === "input_boolean") {
      mk(`<input id="${lid}" type="checkbox" role="switch">`);
      const inp = rc.querySelector("input");
      inp.addEventListener("change", () => this._call(domain, inp.checked ? "turn_on" : "turn_off", { entity_id: eid }));
      up.fn = (st) => { inp.checked = st.state === "on"; inp.disabled = st.state === "unavailable"; };
    } else if (domain === "button") {
      mk(`<button id="${lid}" class="btn">Press</button>`);
      const b = rc.querySelector("button");
      b.addEventListener("click", () => this._call("button", "press", { entity_id: eid }));
      up.fn = (st) => { b.disabled = st.state === "unavailable"; };
    } else {
      mk(`<span class="val" id="${lid}"></span>`);
      const v = rc.querySelector(".val");
      up.fn = (st) => {
        let txt;
        try { txt = this._hass.formatEntityState ? this._hass.formatEntityState(st) : null; } catch (_) { txt = null; }
        if (txt == null) txt = st.state + (st.attributes.unit_of_measurement ? ` ${st.attributes.unit_of_measurement}` : "");
        v.textContent = txt;
      };
    }
    up.label = label;
    this._ctl.updaters[eid] = up;
    rows.appendChild(row);
  }

  _updateSettings() {
    if (!this._hass) return;
    const tile = this._tile(this._settingsKey);
    if (!tile) return;
    const eids = this._deviceEntities(tile.device_id);
    if (!this._ctl || this._ctl.key !== tile.key || eids.join() !== this._ctl.eids.join()) {
      this._renderSettingsView(this.shadowRoot.querySelector(".main"));
      if (!this._ctl || eids.join() !== this._ctl.eids.join()) return;
    }
    for (const eid of this._ctl.eids) {
      const st = this._hass.states[eid], up = this._ctl.updaters[eid];
      if (!st || !up) continue;
      up.label.textContent = this._label(eid);
      up.fn(st);
    }
  }

  // ---- events -----------------------------------------------------------

  _onClick(e) {
    const el = e.target.closest("[data-act]");
    if (!el || el.disabled) return;
    const act = el.dataset.act;
    switch (act) {
      case "power-on": this._call("led_panel", "power_on"); break;
      case "power-off": this._call("led_panel", "power_off"); break;
      case "stop": this._call("led_panel", "stop"); break;
      case "shuffle": {
        const data = this._topic && !this._settingsKey ? { topic: this._topic } : {};
        this._call("led_panel", "shuffle", data);
        break;
      }
      case "tab": this._topic = el.dataset.id; this._render(); break;
      case "start": this._start(el.dataset.key); break;
      case "settings": this._openSettings(el.dataset.key); break;
      case "now-settings": {
        const d = this._data;
        const cur = d && d.current && d.current.program ? this._key(d.current.program, d.current.subprogram) : null;
        this._openSettings(cur || this._lastKey);
        break;
      }
      case "back": this._settingsKey = null; this._ctl = null; this._sig.main = null; this._render(); break;
      case "start-current": this._start(this._settingsKey); break;
      case "device":
        e.preventDefault();
        history.pushState(null, "", `/config/devices/device/${el.dataset.device}`);
        window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false }, bubbles: true, composed: true }));
        break;
    }
  }

  _openSettings(key) {
    if (!key || !this._tile(key)) return;
    // keep the card's height while settings are open, so the dashboard doesn't jump
    const m = this.shadowRoot && this.shadowRoot.querySelector(".main");
    if (m && !this._settingsKey && m.offsetHeight) this._lockH = m.offsetHeight;
    this._settingsKey = key;
    this._ctl = null;
    this._sig.main = null;
    this._render();
  }

  _onPick(e) {
    const sel = e.target;
    if (!sel.matches || !sel.matches(".pick select")) return;
    const t = this._tile(sel.dataset.key);
    if (!t) return;
    this._picked[t.key] = sel.value;
    const d = this._data;
    // switching the station of what is playing restarts it there; otherwise just remember it
    if (d && d.status === "RUNNING" && d.current && d.current.program === t.program && d.current.subprogram !== sel.value) {
      this._start(t.key);
    } else {
      this._sig.main = null;
      this._render();
    }
  }

  _start(key) {
    const t = this._tile(key);
    if (!t) return;
    this._pending = { key, at: Date.now() };
    this._render();
    const data = { program: t.program };
    const sub = this._choice(t);
    if (sub) data.subprogram = sub;
    this._call("led_panel", "start", data).catch(() => { this._pending = null; this._render(); });
  }
}

if (!customElements.get("led-panel-gallery-card")) {
  customElements.define("led-panel-gallery-card", LedPanelGalleryCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "led-panel-gallery-card")) {
  window.customCards.push({
    type: "led-panel-gallery-card",
    name: "LED Panel Gallery",
    description: "Gallery of programs for an LED wall: preview tiles by topic, power, stop, shuffle and per-program settings.",
    preview: false,
  });
}
