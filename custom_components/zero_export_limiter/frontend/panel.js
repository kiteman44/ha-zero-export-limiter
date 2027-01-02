// Zero Export Limiter sidebar panel: live diagram, day chart and settings.
// Plain web component, no build step. Settings are read and written through
// the zero_export_limiter/info and zero_export_limiter/save websocket commands.
// The version in the addresses keeps browsers from mixing old and new files.
import { T } from "./i18n.js?v=1.0.0";
import { VIEWS } from "./flows.js?v=1.0.0";

const LAYOUT = {
  regulation: [
    ["goal", ["margin"]],
    ["react", ["jump", "period", "periodic_deviation", "forced_interval"]],
    ["urgent", ["immediate_export", "immediate_import"]],
    ["calm", ["initial_delay", "confirm_delay", "settle_time"]],
  ],
  safety: [
    ["flood", ["max_commands"]],
    ["lost", ["stale_timeout", "failsafe_action", "fallback_percent"]],
    ["life", ["stop_action", "start_mode"]],
  ],
  efficiency: [["eff", ["eta_default", "eta_min", "eta_max", "dc_min"]]],
};
const ESSENTIAL = ["margin", "confirm_delay", "max_commands", "failsafe_action"];
const INV_FIELDS = ["max_power", "min_limit", "inputs", "down_threshold", "up_threshold", "sat_abs", "sat_rel"];
// Slider range when narrower than the accepted range (the box accepts all).
const SLIDER = {
  margin: [-100, 100], jump: [1, 200], periodic_deviation: [0, 200], immediate_export: [0, 1000],
  immediate_import: [0, 5000], stale_timeout: [30, 600], dc_min: [0, 300], max_power: [50, 5000],
  min_limit: [0, 500], down_threshold: [0, 200], up_threshold: [0, 200], sat_abs: [0, 200],
};
const UNIT = { W: 1, kW: 1000, MW: 1e6 };
const GAP = 120;
const STYLES = ["classic", ...Object.keys(VIEWS)];
const STYLE_KEY = "zero_export_limiter_flow";
const TRAIL = [[60, 12, 0.1], [60, 4, 0.13], [50, 4, 0.15], [41, 4, 0.18], [32, 4, 0.22], [24, 4, 0.28], [16, 4, 0.4], [8, 4, 0.75]];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const CSS = `
:host{display:block;min-height:100%;background:var(--primary-background-color);color:var(--primary-text-color);
 --bg:var(--primary-background-color);--card:var(--card-background-color,var(--ha-card-background,#fff));--ink:var(--primary-text-color);
 --mut:var(--secondary-text-color);--line:var(--divider-color);--up:color-mix(in srgb,var(--ink) 5%,var(--card));
 --hov:color-mix(in srgb,var(--ink) 9%,var(--card));--pipe:color-mix(in srgb,var(--ink) 11%,var(--card));
 --track:color-mix(in srgb,var(--ink) 18%,var(--card));--edge:color-mix(in srgb,var(--ink) 22%,var(--card));
 --sun:light-dark(#a96c0c,#f0b552);--on:light-dark(#fff,#20170a);--grid:light-dark(#2b6f9f,#6fb6e8);
 --s0:light-dark(#dfa63a,#f8d387);--s1:light-dark(#c27d14,#eda840);--s2:light-dark(#95550b,#cf7d2c);
 --red:light-dark(#c0352b,#ff8378);--ok:light-dark(#2e7d55,#63c99a);
 font:15px/1.45 var(--ha-font-family-body,Roboto,system-ui,sans-serif);font-variant-numeric:tabular-nums}
*{box-sizing:border-box;min-width:0}[hidden]{display:none!important}
.wrap{max-width:1240px;margin:auto;padding:0 20px 28px}
header{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;padding-block:12px}
h1{font-size:18px;font-weight:500;margin:0}h2{font-size:16px;font-weight:600;margin:0}h3{font-size:15px;font-weight:600;margin:0}p{margin:0}
.mut,small{font-size:13px;color:var(--mut)}
button,input{font:inherit;color:inherit}
button{cursor:pointer;min-height:40px;border:0;border-radius:10px;background:var(--up);padding:0 16px;font-weight:500}
button:focus-visible,input:focus-visible,.row:focus-visible{outline:2px solid var(--sun);outline-offset:2px}
.go{background:var(--sun);color:var(--on)}.go:disabled{opacity:.45;cursor:default}
#st{margin-right:auto;display:flex;align-items:center;gap:8px;font-size:13px;color:var(--mut)}
#st::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--ok)}#st.off::before{background:var(--mut)}
.seg{display:flex;background:var(--up);border-radius:10px;padding:3px}
.seg button{background:none;min-height:36px;color:var(--mut);border-radius:8px}
.seg [aria-pressed=true],.seg [aria-selected=true]{background:var(--card);color:var(--ink);box-shadow:0 1px 3px #0003}
.sw{display:flex;gap:10px;align-items:center;min-height:44px;cursor:pointer}
input[type=checkbox]{appearance:none;width:38px;height:22px;border-radius:11px;background:var(--track);position:relative;margin:0;cursor:pointer;flex:none}
input[type=checkbox]::after{content:"";position:absolute;width:18px;height:18px;border-radius:50%;background:#fff;top:2px;left:2px;transition:left .15s}
input[type=checkbox]:checked{background:var(--sun)}input[type=checkbox]:checked::after{left:18px}
.main{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,480px);grid-template-areas:"flow pane" "day day";gap:20px}
.flow,.pane,.day{background:var(--card);border:1px solid var(--line);border-radius:18px}
.flow{grid-area:flow;height:620px;padding:8px;display:flex;flex-direction:column;gap:8px}
.styles{overflow-x:auto;flex:none;scrollbar-width:none}.styles button{flex:1 0 auto;padding:0 12px;font-size:14px}
.flow svg{display:block;width:100%;flex:1;min-height:0}
.flow .s{text-anchor:start}.flow .e{text-anchor:end}.flow [data-style=house] text{fill:#fff}.still .cm{display:none}
.flow text{fill:var(--ink);text-anchor:middle;font-family:inherit}.flow .l{fill:var(--mut);font-size:15px}.flow .v{font-weight:600;font-size:22px}.flow .h{font-weight:600;font-size:36px}
.pane{grid-area:pane;height:620px;overflow-y:auto;padding:16px;display:flex;flex-direction:column}
.pane>.seg button{flex:1}.body{padding-top:20px;flex:1}.edit{scroll-margin-bottom:90px}
.list{list-style:none;margin:10px 0 24px;padding:0;background:var(--up);border-radius:14px;overflow:hidden}
.list>li+li{border-top:1px solid var(--line)}
.row{width:100%;display:grid;grid-template-columns:minmax(0,1fr) auto 14px;gap:4px 12px;align-items:center;text-align:left;border-radius:0;padding:12px 16px;min-height:56px;background:none}
.row:hover{background:var(--hov)}.row span small{display:block;font-weight:400}
.row b{font-weight:500;color:var(--mut);text-align:right}.row b.ch{color:var(--sun)}
.row::after{content:"";width:8px;height:8px;border:solid var(--mut);border-width:0 2px 2px 0;transform:rotate(-45deg)}
.row[aria-expanded=true]::after{transform:rotate(45deg)}
.edit{padding:0 16px 16px;display:grid;gap:12px}
.fx{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 8px;font-size:13px;color:var(--mut)}.fx dt{font-weight:600;color:var(--ink)}.fx dd{margin:0}
.tip{font-size:13px}.tip b{font-weight:600}
.num{display:grid;grid-template-columns:minmax(0,1fr) 120px;gap:16px;align-items:center}
.box{display:flex;align-items:center;gap:6px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding-right:12px;color:var(--mut)}
.box input{width:100%;min-height:44px;border:0;background:none;padding-left:12px;font-size:16px;font-weight:600;color:var(--ink);appearance:textfield;border-radius:10px}
.box input::-webkit-inner-spin-button{display:none}
input[type=range]{appearance:none;width:100%;height:44px;margin:0;background:none;cursor:pointer}
input[type=range]::-webkit-slider-runnable-track{height:4px;border-radius:2px;background:linear-gradient(90deg,var(--sun) var(--f,0%),var(--track) var(--f,0%))}
input[type=range]::-webkit-slider-thumb{appearance:none;width:18px;height:18px;margin-top:-7px;border-radius:50%;background:#fff;border:1px solid var(--edge);box-shadow:0 1px 4px #0005}
input[type=range]::-moz-range-track{height:4px;border-radius:2px;background:linear-gradient(90deg,var(--sun) var(--f,0%),var(--track) var(--f,0%))}
input[type=range]::-moz-range-thumb{width:18px;height:18px;border:0;border-radius:50%;background:#fff}
.opts{display:grid;gap:8px}.opt{text-align:left;padding:10px 14px;border:1px solid var(--line);background:var(--card);display:grid;gap:2px}
.opt[aria-checked=true]{border-color:var(--sun);box-shadow:inset 0 0 0 1px var(--sun)}.opt small{font-weight:400}
.def{font-size:13px;color:var(--mut);display:flex;flex-wrap:wrap;align-items:center;gap:4px}.def button{background:none;padding:0 6px;color:var(--sun);min-height:32px;font-size:13px}
.err{color:var(--red);font-size:13px}
.back{padding:0 10px 0 0;background:none;color:var(--sun)}
.inv{padding:16px}.inv>div{display:flex;justify-content:space-between;gap:12px;align-items:center}
.bar{height:6px;border-radius:3px;background:var(--track);position:relative;margin:12px 0 10px}
.bar u{position:absolute;inset:0 auto 0 0;background:var(--sun);border-radius:3px}.bar i{position:absolute;top:-4px;bottom:-4px;width:2px;background:var(--ink)}
.inv button,.link{background:none;color:var(--sun);padding:0}
#save{position:sticky;bottom:0;margin-top:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;justify-content:space-between;padding:10px 10px 10px 16px;box-shadow:0 8px 24px #0003}
.day{grid-area:day}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}.figs div{display:grid;padding:16px 20px}.figs div+div{border-left:1px solid var(--line)}
.figs span{font-size:13px;color:var(--mut)}.figs b{font-size:26px;font-weight:500}.figs .neg{color:var(--red)}
.graph{border-top:1px solid var(--line);padding:16px 20px}.key{display:flex;justify-content:space-between;gap:16px;align-items:baseline}
#ch{width:100%;height:300px;display:block;margin-top:8px}#ch text{fill:var(--mut);font:13px var(--ha-font-family-body,Roboto,system-ui,sans-serif)}
.foot{display:flex;flex-wrap:wrap;justify-content:flex-end;margin-top:8px}
#toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:var(--ink);color:var(--card);padding:10px 18px;border-radius:10px;z-index:3;width:max-content;max-width:90vw}
dialog{border:1px solid var(--line);border-radius:16px;padding:24px;background:var(--card);color:var(--ink);width:min(420px,92vw)}dialog::backdrop{background:#0009}
dialog div{display:flex;gap:8px;justify-content:end;margin-top:20px}dialog p{margin-top:8px;color:var(--mut)}
.msg{padding:48px 20px;text-align:center;color:var(--mut)}
#hc{stroke:var(--sun);stroke-opacity:.35;animation:br 4s ease-in-out infinite}@keyframes br{50%{stroke-opacity:1}}
.still #hc{animation:none;stroke:var(--edge);stroke-opacity:1}.still #pipes path{stroke:color-mix(in srgb,var(--sun) 45%,var(--card))}
@media(max-width:900px){.main{grid-template-columns:minmax(0,1fr);grid-template-areas:"flow" "day" "pane"}.flow,.pane{height:auto}.flow svg{flex:none;height:auto}.wrap{padding-inline:12px}}
@media(max-width:600px){.flow .l{font-size:21px}.flow .v{font-size:29px}.flow .h{font-size:46px}.flow [data-style=ribbons] .h,.flow [data-style=ring] .h{font-size:38px}.flow :is([data-style=ribbons],[data-style=ring],[data-style=house],[data-style=board]) .v{font-size:25px}.flow :is([data-style=ribbons],[data-style=ring],[data-style=house],[data-style=board]) .l{font-size:20px}.styles button{padding:0 5px;font-size:13px}.figs{grid-template-columns:1fr 1fr}.figs div:nth-child(3){border-left:0}.figs div:nth-child(n+3){border-top:1px solid var(--line)}.figs b{font-size:20px}.num{grid-template-columns:minmax(0,1fr) 104px}}
`;

class ZeroExportLimiterPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.draft = {};
    this.errors = {};
    this.cat = null;
    this.open = null;
    this.target = {};
    this.shown = {};
    this.pos = [];
    this.last = 0;
    try {
      const saved = localStorage.getItem("zel-anim");
      this.moving = saved === null ? !matchMedia("(prefers-reduced-motion: reduce)").matches : saved === "1";
    } catch (e) {
      this.moving = true;
    }
    this.flowStyle = "classic";
    try { this.keepStyle(localStorage.getItem("zel-flow")); } catch (e) { /* private mode */ }
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this.menu) this.menu.hass = hass;
    if (first) this.init();
    else if (this.info && !this.queued) {
      this.queued = true;
      requestAnimationFrame(() => {
        this.queued = false;
        this.live();
      });
    }
  }
  get hass() { return this._hass; }
  set narrow(v) { this._narrow = v; if (this.menu) this.menu.narrow = v; }

  connectedCallback() {
    if (this.info) this.start();
  }
  disconnectedCallback() {
    clearInterval(this.chartTimer);
    cancelAnimationFrame(this.raf);
    this.raf = null;
  }

  get t() {
    const lang = (this._hass.locale?.language || this._hass.language || "en").split("-")[0];
    return T[lang] || T.en;
  }
  get lang() { return this._hass.locale?.language || this._hass.language || "en"; }
  num(v, d = 0) { return new Intl.NumberFormat(this.lang, { maximumFractionDigits: d }).format(v); }
  W(v) {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    return Math.abs(v) >= 10000 ? `${this.num(v / 1000, 1)} kW` : `${this.num(v)} W`;
  }
  $(id) { return this.shadowRoot.getElementById(id); }

  async init() {
    const u = this.t.ui;
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div class="wrap"><div class="msg">${esc(u.loading)}</div></div>`;
    try {
      this.info = await this._hass.callWS({ type: "zero_export_limiter/info" });
    } catch (e) {
      this.shadowRoot.querySelector(".msg").textContent = u.notLoaded;
      return;
    }
    this.build();
    this.start();
    // The style is kept in the Home Assistant user profile: changing it never
    // reloads the integration, and it follows the user on every device.
    try {
      const saved = await this._hass.callWS({ type: "frontend/get_user_data", key: STYLE_KEY });
      if (!this.picked && saved?.value && saved.value !== this.flowStyle) this.setStyle(saved.value);
    } catch (e) { /* keep the style known by this browser */ }
  }

  keepStyle(name) {
    if (STYLES.includes(name)) this.flowStyle = name;
  }

  setStyle(name) {
    this.keepStyle(name);
    try { localStorage.setItem("zel-flow", this.flowStyle); } catch (e) { /* private mode */ }
    this.diagram();
    this.live();
    this.motion();
  }

  pickStyle(name) {
    if (name === this.flowStyle) return;
    this.picked = true;
    this.setStyle(name);
    this._hass.callWS({ type: "frontend/set_user_data", key: STYLE_KEY, value: name })
      .catch(() => { /* still kept by this browser */ });
  }

  start() {
    clearInterval(this.chartTimer);
    this.chart();
    this.chartTimer = setInterval(() => this.chart(), 300000);
    this.motion();
  }

  async reload() {
    for (let i = 0; i < 10; i++) {
      await new Promise((r) => setTimeout(r, 800));
      try {
        this.info = await this._hass.callWS({ type: "zero_export_limiter/info" });
        this.build();
        this.chart();
        this.motion();
        return;
      } catch (e) { /* still reloading */ }
    }
  }

  // ------------------------------------------------------------ skeleton
  build() {
    const u = this.t.ui;
    const r = this.shadowRoot;
    r.innerHTML = `<style>${CSS}</style><div class="wrap">
<header><span id="menu"></span><h1>Zero Export Limiter</h1><span id="st"></span>
<div class="seg" role="group"><button id="m-obs">${esc(u.observation)}</button><button id="m-act">${esc(u.active)}</button></div>
<label class="sw"><input type="checkbox" id="reg"> ${esc(u.regulation)}</label></header>
<div class="main">
<div class="flow"><div class="seg styles" role="group" aria-label="${esc(u.flowStyle)}">${STYLES.map((k) => `<button data-k="${k}">${esc(u.styles[k])}</button>`).join("")}</div><svg id="svg" role="img" aria-label="${esc(u.production)}"></svg></div>
<div class="pane"><div class="seg" role="tablist"><button role="tab" id="t-regl">${esc(u.settings)}</button><button role="tab" id="t-ond">${esc(u.inverters)}</button></div>
<div class="body" id="b-regl" role="tabpanel"><div id="sets"></div></div>
<div class="body" id="b-ond" role="tabpanel" hidden><ul class="list" id="invs" style="margin-top:0"></ul><button id="add">${esc(u.add)}</button></div>
<div id="save" hidden><span id="sn" aria-live="polite"></span><span><button id="undo">${esc(u.cancel)}</button> <button class="go" id="ok">${esc(u.save)}</button></span></div></div>
<div class="day"><div class="figs"><div><span id="gl"></span><b id="gv"></b></div><div><span>${esc(u.production)}</span><b id="pv"></b></div><div><span>${esc(u.home)}</span><b id="hm"></b></div><div><span>${esc(u.exported)}</span><b id="ev"></b></div></div>
<div class="graph"><div class="key"><h2>${esc(u.today)}</h2><small>${esc(u.watts)}</small></div><svg id="ch" role="img" aria-label="${esc(u.today)}"></svg></div></div>
</div><div class="foot"><label class="sw"><input type="checkbox" id="mv"> ${esc(u.animations)}</label></div></div>
<div id="toast" role="status" hidden></div>
<dialog id="dlg"><h2 id="dt"></h2><p id="dp"></p><div><button id="dn">${esc(u.cancel)}</button><button class="go" id="dy">${esc(u.confirm)}</button></div></dialog>`;
    this.menu = document.createElement("ha-menu-button");
    this.menu.hass = this._hass;
    this.menu.narrow = this._narrow;
    this.$("menu").append(this.menu);

    const e = this.info.entities;
    const svc = (domain, service, data) => this._hass.callService(domain, service, data);
    const free = () => (this.setting("stop_action").saved === "max" ? u.freeMax : u.freeKeep);
    this.$("m-obs").onclick = () => this.mode() !== "observation" &&
      this.ask(u.askObs, free(), () => svc("select", "select_option", { entity_id: e.mode, option: "observation" }));
    this.$("m-act").onclick = () => this.mode() !== "active" &&
      this.ask(u.askAct, u.actText, () => svc("select", "select_option", { entity_id: e.mode, option: "active" }));
    this.$("reg").onchange = (ev) => {
      if (ev.target.checked) svc("switch", "turn_on", { entity_id: e.regulation });
      else {
        ev.target.checked = true;
        this.ask(u.askOff, free(), () => svc("switch", "turn_off", { entity_id: e.regulation }));
      }
    };
    this.$("dn").onclick = () => this.$("dlg").close();
    this.$("dy").onclick = () => { this.$("dlg").close(); this.yes(); };
    for (const k of ["regl", "ond"]) this.$(`t-${k}`).onclick = () => this.tab(k);
    this.$("add").onclick = () => this.go("/config/integrations/integration/zero_export_limiter");
    this.$("undo").onclick = () => { this.draft = {}; this.errors = {}; this.sets(); this.bar(); };
    this.$("ok").onclick = () => this.save();
    for (const b of r.querySelectorAll(".styles button")) b.onclick = () => this.pickStyle(b.dataset.k);
    this.$("mv").checked = this.moving;
    this.$("mv").onchange = (ev) => {
      this.moving = ev.target.checked;
      try { localStorage.setItem("zel-anim", this.moving ? "1" : "0"); } catch (err) { /* private mode */ }
      this.motion();
    };
    new ResizeObserver(() => this.drawChart()).observe(this.$("ch"));
    this.diagram();
    this.invList();
    this.tab(this.tabName || "regl");
    this.sets();
    this.bar();
    this.live();
  }

  go(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed"));
  }

  ask(title, text, yes) {
    this.$("dt").textContent = title;
    this.$("dp").textContent = text;
    this.yes = yes;
    this.$("dlg").showModal();
  }

  toast(text) {
    const el = this.$("toast");
    el.textContent = text;
    el.hidden = false;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => (el.hidden = true), 3500);
  }

  tab(k) {
    this.tabName = k;
    for (const x of ["regl", "ond"]) {
      this.$(`b-${x}`).hidden = x !== k;
      this.$(`t-${x}`).setAttribute("aria-selected", String(x === k));
    }
  }

  // ------------------------------------------------------------ live values
  st(id) { return id ? this._hass.states[id] : undefined; }
  power(id) {
    const s = this.st(id);
    if (!s) return null;
    const v = parseFloat(s.state);
    const f = UNIT[s.attributes.unit_of_measurement ?? "W"];
    return Number.isFinite(v) && f ? v * f : null;
  }
  mode() { return this.st(this.info.entities.mode)?.state; }
  grid() {
    const g = this.info.grid;
    let total = 0;
    for (const [list, sign] of [[g.signed, 1], [g.import, 1], [g.export, -1]]) {
      for (const id of list) {
        const v = this.power(id);
        if (v === null) return null;
        total += sign * v;
      }
    }
    return g.invert ? -total : total;
  }

  live() {
    if (!this.info || !this.$("st")) return;
    const u = this.t.ui;
    const e = this.info.entities;
    const hass = this._hass;
    const status = this.st(e.status);
    const fmt = (s) => (s ? (hass.formatEntityState ? hass.formatEntityState(s) : `${s.state} ${s.attributes.unit_of_measurement || ""}`) : "—");
    const on = this.st(e.regulation)?.state === "on";
    this.$("st").textContent = fmt(status);
    this.$("st").className = on ? "" : "off";
    const mode = this.mode();
    this.$("m-obs").setAttribute("aria-pressed", String(mode === "observation"));
    this.$("m-act").setAttribute("aria-pressed", String(mode === "active"));
    this.$("reg").checked = on;

    const invs = this.info.inverters;
    const out = invs.map((i) => Math.max(0, this.power(i.ac_sensor) ?? 0));
    const prod = out.reduce((a, b) => a + b, 0);
    const g = this.grid();
    const house = g === null ? null : g + prod;
    this.flows = [...out, prod, g === null ? 0 : Math.abs(g)];
    this.$("gl").textContent = g !== null && g < 0 ? u.export : u.import;
    this.$("gv").textContent = this.W(g === null ? null : Math.abs(g));
    this.$("gv").classList.toggle("neg", g !== null && g < 0);
    this.$("pv").textContent = this.W(prod);
    this.$("hm").textContent = this.W(house);
    this.$("ev").textContent = fmt(this.st(e.exported));

    this.goal = {
      p: out,
      lim: invs.map((i) => this.power(i.limit_entity)),
      t: prod, g: g ?? 0, h: Math.max(0, house ?? 0), known: g !== null, ...this.sky(prod),
    };
    if (!this.view) this.liveClassic(out, g, house);
    else if (!this.moving || !this.now) this.jump();

    invs.forEach((inv, i) => {
      const max = inv.values.max_power;
      const limit = this.power(inv.limit_entity);
      const f = Math.min(1, out[i] / max);
      const lf = limit === null ? 1 : Math.min(1, limit / max);
      this.$(`u${i}`).style.width = `${f * 100}%`;
      this.$(`l${i}`).style.left = `${lf * 100}%`;
      this.$(`p${i}`).textContent = `${u.produced} ${this.W(out[i])}`;
      this.$(`w${i}`).textContent = limit === null ? "—" : limit >= max - 2 ? u.noLimit : `${u.limit} ${this.W(limit)}`;
      const last = this.st(inv.last_command)?.state;
      const when = last && !Number.isNaN(Date.parse(last)) ? this.ago(Date.parse(last)) : u.never;
      this.$(`a${i}`).textContent = `${this.W(max)} ${u.max} · ${u.lastCommand} ${when}`;
    });
  }

  liveClassic(out, g, house) {
    const u = this.t.ui;
    const invs = this.info.inverters;
    this.put("hv", house);
    this.put("gn", g === null ? null : Math.abs(g));
    this.$("gt").textContent = g !== null && g < 0 ? u.export : u.import;
    const col = g !== null && g < 0 ? "var(--red)" : "var(--grid)";
    const gDots = this.$(`d${invs.length + 1}`);
    if (gDots) {
      gDots.setAttribute("stroke", col);
      for (const p of gDots.children) p.setAttribute("d", g !== null && g < 0 ? this.gridOut : this.gridIn);
    }
    this.$("gn").style.fill = col;
    this.$("gc").setAttribute("stroke", g === null ? "var(--edge)" : col);
    invs.forEach((inv, i) => {
      const max = inv.values.max_power;
      const limit = this.power(inv.limit_entity);
      this.put(`n${i}`, out[i]);
      this.$(`r${i}`).setAttribute("width", Math.max(3, Math.min(1, out[i] / max) * 128));
      this.$(`k${i}`).setAttribute("transform", `translate(${(limit === null ? 1 : Math.min(1, limit / max)) * 128} 0)`);
    });
  }

  // Daylight (0-1) and clouds (0-1) for the house view.
  sky(prod) {
    const states = this._hass.states;
    const sun = states["sun.sun"]?.state;
    this.weather = states[this.weather] ? this.weather : Object.keys(states).find((id) => id.startsWith("weather."));
    const w = states[this.weather]?.state ?? "";
    const day = sun ? sun === "above_horizon" : prod > 3;
    return {
      sun: day ? 1 : 0,
      cloud: /^(cloudy|fog|hail|lightning|pouring|rainy|snowy|exceptional)/.test(w) ? 1 : w === "partlycloudy" || w === "windy-variant" ? 0.45 : 0,
    };
  }

  // Jump to the latest values (first drawing, or animations off).
  jump() {
    this.now = structuredClone(this.goal);
    this.view.set(this.now);
  }

  // Glide towards the latest values; redraw only while something changes.
  glide(dt) {
    const k = Math.min(1, dt * 4);
    let busy = this.now.known !== this.goal.known;
    const near = (a, b, e) => {
      if (a === null || b === null || a === b) { busy ||= a !== b; return b; }
      busy = true;
      return Math.abs(b - a) < e ? b : a + (b - a) * k;
    };
    const { now, goal } = this;
    const next = { known: goal.known };
    for (const key of ["p", "lim"]) next[key] = goal[key].map((v, i) => near(now[key][i], v, 0.3));
    for (const key of ["t", "g", "h"]) next[key] = near(now[key], goal[key], 0.3);
    for (const key of ["sun", "cloud"]) next[key] = near(now[key], goal[key], 0.01);
    this.now = next;
    if (busy) this.view.set(next);
    this.view.move(dt, next);
  }

  ago(ms) {
    const s = Math.round((ms - Date.now()) / 1000);
    const rtf = new Intl.RelativeTimeFormat(this.lang, { numeric: "auto" });
    if (Math.abs(s) < 60) return rtf.format(s, "second");
    if (Math.abs(s) < 3600) return rtf.format(Math.round(s / 60), "minute");
    if (Math.abs(s) < 86400) return rtf.format(Math.round(s / 3600), "hour");
    return rtf.format(Math.round(s / 86400), "day");
  }

  put(id, v) {
    this.target[id] = v;
    if (!this.moving || v === null || this.shown[id] === undefined || this.shown[id] === null) {
      this.shown[id] = v;
      this.$(id).textContent = this.W(v);
    }
  }

  // ------------------------------------------------------------ diagram
  diagram() {
    const svg = this.$("svg");
    const invs = this.info.inverters;
    for (const b of this.shadowRoot.querySelectorAll(".styles button")) b.setAttribute("aria-pressed", String(b.dataset.k === this.flowStyle));
    this.view = null;
    this.now = null;
    this.target = {};
    this.shown = {};
    const draw = invs.length ? VIEWS[this.flowStyle] : null;
    svg.dataset.style = draw ? this.flowStyle : "classic";
    if (draw) {
      this.view = draw(svg, {
        invs: invs.map((i) => ({ name: i.name, max: i.values.max_power, inputs: Math.max(1, Math.round(i.values.inputs || 1)) })),
        u: this.t.ui, W: (v) => this.W(v),
      });
      return;
    }
    svg.innerHTML = `<g fill="none" stroke="var(--pipe)" stroke-linecap="round" id="pipes"></g><g fill="none" stroke-linecap="round" id="dots"></g><g id="nodes"></g>`;
    const n = invs.length;
    const width = Math.max(600, n * 190);
    const cx = width / 2;
    const step = n > 1 ? Math.min(196, (width - 200) / (n - 1)) : 0;
    const xs = invs.map((_, i) => cx + (i - (n - 1) / 2) * step);
    const B = 224, J = 250;
    const paths = xs.map((x) => {
      if (Math.abs(x - cx) < 1) return `M${cx} 152V${J}`;
      const s = x < cx ? 1 : -1;
      return `M${x} 152V${B - 24}Q${x} ${B} ${x + 24 * s} ${B}H${cx - 24 * s}Q${cx} ${B} ${cx} ${J}`;
    });
    if (n) paths.push(`M${cx} ${J}V290`);
    else paths.push(`M${cx} 290V290`);
    this.gridIn = `M${cx} 486V408`;
    this.gridOut = `M${cx} 408V486`;
    paths.push(this.gridIn);
    this.$("svg").setAttribute("viewBox", `0 0 ${width} 600`);
    this.$("pipes").innerHTML = paths.map((d, i) => `<path d="${d}" stroke-width="${i === n ? 8 : 6}"/>`).join("");
    this.$("dots").innerHTML = paths.map((d, i) =>
      `<g id="d${i}" stroke="${i > n ? "var(--grid)" : "var(--sun)"}">${TRAIL.map(([l, w, o]) =>
        `<path d="${d}" stroke-width="${w}" opacity="${o}" stroke-dasharray="${l} ${GAP - l}"/>`).join("")}</g>`).join("");
    this.trail = paths.map((_, i) => [...this.$(`d${i}`).children]);
    this.pos = paths.map((_, i) => (i * 40) % GAP);
    const card = (x, y, w, h, id) => `<rect ${id ? `id="${id}"` : ""} x="${x - w / 2}" y="${y}" width="${w}" height="${h}" rx="16" fill="var(--card)" stroke="var(--edge)" stroke-width="1.5"/>`;
    const short = (s) => (s.length > 16 ? `${s.slice(0, 15)}…` : s);
    this.$("nodes").innerHTML = invs.map((inv, i) => card(xs[i], 36, 168, 116) +
      `<text class="l" x="${xs[i]}" y="66">${esc(short(inv.name))}</text><text class="v" x="${xs[i]}" y="100" id="n${i}"></text>
<rect x="${xs[i] - 64}" y="124" width="128" height="5" rx="2.5" fill="var(--track)"/><rect id="r${i}" x="${xs[i] - 64}" y="124" height="5" rx="2.5" fill="var(--sun)"/>
<rect id="k${i}" x="${xs[i] - 65}" y="119" width="2" height="15" fill="var(--ink)"/>`).join("") +
      (n ? "" : `<text class="l" x="${cx}" y="120">${esc(this.t.ui.none)}</text>`) +
      card(cx, 290, 220, 118, "hc") +
      `<path d="M${cx - 12} 318l12-10 12 10v12h-24z" fill="none" stroke="var(--mut)" stroke-width="2" stroke-linejoin="round"/>
<text class="h" x="${cx}" y="368" id="hv"></text><text class="l" x="${cx}" y="393">${esc(this.t.ui.home)}</text>` +
      card(cx, 486, 180, 88, "gc") + `<text class="v" x="${cx}" y="525" id="gn"></text><text class="l" x="${cx}" y="552" id="gt"></text>`;
  }

  motion() {
    if (!this.$("svg")) return;
    if (this.$("dots")) this.$("dots").style.display = this.moving ? "" : "none";
    if (this.view && this.goal) this.jump();
    this.shadowRoot.querySelector(".wrap").classList.toggle("still", !this.moving);
    for (const id in this.target) {
      this.shown[id] = this.target[id];
      this.$(id).textContent = this.W(this.target[id]);
    }
    cancelAnimationFrame(this.raf);
    this.raf = null;
    if (this.moving && this.isConnected) {
      this.raf = requestAnimationFrame((t) => { this.last = t; this.frame(t); });
    }
  }

  frame(t) {
    const dt = Math.min(50, t - this.last) / 1000;
    this.last = t;
    if (this.view) {
      if (this.now) this.glide(dt);
      this.raf = this.moving && this.isConnected ? requestAnimationFrame((x) => this.frame(x)) : null;
      return;
    }
    (this.flows || []).forEach((p, i) => {
      const g = this.$(`d${i}`);
      if (!g) return;
      this.pos[i] = (this.pos[i] + Math.min(230, 45 + p * 0.42) * dt) % GAP;
      g.style.opacity = p < 3 ? 0 : 1;
      this.trail[i].forEach((el, k) => (el.style.strokeDashoffset = TRAIL[k][0] - this.pos[i]));
    });
    for (const id in this.target) {
      const a = this.shown[id], b = this.target[id];
      if (a === null || b === null) continue;
      const v = a + (b - a) * Math.min(1, dt * 4);
      this.shown[id] = v;
      const s = this.W(v);
      const el = this.$(id);
      if (el && el.textContent !== s) el.textContent = s;
    }
    this.raf = this.moving && this.isConnected ? requestAnimationFrame((x) => this.frame(x)) : null;
  }

  // ------------------------------------------------------------ chart
  async chart() {
    const e = this.info.entities;
    const now = new Date();
    const start = new Date(now);
    start.setHours(0, 0, 0, 0);
    try {
      const r = await this._hass.callWS({
        type: "recorder/statistics_during_period",
        start_time: start.toISOString(), end_time: now.toISOString(),
        statistic_ids: [e.grid_power, e.production], period: "5minute", types: ["mean"],
      });
      const prod = new Map((r[e.production] || []).map((x) => [+new Date(x.start), x.mean]));
      this.series = (r[e.grid_power] || [])
        .filter((x) => x.mean !== null && prod.get(+new Date(x.start)) !== undefined)
        .map((x) => {
          const t = new Date(x.start);
          const p = prod.get(+t) || 0;
          return [t.getHours() + t.getMinutes() / 60, x.mean + p, p];
        });
    } catch (err) {
      this.series = [];
    }
    this.drawChart();
  }

  drawChart() {
    const s = this.$("ch");
    if (!s || !s.clientWidth) return;
    const w = s.clientWidth, H = s.clientHeight, all = this.series || [];
    const sunny = all.filter((p) => p[2] > 20);
    const x0 = Math.max(0, Math.min(6, Math.floor((sunny[0]?.[0] ?? 7) - 1)));
    const d = all.filter((p) => p[0] >= x0);
    if (d.length < 2) {
      s.innerHTML = `<text x="${w / 2}" y="${H / 2}" text-anchor="middle">${esc(this.t.ui.noHistory)}</text>`;
      return;
    }
    const x1 = Math.min(24, Math.max(x0 + 6, Math.ceil(d[d.length - 1][0])));
    const top = Math.max(100, ...d.map((x) => Math.max(x[1], x[2])));
    const mag = 10 ** Math.floor(Math.log10(top));
    const stepY = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((v) => top / v <= 4);
    const ymax = Math.ceil(top / stepY) * stepY;
    const L = 44;
    const x = (h) => L + ((h - x0) / (x1 - x0)) * (w - L - 24);
    const y = (v) => H - 28 - (Math.max(0, v) / ymax) * (H - 40);
    const line = (k) => d.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)} ${y(p[k]).toFixed(1)}`).join("");
    const hours = [];
    const every = w < 500 ? 3 : w < 800 ? 2 : 1;
    for (let h = Math.ceil(x0); h <= x1; h++) if (h % every === 0) hours.push(h);
    const grid = [];
    for (let v = 0; v <= ymax; v += stepY) grid.push(v);
    const sun = d.filter((p) => p[2] > 20);
    const peak = sun.length ? sun[Math.floor(sun.length / 2)] : d[0];
    const busy = d.reduce((a, b) => (b[1] - b[2] > a[1] - a[2] ? b : a));
    s.innerHTML = grid.map((v) => `<path d="M${L} ${y(v)}H${w - 8}" stroke="var(--line)"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${this.num(v)}</text>`).join("") +
      hours.map((h) => `<text x="${x(h)}" y="${H - 6}" text-anchor="middle">${h} h</text>`).join("") +
      `<path d="${line(2)}L${x(d[d.length - 1][0])} ${y(0)}L${x(d[0][0])} ${y(0)}Z" fill="var(--sun)" opacity=".16"/>
<path d="${line(2)}" fill="none" stroke="var(--sun)" stroke-width="1.5"/><path d="${line(1)}" fill="none" stroke="var(--ink)" stroke-width="1.25"/>` +
      (peak[2] > 20 ? `<text x="${Math.min(w - 60, Math.max(L + 50, x(peak[0])))}" y="${y(0) - y(peak[2]) > 44 ? (y(0) + y(peak[2])) / 2 + 10 : y(0) - 8}" text-anchor="middle" style="fill:var(--sun);font-weight:600">${esc(this.t.ui.production)}</text>` : "") +
      `<text x="${Math.min(w - 40, Math.max(L + 30, x(busy[0])))}" y="${Math.max(14, y(busy[1]) - 8)}" text-anchor="middle" style="fill:var(--ink);font-weight:600">${esc(this.t.ui.home)}</text>`;
  }

  // ------------------------------------------------------------ settings
  setting(key) {
    const c = this.info.settings[key];
    return { key, field: key, cfg: c, saved: c.value, def: c.default };
  }
  invSetting(inv, field) {
    return { key: `${inv.id}:${field}`, field, cfg: this.info.inverter_fields[field], saved: inv.values[field], def: inv.defaults[field] };
  }
  val(s) { return s.key in this.draft ? this.draft[s.key] : s.saved; }
  show(s) {
    const v = this.val(s);
    const text = this.t.s[s.field];
    if (s.cfg.options) return text[3][v]?.[0] ?? v;
    return `${this.num(v, 2)}${s.cfg.unit ? ` ${s.cfg.unit}` : ""}`;
  }
  id(s) { return `f-${s.key.replace(/[^a-zA-Z0-9_-]/g, "-")}`; }
  fill(text, s) {
    const v = Number(this.val(s));
    return text.replace("{v}", this.num(v, 2)).replace("{m}", this.num(500 - v));
  }

  item(s) {
    const t = this.t;
    const [label, summary, detail] = t.s[s.field];
    const open = this.open === s.key;
    const v = this.val(s);
    const changed = s.def !== undefined && s.def !== null && v !== s.def;
    let body = "";
    if (open) {
      const i = this.id(s);
      const [, , , up, down, tip] = t.s[s.field];
      let control;
      if (s.cfg.options) {
        control = `<div class="opts" role="radiogroup" aria-label="${esc(label)}">${s.cfg.options.map((o) =>
          `<button class="opt" role="radio" data-v="${esc(o)}" aria-checked="${o === v}"><span>${esc(t.s[s.field][3][o]?.[0] ?? o)}</span><small>${esc(t.s[s.field][3][o]?.[1] ?? "")}</small></button>`).join("")}</div>`;
      } else {
        const [lo, hi] = SLIDER[s.field] || [s.cfg.min, s.cfg.max];
        control = `<div class="num"><input type="range" id="${i}-r" aria-label="${esc(label)}" min="${Math.max(s.cfg.min, Math.min(lo, v))}" max="${Math.max(hi, v)}" step="${s.cfg.step}">
<span class="box"><input type="number" id="${i}" aria-label="${esc(label)}" min="${s.cfg.min}" max="${s.cfg.max}" step="${s.cfg.step}">${esc(s.cfg.unit)}</span></div>`;
      }
      const effects = s.cfg.options || !up ? "" :
        `<dl class="fx"><dt>${esc(t.ui.higher)}</dt><dd>${esc(up)}</dd><dt>${esc(t.ui.lower)}</dt><dd>${esc(down)}</dd></dl>`;
      const def = s.def === undefined || s.def === null ? "" : changed
        ? `${esc(t.ui.byDefault)} ${esc(this.show({ ...s, key: "-", saved: s.def }))} <button data-reset>${esc(t.ui.restore)}</button>`
        : esc(t.ui.isDefault);
      const err = this.errors[s.key] || (s.field in this.errors ? this.errors[s.field] : null);
      body = `<div class="edit"><p>${esc(this.fill(detail, s))}</p>${control}${effects}
<p class="tip"><b>${esc(t.ui.advice)}</b> ${esc(s.cfg.options ? t.s[s.field][4] : tip)}</p><div class="def">${def}</div>
${err ? `<p class="err">${esc(t.ui[err] || t.ui.invalid)}</p>` : ""}</div>`;
    }
    return `<li><button class="row" id="${this.id(s)}-b" aria-expanded="${open}"><span>${esc(label)}<small>${esc(summary)}</small></span><b class="${changed ? "ch" : ""}">${esc(this.show(s))}</b></button>${body}</li>`;
  }

  categories() {
    const out = Object.entries(LAYOUT).map(([cat, groups]) => [cat, groups.map(([g, keys]) => [this.t.groups[g], keys.map((k) => this.setting(k))])]);
    if (this.info.inverters.length) {
      out.splice(2, 0, ["inverters", this.info.inverters.map((inv) =>
        [[inv.name, this.t.groups.inv[1]], INV_FIELDS.map((f) => this.invSetting(inv, f))])]);
    }
    return out;
  }

  sets() {
    const t = this.t;
    const cats = this.categories();
    let html, list;
    if (this.cat === null) {
      list = ESSENTIAL.map((k) => this.setting(k));
      html = `<h2>${esc(t.ui.essential)}</h2><ul class="list">${list.map((s) => this.item(s)).join("")}</ul><h2>${esc(t.ui.all)}</h2><ul class="list">` +
        cats.map(([cat, groups]) => {
          const all = groups.flatMap((g) => g[1]);
          const c = all.filter((s) => s.def !== null && s.def !== undefined && this.val(s) !== s.def).length;
          return `<li><button class="row" id="k-${cat}"><span>${esc(t.cats[cat])}</span><b class="${c ? "ch" : ""}">${c ? `${c} ${esc(t.ui.customized)}` : `${all.length} ${esc(t.ui.count)}`}</b></button></li>`;
        }).join("") +
        `<li><button class="row" id="k-sensors"><span>${esc(t.ui.sensors)}</span><b></b></button></li></ul>`;
    } else {
      const groups = cats.find((c) => c[0] === this.cat)?.[1] || [];
      list = groups.flatMap((g) => g[1]);
      html = `<button class="back" id="bk">← ${esc(t.ui.back)}</button>` + groups.map(([[name, text], items]) =>
        `<h2 style="margin-top:12px">${esc(name)}</h2>${text ? `<p class="mut">${esc(text)}</p>` : ""}<ul class="list">${items.map((s) => this.item(s)).join("")}</ul>`).join("");
    }
    this.$("sets").innerHTML = html;
    if (this.cat === null) {
      cats.forEach(([cat]) => (this.$(`k-${cat}`).onclick = () => { this.cat = cat; this.open = null; this.sets(); this.$("bk").focus(); }));
      this.$("k-sensors").onclick = () => this.go("/config/integrations/integration/zero_export_limiter");
    } else {
      this.$("bk").onclick = () => { const c = this.cat; this.cat = null; this.open = null; this.sets(); this.$(`k-${c}`)?.focus(); };
    }
    for (const s of list) this.wire(s);
  }

  wire(s) {
    const b = this.$(`${this.id(s)}-b`);
    b.onclick = () => {
      this.open = this.open === s.key ? null : s.key;
      this.sets();
      const row = this.$(`${this.id(s)}-b`);
      row.focus();
      row.parentElement.scrollIntoView({ block: "nearest" });
    };
    if (this.open !== s.key) return;
    const li = b.parentElement;
    const set = (v) => {
      if (!s.cfg.options) v = Math.min(s.cfg.max, Math.max(s.cfg.min, Number(v)));
      if (!s.cfg.options && !Number.isFinite(v)) return;
      if (v === s.saved) delete this.draft[s.key];
      else this.draft[s.key] = v;
      delete this.errors[s.key];
      this.refresh(s, li);
    };
    if (s.cfg.options) {
      li.querySelectorAll(".opt").forEach((o) => (o.onclick = () => set(o.dataset.v)));
    } else {
      const box = this.$(this.id(s));
      const range = this.$(`${this.id(s)}-r`);
      box.onchange = () => set(box.value);
      range.oninput = () => set(range.value);
    }
    li.querySelector(".def").onclick = (ev) => { if (ev.target.matches("[data-reset]")) set(s.def); };
    this.paint(s);
  }

  refresh(s, li) {
    // redraw this row only, keeping the focused control
    const active = this.shadowRoot.activeElement?.id;
    const tmp = document.createElement("ul");
    tmp.innerHTML = this.item(s);
    li.replaceWith(tmp.firstElementChild);
    this.wire(s);
    if (active && this.$(active)) this.$(active).focus();
    this.bar();
  }

  paint(s) {
    if (s.cfg.options) return;
    const v = this.val(s);
    const box = this.$(this.id(s));
    const r = this.$(`${this.id(s)}-r`);
    if (this.shadowRoot.activeElement !== box) box.value = v;
    r.value = v;
    r.style.setProperty("--f", `${((v - r.min) / (r.max - r.min)) * 100}%`);
  }

  bar() {
    const n = Object.keys(this.draft).length;
    this.$("save").hidden = !n;
    this.$("sn").textContent = `${n} ${this.t.ui.changes}`;
  }

  async save() {
    const settings = {}, inverters = {};
    for (const [k, v] of Object.entries(this.draft)) {
      if (k.includes(":")) {
        const [id, f] = k.split(":");
        (inverters[id] ||= {})[f] = v;
      } else settings[k] = v;
    }
    this.$("ok").disabled = true;
    try {
      const r = await this._hass.callWS({ type: "zero_export_limiter/save", settings, inverters });
      this.errors = r.errors || {};
      if (Object.keys(this.errors).length) {
        const first = Object.keys(this.errors)[0];
        const key = first === "base" ? "eta_min" : first;
        if (key.includes(":")) this.cat = "inverters";
        else this.cat = Object.entries(LAYOUT).find(([, gs]) => gs.some(([, ks]) => ks.includes(key)))?.[0] ?? null;
        this.open = key;
        this.tab("regl");
        this.sets();
        this.shadowRoot.querySelector(".err")?.scrollIntoView({ block: "center" });
        this.toast(this.t.ui[this.errors[first]] || this.t.ui.invalid);
      } else {
        this.draft = {};
        this.toast(this.t.ui.saved);
        this.reload();
      }
    } catch (err) {
      this.toast(this.t.ui.saveFailed);
    }
    this.$("ok").disabled = false;
    this.bar();
  }

  // ------------------------------------------------------------ inverters tab
  invList() {
    const u = this.t.ui;
    this.$("invs").innerHTML = this.info.inverters.map((inv, i) =>
      `<li class="inv"><div><h3>${esc(inv.name)}</h3><button id="q${i}">${esc(u.adjust)}</button></div><div class="bar"><u id="u${i}"></u><i id="l${i}"></i></div>
<div><span id="p${i}"></span><span id="w${i}"></span></div><small id="a${i}"></small></li>`).join("") ||
      `<li class="inv">${esc(u.none)}</li>`;
    this.info.inverters.forEach((inv, i) => (this.$(`q${i}`).onclick = () => {
      this.cat = "inverters";
      this.open = `${inv.id}:max_power`;
      this.tab("regl");
      this.sets();
      this.$(`${this.id(this.invSetting(inv, "max_power"))}-b`).focus();
    }));
  }
}

customElements.define("zero-export-limiter-panel", ZeroExportLimiterPanel);
