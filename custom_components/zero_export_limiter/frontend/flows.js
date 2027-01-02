// Alternative live diagrams for the panel. Each view is a function
// (svg, ctx) => { set(state), move(dt, state) }: set() redraws the values,
// move() only advances the light trails. ctx: { invs: [{name, max, inputs}],
// u: translations, W: watt formatter }. state: { p: [W], lim: [W|null],
// t: production, g: grid (+ import, - export), h: home, known, sun, cloud }.

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const short = (s, n = 14) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const sum = (a) => a.reduce((x, y) => x + y, 0);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const MIN = 3; // W under which a flow counts as stopped

// One shade per inverter, from pale to deep amber.
const shade = (i, n) => {
  const f = n > 1 ? i / (n - 1) : 0.5;
  return f <= 0.5
    ? `color-mix(in srgb,var(--s1) ${Math.round(f * 200)}%,var(--s0))`
    : `color-mix(in srgb,var(--s2) ${Math.round((f - 0.5) * 200)}%,var(--s1))`;
};
const text = (x, y, cls, id, s = "") => `<text x="${x}" y="${y}" class="${cls}"${id ? ` data-i="${id}"` : ""}>${esc(s)}</text>`;
const attrs = (el, o) => { for (const k in o) el.setAttribute(k, o[k]); };
const put = (el, s) => { if (el.textContent !== s) el.textContent = s; };
const collect = (svg) => {
  const map = {};
  for (const el of svg.querySelectorAll("[data-i]")) map[el.dataset.i] = el;
  return map;
};

const TAIL = [[46, 0.18], [26, 0.35], [8, 1]];
const comet = (id, d, color, w, gap, tail = TAIL) =>
  `<g class="cm" data-i="${id}" fill="none" stroke="${color}" stroke-linecap="round">${tail.map(([l, o]) =>
    `<path d="${d}" stroke-width="${w}" opacity="${o}" stroke-dasharray="${l} ${gap - l}" data-l="${l}"/>`).join("")}</g>`;
// Slide a trail; `reverse` runs it from the end of the path to its start.
const slide = (g, pos, on, reverse) => {
  const o = String(on);
  if (g.style.opacity !== o) g.style.opacity = o;
  if (!on) return;
  for (const p of g.children) p.style.strokeDashoffset = reverse ? pos : p.dataset.l - pos;
};
const clock = () => {
  const at = {};
  return (key, watts, dt, gap) => (at[key] = ((at[key] || 0) + (40 + Math.min(190, watts * 0.13)) * dt) % gap);
};
const flowing = (w) => (Math.abs(w) > MIN ? 1 : 0);
const gridWords = (s, { u, W }) => [s.known ? W(Math.abs(s.g)) : "—", s.g < 0 ? u.export : u.import];
const homeWords = (s, { W }) => (s.known ? W(s.h) : "—");
const limited = (lim, max) => lim !== null && lim < max - 2;

// ------------------------------------------------------------ ribbons
function ribbons(svg, ctx) {
  const { invs, u, W } = ctx;
  const n = invs.length;
  const H = Math.max(600, 330 + 82 * (n + 1));
  const colors = [...invs.map((_, i) => shade(i, n)), "var(--grid)"];
  const STREAKS = [0, 1, 2];
  svg.setAttribute("viewBox", `0 0 640 ${H}`);
  svg.innerHTML = colors.map((c, i) =>
    `<path data-i="r${i}" fill="${c}" opacity=".5"/><rect data-i="b${i}" x="158" width="7" rx="3" fill="${c}"/>`).join("") +
    `<path data-i="sun" fill="var(--sun)" opacity=".38"/><path data-i="grid" fill="var(--grid)" opacity=".45"/><path data-i="out" fill="var(--red)" opacity=".6"/>
<rect data-i="mid" x="322" width="7" rx="3" fill="var(--ink)"/><rect data-i="home" x="468" width="7" rx="3" fill="var(--ink)"/><rect data-i="outb" x="468" width="7" rx="3" fill="var(--red)"/>
<g class="cm" fill="none" stroke="#fff" stroke-linecap="round" stroke-width="2.5">${[...colors, 0, 0].map((_, i) =>
      STREAKS.map((j) => `<path data-i="k${i}-${j}" stroke-dasharray="26 104" opacity=".55"/>`).join("")).join("")}</g>` +
    [...invs.map((v) => short(v.name)), u.import].map((name, i) =>
      text(8, 0, "l s", `n${i}`, name) + text(8, 0, "v s", `v${i}`) + (i < n ? text(8, 0, "l s", `l${i}`) : "")).join("") +
    text(486, 0, "l s", "hl", u.home) + text(486, 0, "h s", "hv") + text(486, 0, "l s", "xl", u.export) + text(486, 0, "v s", "xv") +
    text(325, 0, "l", "tt");
  const el = collect(svg);
  const step = clock();
  const curve = (x0, y0, x1, y1) => { const m = (x0 + x1) / 2; return `M${x0} ${y0}C${m} ${y0} ${m} ${y1} ${x1} ${y1}`; };
  const band = (x0, y0, x1, y1, h) => { const m = (x0 + x1) / 2; return `${curve(x0, y0, x1, y1)}V${y1 + h}C${m} ${y1 + h} ${m} ${y0 + h} ${x0} ${y0 + h}Z`; };
  const streak = (i, x0, y0, x1, y1, h) => {
    const count = h < 3 ? 0 : h < 24 ? 1 : h < 60 ? 2 : 3;
    for (const j of STREAKS) {
      const e = el[`k${i}-${j}`];
      e.style.display = j < count ? "" : "none";
      const o = (h * (j + 1)) / (count + 1);
      if (j < count) e.setAttribute("d", curve(x0, y0 + o, x1, y1 + o));
    }
  };
  return {
    set(s) {
      const src = [...s.p, Math.max(0, s.g)];
      const out = Math.max(0, -s.g);
      const total = sum(src);
      const k = 330 / Math.max(total, 300);
      const hs = src.map((p) => p * k);
      const slots = hs.map((h, i) => Math.max(h, i < n ? 76 : 54));
      let y = H / 2 - (sum(slots) + 14 * n) / 2;
      let my = H / 2 - (total * k) / 2;
      const m0 = my;
      const top = Math.min(y, m0);
      src.forEach((p, i) => {
        const y0 = y + (slots[i] - hs[i]) / 2;
        const c = y + slots[i] / 2;
        const lim = i < n && limited(s.lim[i], invs[i].max);
        attrs(el[`r${i}`], { d: band(161, y0, 325, my, hs[i]) });
        attrs(el[`b${i}`], { y: y0, height: Math.max(3, hs[i]) });
        attrs(el[`n${i}`], { y: c - (lim ? 20 : 8) });
        attrs(el[`v${i}`], { y: c + (lim ? 7 : 19) });
        put(el[`v${i}`], i === n && !s.known ? "—" : W(p));
        if (i < n) {
          attrs(el[`l${i}`], { y: c + 30 });
          put(el[`l${i}`], lim ? `${u.limit} ${W(s.lim[i])}` : "");
        }
        streak(i, 161, y0, 325, my, hs[i]);
        y += slots[i] + 14;
        my += hs[i];
      });
      const hh = (total - out) * k;
      const oh = out * k;
      const gh = hs[n];
      const gap = 70 * clamp(oh / 4, 0, 1);
      const o = H / 2 - (hh + oh + gap) / 2;
      const ey = o + hh + gap;
      attrs(el.sun, { d: band(325, m0, 471, o, hh - gh) });
      attrs(el.grid, { d: band(325, m0 + hh - gh, 471, o + hh - gh, gh) });
      attrs(el.out, { d: band(325, m0 + hh, 471, ey, oh) });
      attrs(el.mid, { y: m0, height: Math.max(3, total * k) });
      attrs(el.home, { y: o, height: Math.max(3, hh) });
      attrs(el.outb, { y: ey, height: oh });
      streak(n + 1, 325, m0, 471, o, hh);
      streak(n + 2, 325, m0 + hh, 471, ey, oh);
      attrs(el.hl, { y: o + hh / 2 - 20 });
      attrs(el.hv, { y: o + hh / 2 + 18 });
      put(el.hv, homeWords(s, ctx));
      for (const e of [el.xl, el.xv]) e.style.display = out > MIN ? "" : "none";
      attrs(el.xl, { y: ey + oh / 2 + 4 });
      attrs(el.xv, { y: ey + oh / 2 + 30 });
      put(el.xv, W(out));
      attrs(el.tt, { y: Math.max(24, top - 16) });
      put(el.tt, s.t > MIN ? `${u.production} ${W(s.t)}` : "");
    },
    move(dt, s) {
      [...s.p, Math.max(0, s.g), s.h, Math.max(0, -s.g)].forEach((p, i) => {
        const a = step(i, p, dt, 130);
        for (const j of STREAKS) el[`k${i}-${j}`].style.strokeDashoffset = 26 - a - j * 43;
      });
    },
  };
}

// ------------------------------------------------------------ house
const SKY = { day: [[36, 88, 124], [121, 169, 189]], grey: [[58, 73, 83], [119, 135, 143]], night: [[11, 19, 32], [36, 54, 76]] };
function house(svg, ctx) {
  const { invs, u, W } = ctx;
  const n = invs.length;
  const count = sum(invs.map((v) => v.inputs));
  const gap = 0.03;
  const pitch = Math.min(0.14, (0.92 - gap * (n - 1)) / count);
  const roof = (a, b) => { const l = 132 - 72 * b, r = 428 + 72 * b; return [l + (r - l) * a, 150 + 150 * b]; };
  let a = 0.5 - (pitch * count + gap * (n - 1)) / 2;
  const modules = [];
  const centers = invs.map((v, i) => {
    const start = a;
    for (let j = 0; j < v.inputs; j++, a += pitch) {
      const at = (x, y) => roof(a + pitch * (0.04 + 0.92 * x), 0.13 + 0.72 * y).map((c) => c.toFixed(1)).join(" ");
      const shape = `M${at(0, 0)}L${at(1, 0)}L${at(1, 1)}L${at(0, 1)}Z`;
      modules.push(`<path d="${shape}" fill="#12283d" stroke="#9db4c4" stroke-width="1.5"/><path class="g${i}" d="${shape}" fill="url(#zh-lit)"/>
<path d="M${at(0.5, 0)}L${at(0.5, 1)}M${at(0, 0.25)}L${at(1, 0.25)}M${at(0, 0.5)}L${at(1, 0.5)}M${at(0, 0.75)}L${at(1, 0.75)}" stroke="#c9dae5" stroke-opacity=".35"/>`);
    }
    const mid = (start + a) / 2;
    a += gap;
    return mid;
  });
  // Labels above the roof, pushed apart so that they never overlap.
  const space = Math.min(124, 440 / n);
  const size = Math.min(1, space / 116);
  const lx = centers.map((c) => roof(c, 0.13)[0]);
  for (let i = 1; i < n; i++) lx[i] = Math.max(lx[i], lx[i - 1] + space);
  const shift = Math.max(0, lx[n - 1] - 470);
  for (let i = n - 1; i >= 0; i--) lx[i] = Math.min(lx[i], i === n - 1 ? 470 : lx[i + 1] - space);
  const spare = Math.min(shift ? 0 : (470 - lx[n - 1]), Math.max(0, 62 - lx[0]));
  for (let i = 0; i < n; i++) lx[i] += spare;
  const wires = centers.map((c) => {
    const x = clamp(roof(c, 0.9)[0], 104, 456);
    if (Math.abs(x - 280) < 14) return `M${x} 284V300L280 314V352`;
    return `M${x} 284V314H${x < 280 ? 268 : 292}Q280 314 280 326V352`;
  });
  const windowAt = (x) => `<rect x="${x}" y="368" width="56" height="70" rx="2" fill="#2a3a46"/><rect class="w" x="${x}" y="368" width="56" height="70" rx="2" fill="#ffd98c"/>
<path d="M${x + 28} 368v70M${x} 400h56" stroke="#e9eef1" stroke-width="3"/><path d="M${x - 5} 441h66" stroke="#e9eef1" stroke-width="5"/>`;
  svg.setAttribute("viewBox", "0 0 640 600");
  svg.innerHTML = `<defs><linearGradient id="zh-sky" x2="0" y2="1"><stop data-i="s0"/><stop data-i="s1" offset="1"/></linearGradient>
<linearGradient id="zh-lit" x2="1" y2="1"><stop stop-color="#ffe3a0"/><stop offset="1" stop-color="#f09a2b"/></linearGradient>
<linearGradient id="zh-wall" x2="1"><stop stop-color="#54646f"/><stop offset="1" stop-color="#43525c"/></linearGradient>
<radialGradient id="zh-halo"><stop stop-color="#ffe9b0" stop-opacity=".75"/><stop offset="1" stop-color="#ffe9b0" stop-opacity="0"/></radialGradient>
<clipPath id="zh-clip"><rect width="640" height="600" rx="14"/></clipPath></defs>
<g clip-path="url(#zh-clip)"><rect width="640" height="600" fill="url(#zh-sky)"/>
<g data-i="sun"><circle cx="572" cy="88" r="92" fill="url(#zh-halo)"/><circle cx="572" cy="88" r="28" fill="#ffe6a3"/></g>
<g data-i="cloud" fill="#c5d0d6"><path d="M522 124a20 20 0 0 1 6-39a31 31 0 0 1 58-7a24 24 0 0 1 38 18a15 15 0 0 1-3 28z"/><path opacity=".5" d="M30 44a12 12 0 0 1 4-23a19 19 0 0 1 36-3a14 14 0 0 1 21 11a9 9 0 0 1-1 15z"/></g>
<path d="M0 452Q150 408 330 440T640 418V600H0Z" fill="#2c4a46"/><path d="M0 494H640V600H0Z" fill="#1c2f31"/>
<path d="M90 296H470V496H90Z" fill="url(#zh-wall)"/><path d="M90 300H470V318H90Z" opacity=".22"/><path d="M132 150H428L500 300H60Z" fill="#26323a"/><path d="M60 300H500V307H60Z" fill="#dfe6ea"/><path d="M130 146H430V152H130Z" fill="#8b9aa3"/>
${modules.join("")}${windowAt(112)}${windowAt(392)}
<g fill="none" stroke="#1f2b32" stroke-width="7" stroke-linecap="round">${wires.map((d) => `<path d="${d}"/>`).join("")}</g>${wires.map((d, i) => comet(`c${i}`, d, "#ffd27a", 4, 110)).join("")}
<path d="M572 496V206" stroke="#54453b" stroke-width="9"/><path d="M540 222H604M546 240H598" stroke="#54453b" stroke-width="6"/>
<path d="M548 222Q540 300 494 296" fill="none" stroke="#101a20" stroke-width="5"/>${comet("cg", "M548 222Q540 300 494 296", "#8fd0ff", 4, 110)}
<path d="M604 222Q625 236 640 236M598 240Q622 254 640 254" stroke="#101a20" stroke-width="2" fill="none"/>
<path d="${centers.map((c, i) => `M${lx[i]} 128L${roof(c, 0.13).join(" ")}`).join("")}" stroke="#fff" stroke-opacity=".6"/></g>` +
    invs.map((v, i) => `<g transform="translate(${lx[i]} 120) scale(${size})">${text(0, -50, "l", "", short(v.name, 13))}${text(0, -23, "v", `v${i}`)}${text(0, -3, "l", `l${i}`)}</g>`).join("") +
    text(280, 412, "h", "hv") + text(280, 438, "l", "", u.home) + text(90, 538, "l s", "", u.production) + text(90, 568, "v s", "t") +
    text(600, 538, "l e", "gl") + text(600, 568, "v e", "gv");
  const el = collect(svg);
  const lit = invs.map((_, i) => [...svg.querySelectorAll(`.g${i}`)]);
  const lamps = [...svg.querySelectorAll(".w")];
  const step = clock();
  return {
    set(s) {
      const mix = (k) => SKY.night[k].map((v, j) => {
        const day = SKY.day[k][j] + (SKY.grey[k][j] - SKY.day[k][j]) * s.cloud;
        return Math.round(v + (day - v) * s.sun);
      });
      el.s0.setAttribute("stop-color", `rgb(${mix(0)})`);
      el.s1.setAttribute("stop-color", `rgb(${mix(1)})`);
      el.sun.style.opacity = s.sun * (1 - 0.75 * s.cloud);
      el.cloud.style.opacity = s.cloud * (0.35 + 0.65 * s.sun);
      for (const e of lamps) e.style.opacity = 1 - s.sun * (0.75 - 0.4 * s.cloud);
      s.p.forEach((p, i) => {
        put(el[`v${i}`], W(p));
        put(el[`l${i}`], limited(s.lim[i], invs[i].max) ? `${u.limit} ${W(s.lim[i])}` : "");
        const o = p > MIN ? 0.2 + 0.8 * Math.min(1, p / invs[i].max) : 0;
        for (const e of lit[i]) e.style.opacity = o;
      });
      put(el.hv, homeWords(s, ctx));
      put(el.t, W(s.t));
      const [v, l] = gridWords(s, ctx);
      put(el.gv, v);
      put(el.gl, l);
      el.gv.style.fill = s.g < 0 ? "#ffb0a8" : "#bfe3ff";
      el.cg.setAttribute("stroke", s.g < 0 ? "#ff8378" : "#8fd0ff");
    },
    move(dt, s) {
      s.p.forEach((p, i) => slide(el[`c${i}`], step(i, p, dt, 110), flowing(p)));
      slide(el.cg, step("g", Math.abs(s.g), dt, 110), flowing(s.g), s.g < 0);
    },
  };
}

// ------------------------------------------------------------ ring
function ring(svg, ctx) {
  const { invs, u, W } = ctx;
  const n = invs.length;
  const width = Math.max(640, n * 150);
  const cx = width / 2, cy = 350, R = 118, r = 54;
  const around = 2 * Math.PI * R;
  const span = 2 * Math.PI * r * 0.75;
  const gapX = n > 1 ? Math.min(216, (width - 160) / (n - 1)) : 0;
  const spots = invs.map((_, i) => {
    const d = (i - (n - 1) / 2) * gapX;
    return [cx + d, 102 + 68 * Math.min(1, (d / 216) ** 2)];
  });
  const links = spots.map(([x, y]) => {
    const len = Math.hypot(cx - x, cy - y);
    const ux = (cx - x) / len, uy = (cy - y) / len;
    return `M${x + ux * (r + 14)} ${y + uy * (r + 14)}L${cx - ux * (R + 14)} ${cy - uy * (R + 14)}`;
  });
  const gridLink = `M${cx} 556V${cy + R + 14}`;
  const colors = [...invs.map((_, i) => shade(i, n)), "var(--grid)"];
  const arc = ([x, y], color, id) =>
    `<circle${id ? ` data-i="${id}"` : ""} cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${color}" stroke-width="8" stroke-linecap="round" stroke-dasharray="${id ? 0 : span} 999" transform="rotate(135 ${x} ${y})"/>`;
  svg.setAttribute("viewBox", `0 0 ${width} 620`);
  svg.innerHTML = `<g fill="none" stroke="var(--pipe)" stroke-width="5" stroke-linecap="round">${[...links, gridLink].map((d) => `<path d="${d}"/>`).join("")}</g>` +
    links.map((d, i) => comet(`c${i}`, d, colors[i], 5, 70)).join("") + comet("cg", gridLink, "var(--grid)", 5, 70) +
    `<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="var(--pipe)" stroke-width="22"/>` +
    colors.map((c, i) => `<circle data-i="s${i}" cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="${c}" stroke-width="22" transform="rotate(-90 ${cx} ${cy})"/>`).join("") +
    invs.map((v, i) => {
      const [x, y] = spots[i];
      return arc(spots[i], "var(--pipe)") + arc(spots[i], colors[i], `a${i}`) +
        `<path data-i="k${i}" d="M${x + r - 9} ${y}h18" stroke="var(--ink)" stroke-width="3" stroke-linecap="round"/>` +
        text(x, y - r - 14, "l", "", short(v.name)) + text(x, y + 9, "v", `v${i}`);
    }).join("") +
    text(cx, cy - 34, "l", "", u.home) + text(cx, cy + 10, "h", "hv") + text(cx, cy + 42, "l", "pc") +
    text(cx, 584, "v", "gv") + text(cx, 608, "l", "gl");
  const el = collect(svg);
  const step = clock();
  return {
    set(s) {
      const src = [...s.p, Math.max(0, s.g)];
      const total = sum(src) || 1;
      let at = 0;
      src.forEach((p, i) => {
        const l = (p / total) * around;
        const cut = l > 12 && l < around - 1 ? 4 : 0;
        attrs(el[`s${i}`], { "stroke-dasharray": `${Math.max(0, l - cut)} ${around}`, "stroke-dashoffset": -at });
        el[`s${i}`].style.display = l < 1 ? "none" : "";
        at += l;
      });
      s.p.forEach((p, i) => {
        const { max } = invs[i];
        attrs(el[`a${i}`], { "stroke-dasharray": `${Math.min(1, p / max) * span} 999` });
        el[`a${i}`].style.display = p > MIN ? "" : "none";
        const f = s.lim[i] === null ? 1 : clamp(s.lim[i] / max, 0, 1);
        attrs(el[`k${i}`], { transform: `rotate(${135 + 270 * f} ${spots[i].join(" ")})` });
        put(el[`v${i}`], W(p));
      });
      put(el.hv, homeWords(s, ctx));
      put(el.pc, s.known && s.h > 0 ? u.solarShare.replace("{v}", Math.round(Math.min(1, s.t / s.h) * 100)) : "");
      const [v, l] = gridWords(s, ctx);
      put(el.gv, v);
      put(el.gl, l);
      const color = s.g < 0 ? "var(--red)" : "var(--grid)";
      el.gv.style.fill = color;
      el.cg.setAttribute("stroke", color);
    },
    move(dt, s) {
      s.p.forEach((p, i) => slide(el[`c${i}`], step(i, p, dt, 70), flowing(p)));
      slide(el.cg, step("g", Math.abs(s.g), dt, 70), flowing(s.g), s.g < 0);
    },
  };
}

// ------------------------------------------------------------ circuit board
function board(svg, ctx) {
  const { invs, u, W } = ctx;
  const n = invs.length;
  const P = 9; // distance between two traces
  const tracesFor = (unit) => invs.map((v) => Math.max(1, Math.ceil(v.max / unit)));
  let unit = 100;
  for (const k of [200, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000]) if (sum(tracesFor(unit)) > 20) unit = k;
  const counts = tracesFor(unit);
  const pads = invs.map((v) => Math.min(8, v.inputs));
  const widths = invs.map((_, i) => Math.max(150, counts[i] * P + 24, pads[i] * 34 + 24));
  const width = Math.max(640, sum(widths) + 28 * (n + 1));
  const cx = width / 2;
  const space = (width - sum(widths)) / (n + 1);
  let left = space;
  const xs = widths.map((w) => { const x = left + w / 2; left += w + space; return x; });
  const all = sum(counts);
  let k = 0;
  const routes = [];
  counts.forEach((c, i) => {
    for (let j = 0; j < c; j++) routes.push([i, j, xs[i] + (j - (c - 1) / 2) * P, cx + (k++ - (all - 1) / 2) * P]);
  });
  const Y = Math.max(350, 206 + Math.max(...routes.map(([, , x, t]) => Math.abs(t - x))));
  const traces = routes.map(([i, j, x, t]) => [i, j, `M${x} 158V178L${t} ${178 + Math.abs(t - x)}V${Y - 2}`, x, t]);
  for (let j = 0; j < 8; j++) traces.push([n, j, `M${cx + (j - 3.5) * P} ${Y + 176}V${Y + 100}`]);
  const lamp = (i) => (i === n ? "var(--grid)" : "var(--sun)");
  const chip = (x, y, w, h) => `<rect x="${x - w / 2}" y="${y}" width="${w}" height="${h}" rx="8" fill="var(--card)" stroke="var(--mut)" stroke-width="1.5"/><circle cx="${x - w / 2 + 12}" cy="${y + 12}" r="3" fill="var(--mut)"/>`;
  const hole = (x, y) => `<circle cx="${x}" cy="${y}" r="3"/>`;
  svg.setAttribute("viewBox", `0 0 ${width} ${Y + 256}`);
  svg.innerHTML = `<g fill="none" stroke="var(--pipe)" stroke-width="4">${traces.map((t) => `<path d="${t[2]}"/>`).join("")}</g>` +
    traces.map(([i, , d], q) => `<path data-i="l${q}" d="${d}" fill="none" stroke="${lamp(i)}" stroke-width="4"/>${comet(`c${q}`, d, lamp(i), 3.5, 150, [[26, 0.4], [8, 1]])}`).join("") +
    `<g fill="var(--card)" stroke="var(--mut)" stroke-width="2">${traces.map(([i, , , x, t]) => (i === n ? "" : hole(x, 160) + hole(t, Y - 5))).join("")}</g>` +
    invs.map((v, i) => {
      const x = xs[i];
      const pins = Array.from({ length: pads[i] }, (_, j) => `x="${x + (j - (pads[i] - 1) / 2) * 34 - 9}" y="22" width="18" height="24" rx="3"`);
      return pins.map((p) => `<rect ${p} fill="var(--pipe)"/><rect class="g${i}" ${p} fill="var(--sun)"/>`).join("") + chip(x, 40, widths[i], 116) +
        text(x, 70, "l", "", short(v.name)) + text(x, 104, "v", `v${i}`) +
        `<rect x="${x - 54}" y="126" width="108" height="6" rx="3" fill="var(--track)"/><rect data-i="f${i}" x="${x - 54}" y="126" height="6" rx="3" fill="var(--sun)"/><rect data-i="k${i}" y="121" width="2.5" height="16" fill="var(--ink)"/>`;
    }).join("") +
    chip(cx, Y, Math.max(250, all * P + 30), 100) + text(cx, Y + 54, "h", "hv") + text(cx, Y + 82, "l", "", u.home) +
    chip(cx, Y + 172, 220, 76) + text(cx, Y + 206, "v", "gv") + text(cx, Y + 232, "l", "gl") +
    text(width - 20, Y + 144, "l e", "", u.trace.replace("{v}", W(unit)));
  const el = collect(svg);
  const pins = invs.map((_, i) => [...svg.querySelectorAll(`.g${i}`)]);
  const step = clock();
  const level = (s, i, j) => {
    const w = i === n ? Math.abs(s.g) : s.p[i];
    const f = clamp(w / unit - j, 0, 1);
    return w > MIN && f > 0 ? 0.35 + 0.65 * f : 0;
  };
  return {
    set(s) {
      const color = s.g < 0 ? "var(--red)" : "var(--grid)";
      traces.forEach(([i, j], q) => {
        el[`l${q}`].style.opacity = level(s, i, j) * 0.5;
        if (i !== n) return;
        el[`l${q}`].setAttribute("stroke", color);
        el[`c${q}`].setAttribute("stroke", color);
      });
      s.p.forEach((p, i) => {
        const f = Math.min(1, p / invs[i].max);
        put(el[`v${i}`], W(p));
        attrs(el[`f${i}`], { width: f * 108 });
        attrs(el[`k${i}`], { x: xs[i] - 55 + 108 * (s.lim[i] === null ? 1 : clamp(s.lim[i] / invs[i].max, 0, 1)) });
        for (const e of pins[i]) e.style.opacity = p > MIN ? 0.25 + 0.75 * f : 0;
      });
      put(el.hv, homeWords(s, ctx));
      const [v, l] = gridWords(s, ctx);
      put(el.gv, v);
      put(el.gl, l);
      el.gv.style.fill = color;
    },
    move(dt, s) {
      const at = [...s.p, Math.abs(s.g)].map((p, i) => step(i, p, dt, 150));
      traces.forEach(([i, j], q) => slide(el[`c${q}`], (at[i] + j * 41) % 150, level(s, i, j), i === n && s.g < 0));
    },
  };
}

export const VIEWS = { ribbons, house, ring, board };
