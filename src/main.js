{
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 4) => { if (v == null || !isFinite(v)) return "–"; const a = Math.abs(v); if (a !== 0 && (a < 1e-3 || a >= 1e6)) return v.toExponential(2); return String(+v.toPrecision(d)); };
const clone = (o) => JSON.parse(JSON.stringify(o));
const today = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
const TAB10 = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"];
const LINEC = ["#0000ff", "#008000", "#ff0000", "#00bfbf", "#bf00bf", "#bfbf00", "#000000", "#ff7f0e"];
const KINDNAME = { frf: "Frequency response", eig: "Eigenfrequencies", time: "Time domain" };

/* ---------------- project model ---------------- */
const DEF = () => ({
  version: 1,
  info: { name: "Room 2D", engineer: "", location: "", date: today(), comment: "" },
  geo: { dim: 2, domain: "interior", shape: "rect", Lx: 5, Ly: 4, R: 0.5, cx: 2, cy: 1.5, poly: "0, 0\n4, 0\n4, 3\n2, 4\n0, 3", H: 2.5, h: 0.15, hole: { on: false, cx: 2.5, cy: 2, r: 0.4 } },
  mat: { type: "air", name: "Air", T: 20, p0: 101325, rho: 1000, c: 1480, eta: 0, sigma: 20000, d: 0.05 },
  bcs: {},
  sources: [],
  inc: { on: false, A: 1, phi: 0, theta: 0 },
  probes: [],
  run: { frf: true, eig: false, time: false },
  frf: { f0: 20, f1: 200, n: 91, spacing: "lin", field: true },
  eig: { n: 12, fs: 0 },
  time: { tend: 0.05, dt: 0, snaps: 120, signal: { type: "burst", f0: 100, cycles: 4 } },
  bem: { extent: 1.5 },
  ui: { page: "project", sel: null, res: { view: "resp", q: "spl", band: "narrow", wt: "Z", idx: 0, t: 0, cmap: "auto", disp: "surface", layer: 0.5, anim: false } },
});
const merge = (a, b) => { for (const k in b) { if (b[k] && typeof b[k] === "object" && !Array.isArray(b[k]) && a[k] && typeof a[k] === "object") merge(a[k], b[k]); else a[k] = b[k]; } return a; };
const EXAMPLES = [
  { name: "Room 2D – modes and response", p: {
    info: { name: "Room 2D", comment: "5 × 4 m room section. One absorbing wall (α = 0.3), point source in a corner. Frequency response 20–200 Hz and the first 12 room modes." },
    geo: { dim: 2, domain: "interior", shape: "rect", Lx: 5, Ly: 4, h: 0.15 },
    bcs: { "x = Lx": { type: "absorption", alpha: 0.3 } },
    sources: [{ name: "S1", x: 0.6, y: 0.7, z: 1, Q: 0.001, on: true }],
    probes: [{ name: "P1", x: 4.3, y: 3.4, z: 1.2 }, { name: "P2", x: 2.5, y: 2.0, z: 1.2 }],
    run: { frf: true, eig: true, time: false }, frf: { f0: 20, f1: 200, n: 91, spacing: "lin" }, eig: { n: 12, fs: 0 } } },
  { name: "Expansion chamber muffler 2D", p: {
    info: { name: "Muffler 2D", comment: "Expansion chamber, 50 mm pipes. Piston at the inlet (Edge 12), anechoic outlet (Edge 6). Frequency response and a 3-cycle tone burst at 800 Hz." },
    geo: { dim: 2, domain: "interior", shape: "polygon", h: 0.02, poly: "0, -0.025\n0.3, -0.025\n0.3, -0.15\n0.8, -0.15\n0.8, -0.025\n1.1, -0.025\n1.1, 0.025\n0.8, 0.025\n0.8, 0.15\n0.3, 0.15\n0.3, 0.025\n0, 0.025" },
    bcs: { "Edge 12": { type: "velocity", vn: 0.01, phase: 0 }, "Edge 6": { type: "radiation" } },
    sources: [], probes: [{ name: "Inlet", x: 0.1, y: 0, z: 0 }, { name: "Outlet", x: 1.0, y: 0, z: 0 }],
    run: { frf: true, eig: false, time: true }, frf: { f0: 50, f1: 2000, n: 120, spacing: "lin" },
    time: { tend: 0.008, dt: 0, snaps: 160, signal: { type: "burst", f0: 800, cycles: 3 } } } },
  { name: "Shoebox room 3D", p: {
    info: { name: "Shoebox room 3D", comment: "4 × 3 × 2.5 m room. Absorbing ceiling (α = 0.5), source near a corner, listener at the opposite side." },
    geo: { dim: 3, domain: "interior", shape: "rect", Lx: 4, Ly: 3, H: 2.5, h: 0.3 },
    bcs: { "z = H": { type: "absorption", alpha: 0.5 } },
    sources: [{ name: "S1", x: 0.5, y: 0.5, z: 0.5, Q: 0.001, on: true }],
    probes: [{ name: "Listener", x: 3.2, y: 2.2, z: 1.2 }],
    run: { frf: true, eig: true, time: false }, frf: { f0: 20, f1: 150, n: 66, spacing: "lin" }, eig: { n: 15, fs: 0 } } },
  { name: "Scattering by a cylinder 2D (BEM)", p: {
    info: { name: "Cylinder scattering", comment: "Rigid cylinder, radius 0.5 m, in a plane wave travelling in +x. Result points in front and in the shadow." },
    geo: { dim: 2, domain: "exterior", shape: "circle", R: 0.5, h: 0.04, hole: { on: false } },
    bcs: {}, sources: [], inc: { on: true, A: 1, phi: 0, theta: 0 },
    probes: [{ name: "Front", x: -1, y: 0, z: 0 }, { name: "Shadow", x: 1.5, y: 0, z: 0 }],
    run: { frf: true, eig: false, time: false }, frf: { f0: 50, f1: 1000, n: 40, spacing: "log" } } },
  { name: "Loudspeaker cabinet 3D (BEM)", p: {
    info: { name: "Loudspeaker cabinet", comment: "0.3 × 0.25 × 0.4 m closed box. The front baffle (y = 0) vibrates with 1 cm/s. Result points 1 m in front and 1 m to the side." },
    geo: { dim: 3, domain: "exterior", shape: "rect", Lx: 0.3, Ly: 0.25, H: 0.4, h: 0.05, hole: { on: false } },
    bcs: { "y = 0": { type: "velocity", vn: 0.01, phase: 0 } }, sources: [], inc: { on: false, A: 1, phi: 0, theta: 0 },
    probes: [{ name: "Front 1 m", x: 0.15, y: -1, z: 0.2 }, { name: "Side 1 m", x: 1.3, y: 0.125, z: 0.2 }],
    run: { frf: true, eig: false, time: false }, frf: { f0: 50, f1: 1000, n: 25, spacing: "log" } } },
];
const exProject = (i) => { const p = merge(DEF(), clone(EXAMPLES[i].p)); return p; };

let S = exProject(0), studies = [], mesh = null, dirty = false, studySeq = 1;
const LSKEY = "sienna.project.v1";

/* ---------------- binding ---------------- */
const getP = (path, o = S) => path.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
const setP = (path, v) => { const ks = path.split("."); let o = S; for (let i = 0; i < ks.length - 1; i++) { if (o[ks[i]] == null) o[ks[i]] = {}; o = o[ks[i]]; } o[ks[ks.length - 1]] = v; };
const showFns = new Map();
function refreshShow() {
  $$("[data-show]").forEach((e) => { let f = showFns.get(e.dataset.show); if (!f) { f = new Function("S", "return (" + e.dataset.show + ")"); showFns.set(e.dataset.show, f); } let ok = false; try { ok = f(S); } catch (_) {} e.hidden = !ok; });
}
function syncInputs() {
  $$("[data-bind]").forEach((e) => { if (e === document.activeElement) return; const v = getP(e.dataset.bind); if (e.type === "checkbox") e.checked = !!v; else e.value = v == null ? "" : v; });
  refreshShow();
}
function readVal(e) { if (e.type === "checkbox") return e.checked; if (e.type === "number" || e.type === "range" || e.dataset.num) { const v = parseFloat(e.value); return isFinite(v) ? v : 0; } return e.value; }
document.addEventListener("input", (e) => {
  const t = e.target;
  if (t.dataset.bind) { setP(t.dataset.bind, readVal(t)); changed(t.dataset.bind); }
  else if (t.dataset.bc) { bcSet(t.dataset.bc, t.type === "number" ? (isFinite(parseFloat(t.value)) ? parseFloat(t.value) : 0) : t.value); }
});
document.addEventListener("change", (e) => { const t = e.target; if (t.tagName === "SELECT" && t.dataset.bind) { setP(t.dataset.bind, readVal(t)); changed(t.dataset.bind); } });

let saveT = 0;
function changed(path) {
  if (!path.startsWith("ui.")) { dirty = true; updTitle(); }
  refreshShow();
  clearTimeout(saveT); saveT = setTimeout(persist, 400);
  if (path.startsWith("geo.")) { scheduleMesh(); if (path === "geo.domain" || path === "geo.dim") { calcInfo(); } }
  if (path.startsWith("mat.")) { matPanel(); geoStats(); }
  if (path.startsWith("frf.") || path.startsWith("eig.") || path.startsWith("time.") || path.startsWith("run.")) calcInfo();
  if (path.startsWith("info.")) projPanel();
  if (path.startsWith("inc.")) drawBc();
  if (path.startsWith("probes.") || path.startsWith("sources.")) { drawBc(); drawGeo(); probeCheck(); }
  if (path.startsWith("ui.res.")) { if (path === "ui.res.view" || path === "ui.res.q") fieldSel(); plotResults(); }
}
function persist() { try { localStorage.setItem(LSKEY, JSON.stringify(S)); } catch (_) {} }
function updTitle() { $("#wintitle").textContent = (S.info.name || "Untitled") + (dirty ? "*" : "") + " – Sienna"; }

/* ---------------- modal ---------------- */
function modal(title, html) { $("#mTitle").textContent = title; $("#mBody").innerHTML = html; $("#modal").hidden = false; return $("#mBody"); }
$("#mClose").onclick = () => ($("#modal").hidden = true);
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("#modal").hidden = true; });
addEventListener("keydown", (e) => { if (e.key === "Escape") $("#modal").hidden = true; });
async function copyText(txt, title) {
  try { await navigator.clipboard.writeText(txt); toast("Copied to the clipboard"); }
  catch (_) { const b = modal(title || "Copy", '<p>Select the text and copy it.</p><textarea rows="14" style="width:100%;font-family:Consolas,monospace"></textarea>'); b.querySelector("textarea").value = txt; b.querySelector("textarea").select(); }
}
function toast(msg) { const st = $("#stMesh"), old = st.textContent; st.textContent = msg; setTimeout(() => { if (st.textContent === msg) geoStats(); }, 1800); }

/* ---------------- colour maps ---------------- */
const CMAPS = {
  viridis: ["#440154", "#482878", "#3e4989", "#31688e", "#26828e", "#1f9e89", "#35b779", "#6ece58", "#b5de2b", "#fde725"],
  jet: ["#00007f", "#0000ff", "#007fff", "#00ffff", "#7fff7f", "#ffff00", "#ff7f00", "#ff0000", "#7f0000"],
  coolwarm: ["#3b4cc0", "#6282ea", "#8db0fe", "#b8d0f9", "#dddddd", "#f5c4ac", "#f49a7b", "#de604d", "#b40426"],
  grey: ["#111111", "#f4f4f4"],
};
const LUTS = {};
function lut(name) {
  if (LUTS[name]) return LUTS[name];
  const st = CMAPS[name].map((h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]), L = new Uint8Array(256 * 3);
  for (let i = 0; i < 256; i++) { const t = (i / 255) * (st.length - 1), k = Math.min(st.length - 2, Math.floor(t)), f = t - k; for (let c = 0; c < 3; c++) L[3 * i + c] = Math.round(st[k][c] * (1 - f) + st[k + 1][c] * f); }
  return (LUTS[name] = L);
}
const hexRGB = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const cprobe = document.createElement("i"); cprobe.style.display = "none"; document.body.appendChild(cprobe);
const css = (v) => { cprobe.style.color = "var(" + v + ")"; return getComputedStyle(cprobe).color || "#000"; };
const rgbOf = (v) => { const m = css(v).match(/[\d.]+/g) || [0, 0, 0]; return [+m[0], +m[1], +m[2]]; };
function niceTicks(a, b, n = 6) {
  const span = b - a; if (!(span > 0) || !isFinite(span)) return [a];
  const s0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(s0))), r = s0 / mag, step = (r < 1.5 ? 1 : r < 3 ? 2 : r < 7 ? 5 : 10) * mag, t = [];
  for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step * 1e-9; v += step) t.push(Math.abs(v) < step * 1e-9 ? 0 : +v.toPrecision(12));
  return t;
}
const SUP = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
const tickLabel = (v) => { const a = Math.abs(v); return a !== 0 && (a < 1e-3 || a >= 1e5) ? v.toExponential(1) : String(+v.toPrecision(6)); };

/* ---------------- toolbar icons ---------------- */
const ICON = {
  home: '<svg viewBox="0 0 24 24"><path d="M3 11L12 3l9 8v10h-6v-6H9v6H3z" fill="currentColor"/></svg>',
  pan: '<svg viewBox="0 0 24 24"><path d="M12 2l3.5 4H13v5h5V8.5L22 12l-4 3.5V13h-5v5h2.5L12 22l-3.5-4H11v-5H6v2.5L2 12l4-3.5V11h5V6H8.5z" fill="currentColor"/></svg>',
  zoom: '<svg viewBox="0 0 24 24"><circle cx="10" cy="10" r="6.5" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M15 15l6.5 6.5" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>',
  rot: '<svg viewBox="0 0 24 24"><path d="M12 4a8 8 0 1 0 8 8" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M16 1l5 4-6 2z" fill="currentColor"/><path d="M12 8l4 2.2v4.6L12 17l-4-2.2v-4.6z" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
  mesh: '<svg viewBox="0 0 24 24"><path d="M3 3h18v18H3zM3 3l18 18M12 3v18M3 12h18M12 3l9 9M3 12l9 9" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
  lines: '<svg viewBox="0 0 24 24"><path d="M3 20V4M3 20h18" stroke="currentColor" stroke-width="2" fill="none"/><path d="M5 16l5-6 4 4 6-8" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>',
  save: '<svg viewBox="0 0 24 24"><path d="M3 3h15l3 3v15H3z" fill="currentColor"/><rect x="7" y="4" width="9" height="5" fill="var(--fig)"/><rect x="6" y="13" width="12" height="7" fill="var(--fig)"/></svg>',
};
function toolbar(host, items) {
  host.innerHTML = items.map((it) => (it.readout ? '<span class="rd"></span>' : '<button title="' + esc(it.title) + '" aria-label="' + esc(it.title) + '" data-k="' + it.k + '">' + ICON[it.icon] + "</button>")).join("");
  items.forEach((it) => { if (!it.readout) host.querySelector('[data-k="' + it.k + '"]').onclick = (e) => it.fn(e.currentTarget); });
  return { rd: host.querySelector(".rd"), btn: (k) => host.querySelector('[data-k="' + k + '"]') };
}

/* ---------------- matplotlib-style 2D plot ---------------- */
class Plot {
  constructor(host, tbHost) {
    this.host = host; this.cv = host.querySelector("canvas"); this.ctx = this.cv.getContext("2d");
    this.series = []; this.o = {}; this.view = null; this.mode = null; this.drag = null;
    this.tb = toolbar(tbHost, [
      { k: "home", icon: "home", title: "Reset original view", fn: () => { this.view = null; this.draw(); } },
      { k: "pan", icon: "pan", title: "Pan (drag)", fn: () => this.setMode("pan") },
      { k: "zoom", icon: "zoom", title: "Zoom to rectangle (drag)", fn: () => this.setMode("zoom") },
      { k: "lines", icon: "lines", title: "Show markers", fn: (b) => { this.markers = !this.markers; b.classList.toggle("on", this.markers); this.draw(); } },
      { k: "save", icon: "save", title: "Save figure / data", fn: () => this.save() },
      { readout: true },
    ]);
    this.markers = true; this.tb.btn("lines").classList.add("on");
    this.ro = new ResizeObserver(() => this.draw()); this.ro.observe(this.cv);
    const xy = (e) => { const r = this.cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    this.cv.addEventListener("pointerdown", (e) => { if (!this.mode || !this.ax) return; this.cv.setPointerCapture(e.pointerId); const p = xy(e); this.drag = { p, v: Object.assign({}, this.cur) }; });
    this.cv.addEventListener("pointermove", (e) => {
      const p = xy(e);
      if (this.ax && this.inAx(p)) { const d = this.inv(p); this.tb.rd.textContent = (this.o.xlabel || "x").split(" [")[0] + " = " + fmt(d[0], 4) + "   " + (this.o.ylabel || "y").split(" [")[0] + " = " + fmt(d[1], 4); }
      if (!this.drag) return;
      if (this.mode === "pan") {
        const a = this.ax, v = this.drag.v, dx = ((p[0] - this.drag.p[0]) / a.w) * (v.x1 - v.x0), dy = ((p[1] - this.drag.p[1]) / a.h) * (v.y1 - v.y0);
        this.view = { x0: v.x0 - dx, x1: v.x1 - dx, y0: v.y0 + dy, y1: v.y1 + dy }; this.draw();
      } else { this.drag.q = p; this.draw(); }
    });
    this.cv.addEventListener("pointerup", (e) => {
      if (this.drag && this.mode === "zoom" && this.drag.q) {
        const a = this.inv(this.drag.p, true), b = this.inv(this.drag.q, true);
        if (Math.abs(this.drag.q[0] - this.drag.p[0]) > 5 && Math.abs(this.drag.q[1] - this.drag.p[1]) > 5)
          this.view = { x0: Math.min(a[0], b[0]), x1: Math.max(a[0], b[0]), y0: Math.min(a[1], b[1]), y1: Math.max(a[1], b[1]) };
      }
      this.drag = null; this.draw();
    });
  }
  setMode(m) { this.mode = this.mode === m ? null : m; ["pan", "zoom"].forEach((k) => this.tb.btn(k).classList.toggle("on", this.mode === k)); this.cv.style.cursor = this.mode === "pan" ? "move" : this.mode === "zoom" ? "crosshair" : ""; }
  set(series, o = {}) { this.series = series; if (!o.keepView) this.view = null; this.o = o; this.draw(); }
  inAx(p) { const a = this.ax; return p[0] >= a.x && p[0] <= a.x + a.w && p[1] >= a.y && p[1] <= a.y + a.h; }
  inv(p, raw) { const a = this.ax, v = this.cur; let x = v.x0 + ((p[0] - a.x) / a.w) * (v.x1 - v.x0); let y = v.y1 - ((p[1] - a.y) / a.h) * (v.y1 - v.y0); if (!raw && this.o.xlog) x = Math.pow(10, x); if (!raw && this.o.ylog) y = Math.pow(10, y); return [x, y]; }
  auto() {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    const X = (v) => (this.o.xlog ? Math.log10(v) : v), Yf = (v) => (this.o.ylog ? Math.log10(v) : v);
    this.series.forEach((s) => { for (let i = 0; i < s.x.length; i++) { const x = X(s.x[i]); if (isFinite(x)) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); } const yy = Yf(s.y[i]); if (s.kind !== "vline" && isFinite(yy)) { y0 = Math.min(y0, yy); y1 = Math.max(y1, yy); } } });
    if (!isFinite(x0)) { x0 = 0; x1 = 1; }
    if (!isFinite(y0)) { y0 = 0; y1 = 1; }
    if (this.o.ylim) { y0 = this.o.ylim[0]; y1 = this.o.ylim[1]; }
    if (x1 - x0 < 1e-12) { x0 -= 0.5; x1 += 0.5; }
    if (y1 - y0 < 1e-12) { const m = Math.abs(y0) || 1; y0 -= 0.1 * m; y1 += 0.1 * m; }
    const my = (y1 - y0) * 0.06; if (!this.o.ylim) { y0 -= my; y1 += my; }
    if (!this.o.xlog) { const mx = (x1 - x0) * 0.02; x0 -= mx; x1 += mx; }
    return { x0, x1, y0, y1 };
  }
  draw() {
    if (this._raf) return;
    this._raf = requestAnimationFrame(() => { this._raf = 0; this._draw(); });
  }
  _draw() {
    const cv = this.cv, W = cv.clientWidth, H = cv.clientHeight; if (!W || !H) return;
    const dpr = devicePixelRatio || 1; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    const g = this.ctx; g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const fig = css("--fig"), face = css("--face"), grid = css("--grid"), axis = css("--axis");
    g.fillStyle = fig; g.fillRect(0, 0, W, H);
    const a = (this.ax = { x: 66, y: 14, w: Math.max(40, W - 66 - 18), h: Math.max(40, H - 14 - 50) });
    const v = (this.cur = this.view || this.auto());
    const sx = (x) => a.x + ((x - v.x0) / (v.x1 - v.x0)) * a.w, syl = (y) => a.y + a.h - ((y - v.y0) / (v.y1 - v.y0)) * a.h, sy = (y) => syl(this.o.ylog ? Math.log10(y) : y);
    g.fillStyle = face; g.fillRect(a.x, a.y, a.w, a.h);
    g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif'; g.fillStyle = axis; g.strokeStyle = grid; g.lineWidth = 1;
    // x ticks
    const xt = [];
    if (this.o.xlog) {
      const d0 = Math.floor(v.x0), d1 = Math.ceil(v.x1), majors = [];
      for (let d = d0; d <= d1; d++) for (let m = 1; m < 10; m++) { const lv = d + Math.log10(m); if (lv >= v.x0 && lv <= v.x1) { xt.push({ p: lv, major: m === 1, m, d }); if (m === 1) majors.push(lv); } }
      const labelMinor = majors.length < 3;
      xt.forEach((t) => { t.label = t.major ? "10" + String(t.d).split("").map((c) => SUP[c]).join("") : labelMinor && (t.m === 2 || t.m === 5) ? String(+(t.m * Math.pow(10, t.d)).toPrecision(6)) : ""; });
    } else niceTicks(v.x0, v.x1, Math.max(3, Math.round(a.w / 90))).forEach((t) => xt.push({ p: t, major: true, label: tickLabel(t) }));
    xt.forEach((t) => { const x = Math.round(sx(t.p)) + 0.5; g.globalAlpha = t.major ? 1 : 0.55; g.beginPath(); g.moveTo(x, a.y); g.lineTo(x, a.y + a.h); g.stroke(); g.globalAlpha = 1; g.beginPath(); g.moveTo(x, a.y + a.h); g.lineTo(x, a.y + a.h + (t.major ? 5 : 3)); g.strokeStyle = axis; g.stroke(); g.strokeStyle = grid; if (t.label) { g.textAlign = "center"; g.textBaseline = "top"; g.fillText(t.label, x, a.y + a.h + 7); } });
    let yt = niceTicks(v.y0, v.y1, Math.max(3, Math.round(a.h / 45)));
    if (this.o.ylog) { yt = []; for (let d = Math.floor(v.y0); d <= Math.ceil(v.y1); d++) if (d >= v.y0 && d <= v.y1) yt.push(Math.pow(10, d)); }
    yt.forEach((t) => { const y = Math.round(sy(t)) + 0.5; g.beginPath(); g.moveTo(a.x, y); g.lineTo(a.x + a.w, y); g.stroke(); g.beginPath(); g.moveTo(a.x - 5, y); g.lineTo(a.x, y); g.strokeStyle = axis; g.stroke(); g.strokeStyle = grid; g.textAlign = "right"; g.textBaseline = "middle"; g.fillText(tickLabel(t), a.x - 8, y); });
    // series
    g.save(); g.beginPath(); g.rect(a.x, a.y, a.w, a.h); g.clip();
    const X = (x) => sx(this.o.xlog ? Math.log10(x) : x);
    this.series.forEach((s) => {
      g.strokeStyle = s.color; g.fillStyle = s.color; g.lineWidth = s.lw || 1.5; g.setLineDash(s.dash || []);
      if (s.kind === "vline") {
        s.x.forEach((x, i) => { const px = Math.round(X(x)) + 0.5; g.beginPath(); g.moveTo(px, a.y); g.lineTo(px, a.y + a.h); g.stroke(); if (s.labels) { g.save(); g.setLineDash([]); g.textAlign = "left"; g.textBaseline = "top"; g.fillText(s.labels[i], px + 3, a.y + 4 + (i % 3) * 13); g.restore(); } });
        g.setLineDash([]); return;
      }
      g.beginPath(); let pen = false;
      for (let i = 0; i < s.x.length; i++) { const px = X(s.x[i]), py = sy(s.y[i]); if (!isFinite(py) || !isFinite(px)) { pen = false; continue; } if (s.kind === "step" && pen) { g.lineTo(px, g._ly); } pen ? g.lineTo(px, py) : g.moveTo(px, py); g._ly = py; pen = true; }
      g.stroke(); g.setLineDash([]);
      if (this.markers && s.x.length <= 140 && s.marker !== false) for (let i = 0; i < s.x.length; i++) { const px = X(s.x[i]), py = sy(s.y[i]); if (isFinite(py)) { g.beginPath(); g.arc(px, py, 3, 0, 7); g.fill(); } }
    });
    // zoom rectangle
    if (this.drag && this.drag.q && this.mode === "zoom") { g.setLineDash([4, 3]); g.strokeStyle = axis; g.lineWidth = 1; const p = this.drag.p, q = this.drag.q; g.strokeRect(p[0], p[1], q[0] - p[0], q[1] - p[1]); g.setLineDash([]); }
    g.restore();
    g.strokeStyle = axis; g.lineWidth = 1; g.strokeRect(a.x + 0.5, a.y + 0.5, a.w, a.h);
    g.fillStyle = axis; g.textAlign = "center"; g.textBaseline = "bottom"; g.fillText(this.o.xlabel || "", a.x + a.w / 2, H - 4);
    g.save(); g.translate(14, a.y + a.h / 2); g.rotate(-Math.PI / 2); g.textBaseline = "middle"; g.fillText(this.o.ylabel || "", 0, 0); g.restore();
    // legend
    const leg = this.series.filter((s) => s.label);
    if (leg.length) {
      g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif';
      const lw = Math.min(a.w - 20, Math.max(...leg.map((s) => g.measureText(s.label).width)) + 48), lh = 17 * Math.min(leg.length, 14) + 8;
      const lx = this.o.legendRight ? a.x + a.w - lw - 8 : a.x + 8, ly = a.y + 8;
      g.fillStyle = fig; g.globalAlpha = 0.88; g.fillRect(lx, ly, lw, lh); g.globalAlpha = 1; g.strokeStyle = grid; g.strokeRect(lx + 0.5, ly + 0.5, lw, lh);
      leg.slice(0, 14).forEach((s, i) => {
        const y = ly + 12 + i * 17; g.strokeStyle = s.color; g.fillStyle = s.color; g.lineWidth = 1.5; g.setLineDash(s.dash || []);
        g.beginPath(); g.moveTo(lx + 8, y); g.lineTo(lx + 34, y); g.stroke(); g.setLineDash([]);
        if (this.markers && s.marker !== false && s.kind !== "vline") { g.beginPath(); g.arc(lx + 21, y, 3, 0, 7); g.fill(); }
        g.fillStyle = axis; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText(s.label, lx + 40, y);
      });
    }
    if (this.o.empty) { g.fillStyle = css("--mute"); g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(this.o.empty, a.x + a.w / 2, a.y + a.h / 2); }
  }
  csv() {
    const lines = [];
    this.series.filter((s) => s.kind !== "vline" || s.x.length).forEach((s) => { lines.push("# " + (s.label || "series")); lines.push((this.o.xlabel || "x") + "," + (this.o.ylabel || "y")); for (let i = 0; i < s.x.length; i++) lines.push(s.x[i] + "," + (s.kind === "vline" ? "" : s.y[i])); lines.push(""); });
    return lines.join("\n");
  }
  save() { saveDialog(this.cv, () => this.csv()); }
}
function saveDialog(cv, csvFn) {
  const b = modal("Save figure", '<p>Right-click the image and choose “Save image as…”, or copy the data as CSV.</p><img alt="Figure"><div class="btns"><button class="b" id="sdCopy">Copy data (CSV)</button></div>');
  b.querySelector("img").src = cv.toDataURL("image/png");
  b.querySelector("#sdCopy").onclick = () => copyText(csvFn(), "Data (CSV)");
}

/* ---------------- field / mesh viewer with a small software rasteriser ---------------- */
class View {
  constructor(host, tbHost, opts = {}) {
    this.host = host; this.cv = host.querySelector("canvas"); this.ctx = this.cv.getContext("2d"); this.sc = null; this.cam = null; this.edges = opts.edges !== false; this.onPick = null; this.mode = "rot";
    this.tb = toolbar(tbHost, [
      { k: "home", icon: "home", title: "Reset view", fn: () => { this.home(); this.draw(); } },
      { k: "rot", icon: "rot", title: "Rotate (3D, drag)", fn: () => this.setMode("rot") },
      { k: "pan", icon: "pan", title: "Pan (drag)", fn: () => this.setMode("pan") },
      { k: "zoom", icon: "zoom", title: "Zoom in (mouse wheel zooms too)", fn: () => { this.cam.zoom *= 1.25; this.draw(); } },
      { k: "mesh", icon: "mesh", title: "Show mesh edges", fn: (b) => { this.edges = !this.edges; b.classList.toggle("on", this.edges); this.draw(); } },
      { k: "save", icon: "save", title: "Save image / data", fn: () => saveDialog(this.cv, () => (this.csv ? this.csv() : "")) },
      { readout: true },
    ]);
    this.tb.btn("mesh").classList.toggle("on", this.edges); this.setMode("rot");
    new ResizeObserver(() => this.draw()).observe(this.cv);
    const xy = (e) => { const r = this.cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    this.cv.addEventListener("pointerdown", (e) => { if (!this.cam) return; this.cv.setPointerCapture(e.pointerId); this.drag = { p: xy(e), s: xy(e), b: e.button, sh: e.shiftKey }; });
    this.cv.addEventListener("pointermove", (e) => {
      const p = xy(e);
      if (this.sc && this.sc.dim === 2 && this.T) { const w = this.T.inv(p); this.tb.rd.textContent = "x = " + fmt(w[0], 4) + " m   y = " + fmt(w[1], 4) + " m"; }
      if (!this.drag) return;
      const dx = p[0] - this.drag.p[0], dy = p[1] - this.drag.p[1]; this.drag.p = p;
      const rot = this.sc.dim === 3 && this.mode === "rot" && this.drag.b === 0 && !this.drag.sh;
      if (rot) { this.cam.yaw += dx * 0.01; this.cam.pitch = Math.max(-1.55, Math.min(1.55, this.cam.pitch + dy * 0.01)); }
      else { this.cam.px += dx; this.cam.py += dy; }
      this.draw();
    });
    this.cv.addEventListener("pointerup", (e) => { const d = this.drag; this.drag = null; if (d && Math.hypot(d.p[0] - d.s[0], d.p[1] - d.s[1]) < 4 && this.onPick) { const g = this.pick(xy(e)); if (g != null) this.onPick(g); } });
    this.cv.addEventListener("wheel", (e) => {
      if (!this.cam) return; e.preventDefault();
      const f = Math.exp(-e.deltaY * 0.0015), p = xy(e), c = this.center();
      this.cam.px = p[0] - c[0] - (p[0] - c[0] - this.cam.px) * f; this.cam.py = p[1] - c[1] - (p[1] - c[1] - this.cam.py) * f; this.cam.zoom *= f; this.draw();
    }, { passive: false });
    this.cv.addEventListener("contextmenu", (e) => e.preventDefault());
  }
  setMode(m) { this.mode = m; ["rot", "pan"].forEach((k) => this.tb.btn(k).classList.toggle("on", this.mode === k)); }
  set(sc, keep) { const re = !keep || !this.cam || !this.sc || this.sc.dim !== sc.dim || this.sc.key !== sc.key; this.sc = sc; if (re) this.home(); this.tb.btn("rot").hidden = sc.dim !== 3; this.draw(); }
  home() {
    const P = this.sc.pos; let mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < P.length; i += 3) for (let r = 0; r < 3; r++) { mn[r] = Math.min(mn[r], P[i + r]); mx[r] = Math.max(mx[r], P[i + r]); }
    (this.sc.extra || []).forEach((p) => { for (let r = 0; r < 3; r++) { mn[r] = Math.min(mn[r], p[r]); mx[r] = Math.max(mx[r], p[r]); } });
    this.cam = { c: [0, 1, 2].map((r) => (mn[r] + mx[r]) / 2), size: [0, 1, 2].map((r) => mx[r] - mn[r]), yaw: -0.65, pitch: 0.5, zoom: 1, px: 0, py: 0 };
  }
  area() { const W = this.cv.clientWidth, H = this.cv.clientHeight, cb = this.sc && this.sc.vals ? 108 : 14; return this.sc && this.sc.dim === 2 ? { x: 62, y: 12, w: Math.max(20, W - 62 - cb), h: Math.max(20, H - 12 - 44) } : { x: 8, y: 8, w: Math.max(20, W - 8 - cb), h: Math.max(20, H - 16) }; }
  center() { const a = this.area(); return [a.x + a.w / 2, a.y + a.h / 2]; }
  transform() {
    const a = this.area(), cam = this.cam, c = cam.c, cx = a.x + a.w / 2 + cam.px, cy = a.y + a.h / 2 + cam.py;
    if (this.sc.dim === 2) {
      const s = Math.min(a.w / Math.max(cam.size[0], 1e-9), a.h / Math.max(cam.size[1], 1e-9)) * 0.92 * cam.zoom;
      return { s, f: (x, y, z) => [cx + (x - c[0]) * s, cy - (y - c[1]) * s, 0], inv: (p) => [(p[0] - cx) / s + c[0], -(p[1] - cy) / s + c[1]] };
    }
    const R = Math.hypot(...cam.size) || 1, s = (Math.min(a.w, a.h) / R) * 0.95 * cam.zoom, cyw = Math.cos(cam.yaw), syw = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    const rot = (x, y, z) => { const x1 = cyw * x - syw * y, y1 = syw * x + cyw * y; return [x1, z * cp + y1 * sp, -y1 * cp + z * sp]; };
    return { s, rot, f: (x, y, z) => { const v = rot(x - c[0], y - c[1], z - c[2]); return [cx + v[0] * s, cy - v[1] * s, v[2]]; } };
  }
  draw() { if (this._raf) return; this._raf = requestAnimationFrame(() => { this._raf = 0; if (this.sc) this._draw(); }); }
  _draw() {
    const cv = this.cv, W = cv.clientWidth, H = cv.clientHeight; if (!W || !H) return;
    const dpr = Math.min(2, devicePixelRatio || 1), DW = Math.round(W * dpr), DH = Math.round(H * dpr); cv.width = DW; cv.height = DH;
    const g = this.ctx, sc = this.sc, T = (this.T = this.transform()), fig = rgbOf("--fig");
    const P = sc.pos, n = P.length / 3, Sx = new Float32Array(n), Sy = new Float32Array(n), Sz = new Float32Array(n);
    for (let i = 0; i < n; i++) { const p = T.f(P[3 * i], P[3 * i + 1], P[3 * i + 2]); Sx[i] = p[0] * dpr; Sy[i] = p[1] * dpr; Sz[i] = p[2]; }
    const img = g.createImageData(DW, DH), D = img.data, zb = new Float32Array(DW * DH).fill(-Infinity), idb = (this.idb = new Int32Array(DW * DH).fill(-1));
    for (let i = 0; i < DW * DH; i++) { D[4 * i] = fig[0]; D[4 * i + 1] = fig[1]; D[4 * i + 2] = fig[2]; D[4 * i + 3] = 255; }
    if (sc.dim === 2) { // axes face
      const a = this.area(), face = rgbOf("--face");
      for (let y = Math.round(a.y * dpr); y < Math.round((a.y + a.h) * dpr); y++) for (let x = Math.round(a.x * dpr); x < Math.round((a.x + a.w) * dpr); x++) { const k = 4 * (y * DW + x); D[k] = face[0]; D[k + 1] = face[1]; D[k + 2] = face[2]; }
    }
    const L = sc.vals ? lut(sc.cmap || "viridis") : null, vmin = sc.vmin, vr = sc.vmax - sc.vmin || 1, V = sc.vals, TC = sc.triColor, tris = sc.tris, nt = tris.length / 3, ew = this.edges && sc.edgesOK !== false ? 0.6 * dpr : -1;
    const clip = sc.dim === 2 ? (() => { const a = this.area(); return [a.x * dpr, a.y * dpr, (a.x + a.w) * dpr, (a.y + a.h) * dpr]; })() : [0, 0, DW, DH];
    for (let t = 0; t < nt; t++) {
      const i0 = tris[3 * t], i1 = tris[3 * t + 1], i2 = tris[3 * t + 2];
      const x0 = Sx[i0], y0 = Sy[i0], x1 = Sx[i1], y1 = Sy[i1], x2 = Sx[i2], y2 = Sy[i2];
      const ar = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
      if (Math.abs(ar) < 1e-9) continue;
      let shade = 1;
      if (sc.dim === 3) {
        // facing: screen y is flipped, so a CCW (outward) triangle facing the viewer has ar < 0
        const front = ar < 0, cull = sc.cullT ? sc.cullT[t] : sc.cull;
        if (cull === "front" && front) continue;
        if (cull === "back" && !front) continue;
        const ux = P[3 * i1] - P[3 * i0], uy = P[3 * i1 + 1] - P[3 * i0 + 1], uz = P[3 * i1 + 2] - P[3 * i0 + 2], vx = P[3 * i2] - P[3 * i0], vy = P[3 * i2 + 1] - P[3 * i0 + 1], vz = P[3 * i2 + 2] - P[3 * i0 + 2];
        const nr = T.rot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx), nl = Math.hypot(...nr) || 1;
        shade = 0.62 + 0.38 * Math.abs(nr[2] / nl) + 0.08 * (nr[1] / nl);
      }
      const minx = Math.max(clip[0], Math.floor(Math.min(x0, x1, x2))), maxx = Math.min(clip[2] - 1, Math.ceil(Math.max(x0, x1, x2))), miny = Math.max(clip[1], Math.floor(Math.min(y0, y1, y2))), maxy = Math.min(clip[3] - 1, Math.ceil(Math.max(y0, y1, y2)));
      if (minx > maxx || miny > maxy) continue;
      const z0 = Sz[i0], z1 = Sz[i1], z2 = Sz[i2];
      const e0 = Math.hypot(x2 - x1, y2 - y1), e1 = Math.hypot(x0 - x2, y0 - y2), e2 = Math.hypot(x1 - x0, y1 - y0), aa = Math.abs(ar);
      let c0r, c0g, c0b;
      if (TC) { c0r = TC[3 * t]; c0g = TC[3 * t + 1]; c0b = TC[3 * t + 2]; }
      const v0 = V ? V[i0] : 0, v1 = V ? V[i1] : 0, v2 = V ? V[i2] : 0;
      const depthOff = sc.zbias ? sc.zbias[t] || 0 : 0;
      for (let py = miny; py <= maxy; py++) {
        const yc = py + 0.5;
        for (let px = minx; px <= maxx; px++) {
          const xc = px + 0.5;
          const l0 = ((x1 - xc) * (y2 - yc) - (x2 - xc) * (y1 - yc)) / ar, l1 = ((x2 - xc) * (y0 - yc) - (x0 - xc) * (y2 - yc)) / ar, l2 = 1 - l0 - l1;
          if (l0 < -1e-6 || l1 < -1e-6 || l2 < -1e-6) continue;
          const k = py * DW + px, z = l0 * z0 + l1 * z1 + l2 * z2 + depthOff;
          if (z <= zb[k]) continue;
          zb[k] = z; idb[k] = t;
          let r, gg, b;
          if (V) { let u = ((l0 * v0 + l1 * v1 + l2 * v2 - vmin) / vr) * 255; u = u < 0 ? 0 : u > 255 ? 255 : u | 0; r = L[3 * u]; gg = L[3 * u + 1]; b = L[3 * u + 2]; }
          else { r = c0r; gg = c0g; b = c0b; }
          if (ew > 0) { const d = Math.min((l0 * aa) / e0, (l1 * aa) / e1, (l2 * aa) / e2); if (d < ew) { r *= 0.45; gg *= 0.45; b *= 0.45; } }
          const o = 4 * k; D[o] = r * shade; D[o + 1] = gg * shade; D[o + 2] = b * shade;
        }
      }
    }
    g.putImageData(img, 0, 0);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const axis = css("--axis");
    g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif';
    // fills (body outlines in 2D BEM)
    (sc.fills || []).forEach((f) => { g.beginPath(); f.pts.forEach((p, i) => { const q = T.f(p[0], p[1], 0); i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]); }); g.closePath(); g.fillStyle = f.color; g.fill(); g.strokeStyle = axis; g.lineWidth = 1; g.stroke(); });
    // lines (2D boundaries)
    if (sc.dim === 2) { const a = this.area(); g.save(); g.beginPath(); g.rect(a.x, a.y, a.w, a.h); g.clip(); }
    (sc.lines || []).forEach((l) => { g.strokeStyle = l.color; g.lineWidth = l.w || 2; g.lineCap = "round"; g.beginPath(); for (let i = 0; i < l.pts.length; i += 6) { const a = T.f(l.pts[i], l.pts[i + 1], l.pts[i + 2]), b = T.f(l.pts[i + 3], l.pts[i + 4], l.pts[i + 5]); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); } g.stroke(); });
    // labels for lines
    (sc.labels || []).forEach((lb) => { const q = T.f(lb.x, lb.y, lb.z || 0); g.font = 'bold 12px "DejaVu Sans",Verdana,Arial,sans-serif'; const w = g.measureText(lb.text).width; g.fillStyle = css("--fig"); g.globalAlpha = 0.85; g.fillRect(q[0] - w / 2 - 3, q[1] - 8, w + 6, 16); g.globalAlpha = 1; g.fillStyle = lb.color; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(lb.text, q[0], q[1]); });
    // markers
    (sc.markers || []).forEach((m) => {
      const q = T.f(m.x, m.y, m.z || 0);
      g.lineWidth = 1.5; g.strokeStyle = "#000";
      if (m.kind === "src") { g.fillStyle = "#e8463c"; g.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 3.5 : 8.5, a = (i * Math.PI) / 5 - Math.PI / 2; g.lineTo(q[0] + r * Math.cos(a), q[1] + r * Math.sin(a)); } g.closePath(); g.fill(); g.stroke(); }
      else if (m.kind === "arrow") { g.strokeStyle = "#e8463c"; g.lineWidth = 3; g.beginPath(); g.moveTo(q[0], q[1]); const e = T.f(m.x2, m.y2, m.z2 || 0); g.lineTo(e[0], e[1]); g.stroke(); const an = Math.atan2(e[1] - q[1], e[0] - q[0]); g.fillStyle = "#e8463c"; g.beginPath(); g.moveTo(e[0] + 10 * Math.cos(an), e[1] + 10 * Math.sin(an)); g.lineTo(e[0] + 8 * Math.cos(an + 2.2), e[1] + 8 * Math.sin(an + 2.2)); g.lineTo(e[0] + 8 * Math.cos(an - 2.2), e[1] + 8 * Math.sin(an - 2.2)); g.fill(); }
      else { g.fillStyle = "#fff"; g.beginPath(); g.arc(q[0], q[1], 5.5, 0, 7); g.fill(); g.stroke(); g.fillStyle = "#000"; g.beginPath(); g.arc(q[0], q[1], 2, 0, 7); g.fill(); }
      if (m.label) { g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif'; g.fillStyle = axis; g.textAlign = "left"; g.textBaseline = "bottom"; g.fillText(m.label, q[0] + 8, q[1] - 4); }
    });
    if (sc.dim === 2) g.restore();
    if (sc.dim === 2) {
      const a = this.area(); g.strokeStyle = axis; g.lineWidth = 1; g.strokeRect(a.x + 0.5, a.y + 0.5, a.w, a.h);
      const w0 = T.inv([a.x, a.y + a.h]), w1 = T.inv([a.x + a.w, a.y]); g.fillStyle = axis;
      niceTicks(w0[0], w1[0], Math.max(3, Math.round(a.w / 90))).forEach((t) => { const x = T.f(t, 0, 0)[0]; g.beginPath(); g.moveTo(x, a.y + a.h); g.lineTo(x, a.y + a.h + 5); g.stroke(); g.textAlign = "center"; g.textBaseline = "top"; g.fillText(tickLabel(t), x, a.y + a.h + 7); });
      niceTicks(w0[1], w1[1], Math.max(3, Math.round(a.h / 50))).forEach((t) => { const y = T.f(0, t, 0)[1]; g.beginPath(); g.moveTo(a.x - 5, y); g.lineTo(a.x, y); g.stroke(); g.textAlign = "right"; g.textBaseline = "middle"; g.fillText(tickLabel(t), a.x - 8, y); });
      g.textAlign = "center"; g.textBaseline = "bottom"; g.fillText("x [m]", a.x + a.w / 2, H - 3);
      g.save(); g.translate(13, a.y + a.h / 2); g.rotate(-Math.PI / 2); g.textBaseline = "middle"; g.fillText("y [m]", 0, 0); g.restore();
    } else {
      // axis triad
      const o = [44, H - 40], ax = [["x", [1, 0, 0], "#d62728"], ["y", [0, 1, 0], "#2ca02c"], ["z", [0, 0, 1], "#1f77b4"]];
      ax.forEach(([nm, d, col]) => { const v = T.rot(...d); g.strokeStyle = col; g.lineWidth = 2.5; g.beginPath(); g.moveTo(o[0], o[1]); g.lineTo(o[0] + v[0] * 26, o[1] - v[1] * 26); g.stroke(); g.fillStyle = col; g.font = 'bold 12px "DejaVu Sans",Verdana,Arial,sans-serif'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(nm, o[0] + v[0] * 36, o[1] - v[1] * 36); });
    }
    // colour bar
    if (sc.vals) {
      const x = W - 96, y = 16, h = Math.max(60, H - 70), Lc = lut(sc.cmap || "viridis");
      for (let i = 0; i < h; i++) { const u = Math.round((1 - i / (h - 1)) * 255); g.fillStyle = "rgb(" + Lc[3 * u] + "," + Lc[3 * u + 1] + "," + Lc[3 * u + 2] + ")"; g.fillRect(x, y + i, 16, 1.5); }
      g.strokeStyle = axis; g.lineWidth = 1; g.strokeRect(x + 0.5, y + 0.5, 16, h); g.fillStyle = axis; g.textAlign = "left"; g.textBaseline = "middle"; g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif';
      niceTicks(sc.vmin, sc.vmax, 6).forEach((t) => { const yy = y + h - ((t - sc.vmin) / vr) * h; if (yy < y - 1 || yy > y + h + 1) return; g.beginPath(); g.moveTo(x + 16, yy); g.lineTo(x + 20, yy); g.stroke(); g.fillText(tickLabel(t), x + 23, yy); });
      if (sc.unit) { g.save(); g.translate(W - 12, y + h / 2); g.rotate(-Math.PI / 2); g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(sc.unit, 0, 0); g.restore(); }
    }
    if (sc.title) { g.fillStyle = axis; g.font = '12px "DejaVu Sans",Verdana,Arial,sans-serif'; g.textAlign = "left"; g.textBaseline = "top"; const a = this.area(); g.fillText(sc.title, sc.dim === 2 ? a.x + 6 : 10, sc.dim === 2 ? a.y + 5 : 8); }
  }
  pick(p) {
    const sc = this.sc; if (!sc || !this.T) return null;
    if (sc.pickLines) {
      let best = null, bd = 10;
      sc.pickLines.forEach((l) => { const a = this.T.f(l[0], l[1], 0), b = this.T.f(l[2], l[3], 0); const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy; let t = L2 ? ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2 : 0; t = Math.max(0, Math.min(1, t)); const d = Math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1]); if (d < bd) { bd = d; best = l[4]; } });
      return best;
    }
    if (sc.triGroup && this.idb) { const dpr = this.cv.width / this.cv.clientWidth, k = Math.round(p[1] * dpr) * this.cv.width + Math.round(p[0] * dpr), t = this.idb[k]; return t >= 0 ? sc.triGroup[t] : null; }
    return null;
  }
}

/* ---------------- navigation and menus ---------------- */
function go(page) {
  S.ui.page = page;
  $$("#nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.p === page));
  $$(".page").forEach((p) => p.classList.toggle("on", p.id === "p-" + page));
  if (page === "geometry") drawGeo();
  if (page === "materials") matPanel();
  if (page === "boundaries") bcPanel();
  if (page === "calc") calcInfo();
  if (page === "results") { resList(); fieldSel(); plotResults(); }
  if (page === "project") projPanel();
  if (location.hash.slice(1) !== page) history.replaceState(null, "", "#" + page);
}
$$("#nav button").forEach((b) => (b.onclick = () => go(b.dataset.p)));
addEventListener("hashchange", () => { const p = location.hash.slice(1); if ($("#p-" + p)) go(p); });
$$("#menu>div>button").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); const d = b.parentElement, o = d.classList.contains("open"); $$("#menu>div").forEach((x) => x.classList.remove("open")); if (!o) d.classList.add("open"); }));
document.addEventListener("click", () => $$("#menu>div").forEach((x) => x.classList.remove("open")));
$("#exList").innerHTML = EXAMPLES.map((e, i) => '<button data-ex="' + i + '">' + esc(e.name) + "</button>").join("");
$$("#exList button").forEach((b) => (b.onclick = () => loadProject(exProject(+b.dataset.ex), true)));
$("#mNew").onclick = () => { const p = DEF(); p.info.name = "New project"; p.bcs = {}; loadProject(p, false); go("geometry"); };
$("#mSave").onclick = () => {
  const txt = JSON.stringify(Object.assign({}, S, { ui: undefined }), null, 1);
  const b = modal("Save project", '<p>Copy the project file below and keep it as a <b>.json</b> file. Calculations are not stored in the file; press Calculate after opening it.</p><textarea rows="14" readonly style="font-family:Consolas,monospace"></textarea><div class="btns"><button class="b" id="svCopy">Copy project file</button></div>');
  b.querySelector("textarea").value = txt; b.querySelector("#svCopy").onclick = () => { copyText(txt, "Project file"); dirty = false; updTitle(); };
};
const openDlg = () => {
  const b = modal("Open project", '<p>Choose a project file (.json), or paste its contents below.</p><div class="btns"><button class="b" id="opFile">Choose file…</button></div><textarea rows="10" placeholder="Paste project JSON here" style="font-family:Consolas,monospace"></textarea><div class="btns"><button class="b" id="opPaste">Open pasted project</button></div><p class="small warn" id="opErr"></p>');
  b.querySelector("#opFile").onclick = () => $("#fileIn").click();
  b.querySelector("#opPaste").onclick = () => { try { openJSON(b.querySelector("textarea").value); } catch (e) { b.querySelector("#opErr").textContent = "This is not a valid project file: " + e.message; } };
};
$("#mOpen").onclick = openDlg; $("#pOpen").onclick = openDlg;
$("#fileIn").onchange = async (e) => { const f = e.target.files[0]; if (!f) return; try { openJSON(await f.text()); } catch (err) { modal("Open project", "<p class='warn'>Could not read " + esc(f.name) + ": " + esc(err.message) + "</p>"); } e.target.value = ""; };
function openJSON(txt) { const o = JSON.parse(txt); if (!o || !o.geo) throw new Error("no geometry section"); loadProject(merge(DEF(), o), false); $("#modal").hidden = true; }
$("#mRemesh").onclick = () => { remesh(); go("geometry"); };
$("#mClear").onclick = () => { studies = []; resList(); projPanel(); plotResults(); };
$("#mInfo").onclick = () => {
  const r = Core.refProps(S.mat);
  modal("Model summary", '<div class="kv">' + [["Project", S.info.name], ["Geometry", (S.geo.dim === 3 ? "3D " : "2D ") + S.geo.shape + ", " + S.geo.domain], ["Mesh", $("#stMesh").textContent], ["Material", S.mat.name + " (ρ₀ = " + fmt(r.rho) + " kg/m³, c₀ = " + fmt(r.c) + " m/s)"], ["Boundaries", Object.entries(S.bcs).map(([k, v]) => k + ": " + bcText(v)).join("; ") || "all rigid"], ["Sources", S.sources.length + " point source(s)"], ["Result points", S.probes.length], ["Calculations", studies.length]].map(([k, v]) => "<b>" + esc(k) + "</b><span>" + esc(v) + "</span>").join("") + "</div>");
};
$("#mGuide").onclick = () => modal("Quick guide", "<p><b>1. Project</b> – name the project and see the calculations you have run.</p><p><b>2. Geometry</b> – choose 2D or 3D, an interior problem (fluid inside the shape, solved with FEM) or an exterior problem (a body in free field, solved with BEM), the shape and the element size. Use about 6 elements per wavelength at the highest frequency.</p><p><b>3. Materials</b> – air from temperature and pressure, any fluid with a loss factor, or a porous absorber (Miki model).</p><p><b>4. Boundaries</b> – click a boundary and set rigid, normal velocity, pressure, impedance, absorption coefficient or radiation. Add point sources (volume velocity Q) and, for BEM, an incident plane wave.</p><p><b>5. Calculate</b> – tick frequency response, eigenfrequencies and/or time domain, add result points and press Calculate.</p><p><b>6. Results</b> – tick calculations, choose response curves or pressure fields, bands and weighting, then press Plot. Drag to rotate 3D views, use the wheel to zoom.</p>");
$("#mAbout").onclick = () => modal("About Sienna", "<p>Sienna 1.0 – acoustic finite and boundary element calculations in the browser.</p><p>FEM: linear Helmholtz equation with linear triangles (2D) and tetrahedra (3D, extruded meshes), reverse Cuthill–McKee ordering and a skyline LDLᵀ solver. Eigenfrequencies by shift-invert Lanczos. Time domain by Newmark average acceleration.</p><p>BEM: direct collocation with constant elements, CHIEF points against irregular frequencies, plane-wave and monopole incident fields.</p><p>Checked against analytic room modes, plane waves in ducts and the pulsating and scattering cylinder.</p>");

function loadProject(p, autorun) {
  S = p; if (!S.ui) S.ui = DEF().ui; studies = []; dirty = false; persist(); syncInputs(); updTitle(); remesh(); projPanel(); matPanel(); calcInfo(); resList(); plotResults();
  if (autorun) setTimeout(runCalc, 50);
}

/* ---------------- mesh ---------------- */
let meshT = 0;
function scheduleMesh() { clearTimeout(meshT); meshT = setTimeout(remesh, 250); }
function meshEstimate() {
  const g = S.geo, h = Math.max(+g.h, 1e-6);
  let A = 0;
  if (g.shape === "rect") A = g.Lx * g.Ly; else if (g.shape === "circle") A = Math.PI * g.R * g.R; else if (g.shape === "lshape") A = g.Lx * g.Ly - g.cx * g.cy; else A = Math.abs(polyA(Core.parsePoly(g.poly)));
  const n2 = (A / (h * h)) * 1.15; return g.dim === 3 ? n2 * (g.H / h + 1) : n2;
}
const polyA = (p) => { let a = 0; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; a += p[i][0] * q[1] - q[0] * p[i][1]; } return a / 2; };
function remesh() {
  const est = meshEstimate();
  if (est > 60000) { $("#ms_note").innerHTML = '<span class="warn">This element size gives about ' + Math.round(est).toLocaleString() + " nodes. Increase h to keep the browser responsive.</span>"; mesh = null; drawGeo(); return; }
  try {
    const g = clone(S.geo); if (g.domain === "exterior") g.hole = { on: false };
    mesh = Core.makeMesh(g);
  } catch (e) { mesh = null; $("#ms_note").innerHTML = '<span class="warn">Meshing failed: ' + esc(e.message) + "</span>"; }
  // drop BCs for groups that no longer exist? keep them (harmless); choose selection
  if (mesh && (!S.ui.sel || !mesh.groups.includes(S.ui.sel))) S.ui.sel = mesh.groups[0];
  geoStats(); drawGeo(); bcPanel(); calcInfo(); projPanel(); probeCheck();
}
function geoStats() {
  if (!mesh) { ["#ms_n", "#ms_e", "#ms_b", "#ms_f"].forEach((s) => ($(s).value = "–")); $("#stMesh").textContent = "No mesh"; return; }
  const ext = S.geo.domain === "exterior", r = Core.refProps(S.mat), fmax = r.c / (6 * S.geo.h);
  $("#ms_n").value = mesh.nn.toLocaleString(); $("#ms_e").value = mesh.ne.toLocaleString(); $("#ms_el").textContent = mesh.dim === 3 ? "Tetrahedra:" : "Triangles:";
  const nb = mesh.dim === 2 ? (ext ? mesh.bem.length : mesh.bgroup.length) : mesh.bgroup.length;
  $("#ms_b").value = nb.toLocaleString(); $("#ms_f").value = fmt(fmax, 4);
  $("#ms_note").textContent = ext ? "Exterior problem: only the surface (" + nb + " boundary elements) is used by the BEM solver; the interior mesh is used for CHIEF points." : "";
  $("#stMesh").textContent = (ext ? "BEM: " + nb.toLocaleString() + " boundary elements" : "FEM: " + mesh.nn.toLocaleString() + " nodes, " + mesh.ne.toLocaleString() + (mesh.dim === 3 ? " tetrahedra" : " triangles")) + "  ·  max. frequency ≈ " + fmt(fmax, 3) + " Hz";
}
function groupColor(i) { return TAB10[i % 10]; }
function meshScene(selGroup, withMarkers) {
  if (!mesh) return null;
  const m = mesh, ext = S.geo.domain === "exterior";
  const markers = withMarkers ? sceneMarkers() : [];
  if (m.dim === 2) {
    const pos = new Float32Array(3 * m.nn); for (let i = 0; i < m.nn; i++) { pos[3 * i] = m.nodes[2 * i]; pos[3 * i + 1] = m.nodes[2 * i + 1]; }
    const base = hexRGB(document.documentElement.dataset.theme === "dark" || matchMedia("(prefers-color-scheme: dark)").matches && document.documentElement.dataset.theme !== "light" ? "#3a5a73" : "#cfe6f5");
    const TC = new Uint8Array(3 * m.ne); for (let t = 0; t < m.ne; t++) TC.set(ext ? [170, 170, 170] : base, 3 * t);
    const lines = [], pick = [], labels = [];
    m.groups.forEach((gname, gi) => {
      const pts = [];
      let sx = 0, sy = 0, cnt = 0;
      for (let e = 0; e < m.bgroup.length; e++) if (m.bgroup[e] === gi) { const a = m.bedges[2 * e], b = m.bedges[2 * e + 1]; pts.push(m.nodes[2 * a], m.nodes[2 * a + 1], 0, m.nodes[2 * b], m.nodes[2 * b + 1], 0); pick.push([m.nodes[2 * a], m.nodes[2 * a + 1], m.nodes[2 * b], m.nodes[2 * b + 1], gname]); sx += m.nodes[2 * a]; sy += m.nodes[2 * a + 1]; cnt++; }
      lines.push({ pts, color: groupColor(gi), w: gname === selGroup ? 7 : 3.5 });
      if (selGroup !== undefined && cnt) { // label at the edge element nearest to the group's mean
        let best = 0, bd = Infinity; for (let k = 0; k < pts.length; k += 6) { const d = Math.hypot(pts[k] - sx / cnt, pts[k + 1] - sy / cnt); if (d < bd) { bd = d; best = k; } }
        labels.push({ x: (pts[best] + pts[best + 3]) / 2, y: (pts[best + 1] + pts[best + 4]) / 2, text: gname, color: groupColor(gi) });
      }
    });
    if (selGroup === undefined) lines.forEach((l) => (l.w = 2.5));
    const extra = markers.map((mk) => [mk.x, mk.y, 0]);
    return { key: "geo2", dim: 2, pos, tris: Uint32Array.from(m.tris), triColor: TC, lines, pickLines: pick, labels: selGroup !== undefined ? labels : [], markers, extra };
  }
  const pos = Float32Array.from(m.nodes), nf = m.bgroup.length, TC = new Uint8Array(3 * nf), tg = [];
  for (let f = 0; f < nf; f++) { const gi = m.bgroup[f], gn = m.groups[gi]; let c = hexRGB(groupColor(gi)); if (selGroup !== undefined && selGroup !== null && gn !== selGroup) c = c.map((v) => Math.round(v * 0.35 + 165)); TC.set(c, 3 * f); tg.push(gn); }
  return { key: "geo3", dim: 3, pos, tris: Uint32Array.from(m.bfaces), triColor: TC, triGroup: tg, cull: ext ? "back" : "front", markers, extra: markers.map((mk) => [mk.x, mk.y, mk.z || 0]) };
}
function sceneMarkers() {
  const d3 = S.geo.dim === 3, mk = [];
  S.sources.forEach((s) => { if (s.on !== false) mk.push({ kind: "src", x: +s.x, y: +s.y, z: d3 ? +s.z : 0, label: s.name }); });
  S.probes.forEach((p) => mk.push({ kind: "probe", x: +p.x, y: +p.y, z: d3 ? +p.z : 0, label: p.name }));
  return mk;
}
let vGeo, vBc, pMat, pCalc, vRes, pRes;
function drawGeo() {
  if (!vGeo) return;
  const sc = meshScene(undefined, true);
  if (!sc) return;
  sc.edgesOK = true; vGeo.set(sc, true);
  $("#hintGeo").textContent = mesh.dim === 3 ? "Drag to rotate, Shift+drag to pan, wheel to zoom." + (S.geo.domain === "interior" ? " Walls facing you are hidden so you can look inside." : "") : "Drag to pan, wheel to zoom.";
}

/* ---------------- materials ---------------- */
const MATLIB = [
  { name: "Air, 20 °C", m: { type: "air", name: "Air", T: 20, p0: 101325 } },
  { name: "Air, 0 °C", m: { type: "air", name: "Air (0 °C)", T: 0, p0: 101325 } },
  { name: "Water", m: { type: "fluid", name: "Water", rho: 998, c: 1481, eta: 0 } },
  { name: "Helium", m: { type: "fluid", name: "Helium", rho: 0.166, c: 1007, eta: 0 } },
  { name: "Damped air (η = 0.02)", m: { type: "fluid", name: "Damped air", rho: 1.204, c: 343.2, eta: 0.02 } },
  { name: "Glass wool, σ = 10 kPa·s/m²", m: { type: "porous", name: "Glass wool", T: 20, p0: 101325, sigma: 10000 } },
  { name: "Mineral wool, σ = 30 kPa·s/m²", m: { type: "porous", name: "Mineral wool", T: 20, p0: 101325, sigma: 30000 } },
];
$("#matLib").innerHTML = MATLIB.map((l, i) => '<div class="it" data-ml="' + i + '" tabindex="0">' + esc(l.name) + "</div>").join("");
$$("#matLib .it").forEach((e) => (e.onclick = e.onkeydown = (ev) => { if (ev.type === "keydown" && ev.key !== "Enter") return; Object.assign(S.mat, clone(MATLIB[+e.dataset.ml].m)); syncInputs(); changed("mat.type"); }));
function matPanel() {
  const r = Core.refProps(S.mat);
  $("#m_orho").value = fmt(r.rho, 5); $("#m_oc").value = fmt(r.c, 5); $("#m_oz").value = fmt(r.rho * r.c, 5);
  $("#m_note").textContent = S.mat.type === "porous" ? "Equivalent fluid with complex, frequency-dependent density and speed of sound. Eigenfrequency and time-domain calculations use the air values." : S.mat.type === "fluid" && S.mat.eta > 0 ? "The loss factor makes the speed of sound complex: c = c₀√(1+iη)." : "";
  if (!pMat) return;
  const fr = [], N = 120; for (let i = 0; i < N; i++) fr.push(20 * Math.pow(1000, i / (N - 1)));
  if (S.mat.type === "porous") {
    const d = +S.mat.d || 0.05, z0 = r.rho * r.c, zr = [], zi = [], al = [];
    fr.forEach((f) => {
      const m = Core.material(S.mat, f), w = 2 * Math.PI * f;
      const Zc = cmul(m.rho, m.c), kc = cdiv([w, 0], m.c), kd = [kc[0] * d, kc[1] * d];
      // Zs = -i Zc cot(kc d)
      const cot = cdiv(ccos(kd), csin(kd)), Zs = cmul([0, -1], cmul(Zc, cot)), R = cdiv([Zs[0] - z0, Zs[1]], [Zs[0] + z0, Zs[1]]);
      zr.push(Zc[0] / z0); zi.push(Zc[1] / z0); al.push(1 - (R[0] * R[0] + R[1] * R[1]));
    });
    pMat.set([{ x: fr, y: al, label: "Absorption α, " + fmt(d * 1000, 3) + " mm layer on a rigid wall", color: LINEC[0], marker: false, lw: 2 }, { x: fr, y: zr, label: "Re(Zc)/ρ₀c₀", color: LINEC[1], marker: false }, { x: fr, y: zi, label: "Im(Zc)/ρ₀c₀", color: LINEC[2], marker: false, dash: [6, 4] }], { xlog: true, xlabel: "Frequency [Hz]", ylabel: "[-]" });
  } else {
    const lam = fr.map((f) => Core.material(S.mat, f).c[0] / f), h6 = fr.map(() => 6 * S.geo.h);
    pMat.set([{ x: fr, y: lam, label: "Wavelength λ = c/f", color: LINEC[0], marker: false, lw: 2 }, { x: fr, y: h6, label: "6 × element size (mesh limit)", color: LINEC[2], marker: false, dash: [6, 4] }], { xlog: true, ylog: true, xlabel: "Frequency [Hz]", ylabel: "Length [m]" });
  }
}
const cmul = (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]], cdiv = (a, b) => { const d = b[0] * b[0] + b[1] * b[1]; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; };
const ccos = (z) => [Math.cos(z[0]) * Math.cosh(z[1]), -Math.sin(z[0]) * Math.sinh(z[1])], csin = (z) => [Math.sin(z[0]) * Math.cosh(z[1]), Math.cos(z[0]) * Math.sinh(z[1])];

/* ---------------- boundaries ---------------- */
function bcOf(g) { return S.bcs[g] || { type: "rigid" }; }
function bcText(b) {
  switch (b.type) {
    case "velocity": return "vₙ = " + fmt(+b.vn) + " m/s" + (+b.phase ? " ∠" + fmt(+b.phase) + "°" : "");
    case "pressure": return "p = " + fmt(+b.p) + " Pa";
    case "impedance": return "Z = " + fmt(+b.zr) + (+b.zi >= 0 ? " + " : " − ") + fmt(Math.abs(+b.zi)) + "i";
    case "absorption": return "α = " + fmt(+b.alpha);
    case "radiation": return "Radiation (ρc)";
    default: return "Rigid";
  }
}
const BCDEF = { velocity: { vn: 0.01, phase: 0 }, pressure: { p: 1, phase: 0 }, impedance: { zr: 2000, zi: 0 }, absorption: { alpha: 0.5 }, radiation: {}, rigid: {} };
function bcSet(field, v) {
  const g = S.ui.sel; if (!g) return;
  let b = S.bcs[g] ? S.bcs[g] : { type: "rigid" };
  if (field === "type") b = Object.assign({ type: v }, clone(BCDEF[v]), Object.fromEntries(Object.entries(b).filter(([k]) => k !== "type")));
  else b[field] = v;
  if (b.type === "rigid") delete S.bcs[g]; else S.bcs[g] = b;
  dirty = true; updTitle(); clearTimeout(saveT); saveT = setTimeout(persist, 400);
  bcEditor(); bcListRender(); drawBc();
}
function bcListRender() {
  if (!mesh) { $("#bcList").innerHTML = '<div class="it small">No mesh</div>'; return; }
  $("#bcList").innerHTML = mesh.groups.map((g, i) => '<div class="it' + (g === S.ui.sel ? " sel" : "") + '" data-g="' + esc(g) + '" tabindex="0"><span class="chip" style="background:' + groupColor(i) + '"></span><span style="flex:1">' + esc(g) + '</span><span class="small">' + esc(bcText(bcOf(g))) + "</span></div>").join("");
  $$("#bcList .it").forEach((e) => (e.onclick = e.onkeydown = (ev) => { if (ev.type === "keydown" && ev.key !== "Enter") return; selectGroup(e.dataset.g); }));
}
function selectGroup(g) { S.ui.sel = g; bcListRender(); bcEditor(); drawBc(); }
function bcEditor() {
  const g = S.ui.sel, b = bcOf(g || "");
  $("#bc_name").value = g || "–";
  $$("[data-bc]").forEach((e) => { if (e === document.activeElement) return; const v = e.dataset.bc === "type" ? b.type : b[e.dataset.bc]; e.value = v == null ? (BCDEF[b.type] || {})[e.dataset.bc] ?? "" : v; });
  $$("[data-bcshow]").forEach((e) => (e.hidden = e.dataset.bcshow !== b.type));
}
function srcTable() {
  const d3 = S.geo.dim === 3;
  $("#srcTable").innerHTML = "<tr><th></th><th>Name</th><th>x [m]</th><th>y [m]</th>" + (d3 ? "<th>z [m]</th>" : "") + "<th>Q [" + (d3 ? "m³/s" : "m²/s") + "]</th><th></th></tr>" +
    S.sources.map((s, i) => '<tr><td><input type="checkbox" aria-label="Active" id="src_on' + i + '" data-bind="sources.' + i + '.on"></td><td><input type="text" id="src_n' + i + '" data-bind="sources.' + i + '.name"></td>' + ["x", "y"].concat(d3 ? ["z"] : []).map((k) => '<td><input type="number" step="any" id="src_' + k + i + '" data-bind="sources.' + i + "." + k + '"></td>').join("") + '<td><input type="number" step="any" id="src_q' + i + '" data-bind="sources.' + i + '.Q"></td><td><button class="x" data-rs="' + i + '" aria-label="Remove source">✕</button></td></tr>').join("");
  $$("[data-rs]").forEach((b) => (b.onclick = () => { S.sources.splice(+b.dataset.rs, 1); srcTable(); syncInputs(); changed("sources"); }));
  $("#srcNote").textContent = S.sources.length ? "Q is the volume velocity amplitude of a monopole source." : "No point sources. Use a velocity boundary, a pressure boundary" + (S.geo.domain === "exterior" ? " or the incident plane wave" : "") + " to excite the model, or add a point source.";
}
$("#addSrc").onclick = () => { const c = mesh ? meshCentre() : [0, 0, 0]; S.sources.push({ name: "S" + (S.sources.length + 1), x: +c[0].toFixed(3), y: +c[1].toFixed(3), z: +c[2].toFixed(3), Q: 0.001, on: true }); srcTable(); syncInputs(); changed("sources"); };
function meshCentre() { const P = mesh.nodes, d = mesh.dim, mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity]; for (let i = 0; i < mesh.nn; i++) for (let r = 0; r < d; r++) { mn[r] = Math.min(mn[r], P[d * i + r]); mx[r] = Math.max(mx[r], P[d * i + r]); } return [0, 1, 2].map((r) => (r < d ? (mn[r] + mx[r]) / 2 : 0)); }
function bcPanel() { bcListRender(); bcEditor(); srcTable(); syncInputs(); drawBc(); }
function drawBc() {
  if (!vBc || !mesh) return;
  const sc = meshScene(S.ui.sel || null, true);
  if (S.geo.domain === "exterior" && S.inc.on) { // incident wave arrow
    const c = meshCentre(), sz = Math.max(...vBcSize()), ph = (S.inc.phi * Math.PI) / 180, th = ((S.inc.theta || 0) * Math.PI) / 180, d = [Math.cos(ph) * Math.cos(th), Math.sin(ph) * Math.cos(th), Math.sin(th)];
    const st = [c[0] - d[0] * sz * 1.1, c[1] - d[1] * sz * 1.1, (mesh.dim === 3 ? S.geo.H / 2 : 0) - d[2] * sz * 1.1];
    sc.markers.push({ kind: "arrow", x: st[0], y: st[1], z: st[2], x2: st[0] + d[0] * sz * 0.45, y2: st[1] + d[1] * sz * 0.45, z2: st[2] + d[2] * sz * 0.45, label: "Plane wave" });
    sc.extra.push(st);
  }
  sc.edgesOK = false; vBc.set(sc, true);
  $("#hintBc").textContent = "Click a boundary to select it." + (mesh.dim === 3 ? " Drag to rotate." : "");
}
function vBcSize() { const P = mesh.nodes, d = mesh.dim, mn = [Infinity, Infinity], mx = [-Infinity, -Infinity]; for (let i = 0; i < mesh.nn; i++) for (let r = 0; r < 2; r++) { mn[r] = Math.min(mn[r], P[d * i + r]); mx[r] = Math.max(mx[r], P[d * i + r]); } return [mx[0] - mn[0], mx[1] - mn[1]]; }

/* ---------------- calculation ---------------- */
function prTable() {
  const d3 = S.geo.dim === 3;
  $("#prTable").innerHTML = "<tr><th>Name</th><th>x [m]</th><th>y [m]</th>" + (d3 ? "<th>z [m]</th>" : "") + "<th></th></tr>" +
    S.probes.map((p, i) => '<tr><td><input type="text" id="pr_n' + i + '" data-bind="probes.' + i + '.name"></td>' + ["x", "y"].concat(d3 ? ["z"] : []).map((k) => '<td><input type="number" step="any" id="pr_' + k + i + '" data-bind="probes.' + i + "." + k + '"></td>').join("") + '<td><button class="x" data-rp="' + i + '" aria-label="Remove result point">✕</button></td></tr>').join("");
  $$("[data-rp]").forEach((b) => (b.onclick = () => { S.probes.splice(+b.dataset.rp, 1); prTable(); syncInputs(); changed("probes"); }));
}
$("#addPr").onclick = () => { const c = mesh ? meshCentre() : [0, 0, 0]; S.probes.push({ name: "P" + (S.probes.length + 1), x: +c[0].toFixed(3), y: +c[1].toFixed(3), z: +c[2].toFixed(3) }); prTable(); syncInputs(); changed("probes"); };
function probeCheck() {
  if (!mesh) return;
  const ext = S.geo.domain === "exterior", bad = [];
  S.probes.forEach((p) => {
    const inside = Core.inPoly(+p.x, +p.y, mesh.outer) && !(mesh.holes || []).some((h) => Core.inPoly(+p.x, +p.y, h));
    const inZ = mesh.dim !== 3 || (+p.z >= 0 && +p.z <= S.geo.H);
    if (ext ? inside && inZ : !(inside && inZ)) bad.push(p.name);
  });
  $("#prNote").textContent = bad.length ? (ext ? "Inside the body: " : "Outside the fluid domain: ") + bad.join(", ") : "";
}
function calcInfo() {
  const ext = S.geo.domain === "exterior";
  $("#c_method").value = ext ? "BEM – exterior radiation / scattering" : "FEM – interior";
  $("#c_eig").disabled = ext; $("#c_time").disabled = ext;
  if (ext) { S.run.eig = false; S.run.time = false; }
  const fl = Core.freqList(S.frf); $("#c_df").value = S.frf.spacing === "lin" && fl.length > 1 ? fmt(fl[1] - fl[0], 4) : S.frf.spacing === "third" ? fl.length + " bands" : "log";
  const sig = S.time.signal, fmax = +sig.f0 * (sig.type === "gauss" ? 1.5 : 2), dt = +S.time.dt > 0 ? +S.time.dt : 1 / (20 * fmax);
  $("#c_nst").value = Math.ceil(+S.time.tend / dt).toLocaleString() + " × " + fmt(dt * 1e6, 3) + " µs";
  const notes = [];
  if (ext) notes.push("Exterior problems use BEM: only the frequency response is available.");
  if (mesh) {
    const r = Core.refProps(S.mat), fm = r.c / (6 * S.geo.h);
    if (S.run.frf && +S.frf.f1 > fm * 1.05) notes.push("End frequency is above the mesh limit (" + fmt(fm, 3) + " Hz). Results at high frequencies will be inaccurate; reduce the element size.");
    if (S.run.time && fmax > fm * 1.05) notes.push("The signal contains frequencies up to " + fmt(fmax, 3) + " Hz, above the mesh limit.");
  }
  const anyEx = S.sources.some((s) => s.on !== false) || Object.values(S.bcs).some((b) => b.type === "velocity" || (b.type === "pressure" && +b.p)) || (ext && S.inc.on);
  if (!anyEx) notes.push("There is no excitation yet: add a source or a velocity / pressure boundary.");
  $("#c_note").innerHTML = notes.map((n) => '<span class="warn">' + esc(n) + "</span>").join("<br>");
  $("#c_dof").value = mesh ? (ext ? (mesh.dim === 2 ? mesh.bem.length : mesh.bgroup.length).toLocaleString() + " surface unknowns (dense)" : mesh.nn.toLocaleString() + " nodal pressures (sparse)") : "–";
  prTable(); syncInputs(); probeCheck();
}
let worker = null, running = false, t0 = 0;
const coreSrc = document.getElementById("core").textContent;
function newWorker() {
  const src = coreSrc + "\nonmessage=function(e){var P=e.data,last=0;try{var st=Core.run(P,function(kind,fr,msg,live){var now=Date.now();if(live||now-last>120||fr>=1){last=now;postMessage({type:'progress',kind:kind,fr:fr,msg:msg,live:live});}});postMessage({type:'done',studies:st});}catch(err){postMessage({type:'error',msg:String(err&&err.message||err)});}};";
  return new Worker(URL.createObjectURL(new Blob([src], { type: "text/javascript" })));
}
function log(msg) { const l = $("#log"); l.textContent += msg + "\n"; l.scrollTop = l.scrollHeight; }
function setBusy(b) { running = b; $("#cRun").disabled = b; $("#cStop").disabled = !b; const s = $("#solverState"); s.textContent = b ? "running" : "idle"; s.classList.toggle("busy", b); }
function runCalc() {
  if (running) return;
  if (!mesh) { log("No valid mesh. Check the geometry."); return; }
  const ext = S.geo.domain === "exterior";
  if (!S.run.frf && !S.run.eig && !S.run.time) { log("Select at least one calculation type."); go("calc"); return; }
  if (ext && mesh.dim === 3 && mesh.bgroup.length > 2500) { log("Too many boundary elements for BEM (" + mesh.bgroup.length + "). Increase the element size."); return; }
  const P = clone(S); delete P.ui; P.stamp = Date.now();
  if (!P.probes.length) P.probes = [];
  setBusy(true); t0 = performance.now();
  $("#log").textContent = "";
  log("Started " + new Date().toLocaleTimeString() + " – " + (ext ? "BEM, " + (mesh.dim === 2 ? mesh.bem.length : mesh.bgroup.length) + " elements" : "FEM, " + mesh.nn + " nodes"));
  const live = { f: [], v: P.probes.map(() => []) };
  livePlot(live, P);
  worker = worker || newWorker();
  let lastKind = "";
  worker.onmessage = (e) => {
    const m = e.data;
    if (m.type === "progress") {
      const lbl = KINDNAME[m.kind] + ": " + m.msg;
      $("#pbar").style.width = (m.fr * 100).toFixed(1) + "%"; $("#ptext").textContent = lbl;
      if (m.kind !== lastKind) { log(KINDNAME[m.kind] + "…"); lastKind = m.kind; }
      if (m.live) { live.f.push(m.live.f); m.live.probe.forEach((p, k) => live.v[k].push(spl(Math.hypot(p[0], p[1])))); livePlot(live, P); }
    } else if (m.type === "done") {
      const dtm = (performance.now() - t0) / 1000;
      const hm = new Date(P.stamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      studies.forEach((s) => (s.checked = false));
      m.studies.forEach((s) => { s.id = studySeq++; s.name = KINDNAME[s.kind] + " (" + s.method + " " + s.dim + "D) " + hm; s.checked = true; s.project = S.info.name; studies.push(s); log("✓ " + s.name + (s.kind === "eig" ? ": " + Array.from(s.eig.freqs).slice(0, 8).map((f) => fmt(f, 4)).join(", ") + (s.eig.freqs.length > 8 ? " … Hz" : " Hz") : "")); });
      log("Finished in " + dtm.toFixed(1) + " s. Open Results to look at the fields.");
      $("#pbar").style.width = "100%"; $("#ptext").textContent = "Done in " + dtm.toFixed(1) + " s";
      setBusy(false); resList(); projPanel(); S.ui.res.idx = 0;
      const tm = m.studies.find((s) => s.kind === "time");
      if (tm && !m.studies.some((s) => s.kind === "frf")) { pCalc.set(P.probes.map((p, k) => ({ x: Array.from(tm.time.t, (t) => t * 1000), y: Array.from(tm.time.probe[k]), label: p.name, color: LINEC[k % 8], marker: false })), { xlabel: "Time [ms]", ylabel: "Pressure [Pa]" }); }
      const eg = m.studies.find((s) => s.kind === "eig");
      if (eg && !m.studies.some((s) => s.kind === "frf") && !tm) pCalc.set([{ kind: "vline", x: Array.from(eg.eig.freqs), y: [], labels: Array.from(eg.eig.freqs, (f, i) => "" + (i + 1)), color: "#d62728", dash: [5, 4], label: "Eigenfrequencies" }], { xlabel: "Frequency [Hz]", ylabel: "", ylim: [0, 1] });
      else if (eg) { const s = pCalc.series.concat([{ kind: "vline", x: Array.from(eg.eig.freqs).filter((f) => f >= +P.frf.f0 && f <= +P.frf.f1), y: [], color: "#d62728", dash: [5, 4], label: "Eigenfrequencies", lw: 1 }]); pCalc.set(s, Object.assign({}, pCalc.o, { keepView: true })); }
      if (S.ui.page === "results") { fieldSel(); plotResults(); }
    } else if (m.type === "error") { log("Error: " + m.msg); setBusy(false); $("#ptext").textContent = "Failed"; }
  };
  worker.postMessage(P);
}
function livePlot(live, P) {
  pCalc.set(P.probes.map((p, k) => ({ x: live.f.slice(), y: live.v[k].slice(), label: p.name, color: LINEC[k % 8] })), { xlabel: "Frequency [Hz]", ylabel: "Sound pressure level [dB re 20 µPa]", empty: P.run.frf ? (P.probes.length ? "" : "Add result points to see a response curve") : "Frequency response not selected", keepView: false });
}
$("#cRun").onclick = runCalc;
$("#cStop").onclick = () => { if (worker) worker.terminate(); worker = null; setBusy(false); log("Stopped by user."); $("#ptext").textContent = "Stopped"; };
const spl = (amp) => 20 * Math.log10(Math.max(amp, 1e-12) / Math.SQRT2 / 2e-5);

/* ---------------- project page ---------------- */
function projPanel() {
  const r = Core.refProps(S.mat);
  $("#pm_dim").value = S.geo.dim === 3 ? "3D (extruded " + S.geo.shape + ", H = " + S.geo.H + " m)" : "2D (plane, per metre depth)";
  $("#pm_dom").value = S.geo.domain === "exterior" ? "Exterior (BEM)" : "Interior (FEM)";
  $("#pm_mat").value = (S.mat.name || S.mat.type) + ", c₀ = " + fmt(r.c, 4) + " m/s";
  $("#pm_mesh").value = $("#stMesh").textContent;
  $("#projStudies").innerHTML = studies.length ? studies.map((s) => '<div class="it" data-sid="' + s.id + '" tabindex="0">' + esc(s.name) + "</div>").join("") : '<div class="it small">No calculations yet. Go to Calculate and press Calculate.</div>';
  $$("#projStudies .it[data-sid]").forEach((e) => (e.onclick = () => { $$("#projStudies .it").forEach((x) => x.classList.remove("sel")); e.classList.add("sel"); }));
}
const projSel = () => { const e = $("#projStudies .it.sel"); return e ? studies.find((s) => s.id === +e.dataset.sid) : null; };
$("#pView").onclick = () => { const s = projSel(); if (s) { studies.forEach((x) => (x.checked = x === s)); } go("results"); };
$("#pRemove").onclick = () => { const s = projSel(); if (s) { studies = studies.filter((x) => x !== s); projPanel(); resList(); } };

/* ---------------- results ---------------- */
let activeId = null, held = [], hold = false;
function resList() {
  $("#resList").innerHTML = studies.length ? studies.map((s) => '<label class="' + (s.id === activeId ? "it sel" : "it") + '" data-sid="' + s.id + '"><input type="checkbox" ' + (s.checked ? "checked" : "") + ' data-chk="' + s.id + '"> ' + esc(s.name) + "</label>").join("") : '<div class="it small">No calculations yet</div>';
  $$("#resList [data-chk]").forEach((c) => (c.onchange = () => { const s = studies.find((x) => x.id === +c.dataset.chk); s.checked = c.checked; if (c.checked) activeId = s.id; resList(); fieldSel(); plotResults(); }));
  $$("#resList label[data-sid]").forEach((l) => l.addEventListener("click", (e) => { if (e.target.tagName === "INPUT") return; activeId = +l.dataset.sid; }));
  $("#selAll").checked = studies.length > 0 && studies.every((s) => s.checked);
}
$("#selAll").onchange = (e) => { studies.forEach((s) => (s.checked = e.target.checked)); resList(); fieldSel(); plotResults(); };
const checked = () => studies.filter((s) => s.checked);
function active() { const c = checked(); return c.find((s) => s.id === activeId) || c[0] || null; }
$("#rRemove").onclick = () => { studies = studies.filter((s) => !s.checked); resList(); projPanel(); fieldSel(); plotResults(); };
$("#rRename").onclick = () => {
  const s = active(); if (!s) return;
  const b = modal("Rename calculation", '<div class="row w"><label for="rnIn">Name:</label><input id="rnIn" type="text"></div><div class="btns"><button class="b" id="rnOk">Rename</button></div>');
  const i = b.querySelector("#rnIn"); i.value = s.name; i.focus(); i.select();
  const ok = () => { s.name = i.value.trim() || s.name; $("#modal").hidden = true; resList(); projPanel(); plotResults(); };
  b.querySelector("#rnOk").onclick = ok; i.onkeydown = (e) => { if (e.key === "Enter") ok(); };
};
$("#rCopy").onclick = () => copyText(S.ui.res.view === "field" ? vRes.csv() : pRes.csv(), "Data (CSV)");
$("#rExport").onclick = $("#rCopy").onclick;
$("#rHold").onclick = (e) => { hold = !hold; e.currentTarget.classList.toggle("on", hold); if (hold) held = pRes.series.filter((s) => s.kind !== "vline").map((s) => Object.assign({}, s, { dash: [5, 3] })); else held = []; plotResults(); };
$("#rPlot").onclick = () => plotResults(true);
const AW = (f) => { const f2 = f * f, ra = (12194 ** 2 * f2 * f2) / ((f2 + 20.6 ** 2) * Math.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2)); return 20 * Math.log10(ra) + 2.0; };
const CW = (f) => { const f2 = f * f, rc = (12194 ** 2 * f2) / ((f2 + 20.6 ** 2) * (f2 + 12194 ** 2)); return 20 * Math.log10(rc) + 0.062; };
function respSeries(s, k, q, band, wt) {
  const F = s.frf.freqs, re = s.frf.probe[k].re, im = s.frf.probe[k].im, W = (f) => (wt === "A" ? AW(f) : wt === "C" ? CW(f) : 0);
  if (band !== "narrow" && (q === "spl" || q === "abs")) {
    const nb = band === "third" ? 3 : 1, x = [], y = [];
    for (let b = -20 * nb; b < 15 * nb; b++) {
      const fc = 1000 * Math.pow(2, b / nb), lo = fc * Math.pow(2, -0.5 / nb), hi = fc * Math.pow(2, 0.5 / nb);
      let e = 0, n = 0; for (let i = 0; i < F.length; i++) if (F[i] >= lo && F[i] < hi) { e += (re[i] * re[i] + im[i] * im[i]) * Math.pow(10, W(F[i]) / 10); n++; }
      if (n) { x.push(fc); const amp = Math.sqrt(e / n); y.push(q === "spl" ? spl(amp) : amp); }
    }
    return { x, y };
  }
  const y = [];
  for (let i = 0; i < F.length; i++) {
    const amp = Math.hypot(re[i], im[i]) * Math.pow(10, W(F[i]) / 20);
    y.push(q === "spl" ? spl(amp) : q === "abs" ? amp : q === "re" ? re[i] : q === "phase" ? (Math.atan2(im[i], re[i]) * 180) / Math.PI : amp);
  }
  return { x: Array.from(F), y };
}
const QLAB = { spl: "Sound pressure level [dB re 20 µPa]", abs: "Pressure amplitude |p| [Pa]", re: "Re(p) [Pa]", phase: "Phase [°]" };
function plotResults() {
  const R = S.ui.res, sel = checked();
  const isField = R.view === "field";
  $("#cvRes").hidden = false;
  if (!isField) {
    stopAnim();
    pRes.host.hidden = false; vRes.host.hidden = true; $("#tbRes").hidden = true; $("#tbResP").hidden = false;
    $("#hintRes").textContent = "";
    if (!sel.length) { pRes.set([], { empty: studies.length ? "Tick a calculation on the left" : "No calculations yet – go to Calculate", xlabel: "Frequency [Hz]", ylabel: QLAB[R.q] }); return; }
    const kind = (active() || sel[0]).kind, series = [];
    let ci = 0;
    if (kind === "time") {
      sel.filter((s) => s.kind === "time").forEach((s) => s.probes.forEach((p, k) => series.push({ x: Array.from(s.time.t, (t) => t * 1000), y: Array.from(s.time.probe[k]), label: (sel.length > 1 ? s.name + " – " : "") + p.name, color: LINEC[ci++ % 8], marker: false })));
      pRes.set(held.concat(series), { xlabel: "Time [ms]", ylabel: "Pressure p(t) [Pa]", legendRight: true });
      return;
    }
    const frfs = sel.filter((s) => s.kind === "frf"), eigs = sel.filter((s) => s.kind === "eig");
    let logx = false;
    frfs.forEach((s) => { const F = s.frf.freqs; if (F.length > 2 && F[F.length - 1] / F[0] > 8 && Math.abs(F[2] - F[1] - (F[1] - F[0])) > 1e-6 * F[1]) logx = true; if (R.band !== "narrow") logx = true; s.probes.forEach((p, k) => { const d = respSeries(s, k, R.q, R.band, R.wt); series.push({ x: d.x, y: d.y, label: (sel.length > 1 ? s.name + " – " : "") + p.name + (R.wt !== "Z" && (R.q === "spl" || R.q === "abs") ? " (" + R.wt + ")" : ""), color: LINEC[ci++ % 8], kind: R.band !== "narrow" ? "line" : "line" }); }); });
    eigs.forEach((s) => { let fs = Array.from(s.eig.freqs); if (frfs.length) { const lo = Math.min(...frfs.map((f) => f.frf.freqs[0])), hi = Math.max(...frfs.map((f) => f.frf.freqs[f.frf.freqs.length - 1])); fs = fs.filter((f) => f >= lo && f <= hi); } series.push({ kind: "vline", x: fs, y: [], labels: frfs.length ? null : fs.map((f, i) => "" + (i + 1)), color: "#d62728", dash: [5, 4], lw: 1, label: "Eigenfrequencies" + (eigs.length > 1 ? " – " + s.name : "") }); });
    const yl = R.q === "spl" && R.wt !== "Z" ? "Sound pressure level [dB(" + R.wt + ")]" : QLAB[R.q];
    pRes.set(held.concat(series), { xlog: logx, xlabel: R.band === "narrow" ? "Frequency [Hz]" : (R.band === "third" ? "1/3-octave" : "Octave") + " band centre frequency [Hz]", ylabel: frfs.length ? yl : "", ylim: frfs.length ? null : [0, 1], legendRight: !frfs.length });
    return;
  }
  pRes.host.hidden = true; vRes.host.hidden = false; $("#tbRes").hidden = false; $("#tbResP").hidden = true;
  const s = active();
  if (!s || !s.field || !s.field.values.length) { stopAnim(); vRes.set({ key: "none", dim: 2, pos: new Float32Array([0, 0, 0, 1, 1, 0]), tris: new Uint32Array(0), title: s ? "This calculation has no stored fields (tick “Store pressure fields” before calculating)" : "Tick a calculation on the left" }); $("#hintRes").textContent = ""; return; }
  drawField(s, 0);
  if (R.anim && (s.kind !== "frf" || R.q === "re" || s.kind === "time")) startAnim(); else stopAnim();
}
function fieldSel() {
  const s = active(), R = S.ui.res, sel = $("#r_idx");
  $("#r_tw").hidden = true; sel.parentElement.hidden = false;
  if (!s) { sel.innerHTML = ""; return; }
  $("#r_q").disabled = R.view === "field" && s.kind !== "frf";
  if (s.kind === "frf") { $("#r_idxl").textContent = "Frequency:"; sel.innerHTML = Array.from(s.frf.freqs, (f, i) => '<option value="' + i + '">' + fmt(f, 5) + " Hz</option>").join(""); }
  else if (s.kind === "eig") { $("#r_idxl").textContent = "Mode:"; sel.innerHTML = Array.from(s.eig.freqs, (f, i) => '<option value="' + i + '">Mode ' + (i + 1) + ": " + fmt(f, 5) + " Hz</option>").join(""); }
  else { $("#r_idxl").textContent = "Time:"; sel.parentElement.hidden = true; $("#r_tw").hidden = false; const t = $("#r_t"); t.max = s.time.snapT.length - 1; t.value = Math.min(+t.value, s.time.snapT.length - 1); }
  const n = s.kind === "time" ? s.time.snapT.length : sel.options.length;
  if (S.ui.res.idx >= n) S.ui.res.idx = 0;
  if (s.kind !== "time") sel.value = S.ui.res.idx;
  const d3 = s.field && s.field.dim === 3 && s.method === "FEM";
  $("#r_dispw").hidden = !d3; $("#r_layw").hidden = !(d3 && R.disp === "section");
}
$("#r_idx").onchange = (e) => { S.ui.res.idx = +e.target.value; plotResults(); };
$("#r_t").oninput = (e) => { S.ui.res.idx = +e.target.value; const s = active(); if (s) drawField(s, 0); };
$("#r_disp").addEventListener("change", () => fieldSel());
let animRaf = 0, animPh = 0, animLast = 0;
function startAnim() { if (animRaf) return; animLast = performance.now(); const step = (t) => { const s = active(); if (!s || !S.ui.res.anim || S.ui.res.view !== "field" || S.ui.page !== "results") { animRaf = 0; return; } const dt = (t - animLast) / 1000; animLast = t; if (s.kind === "time") { if (dt > 0.04 || true) { S.ui.res.idx = (S.ui.res.idx + 1) % s.time.snapT.length; $("#r_t").value = S.ui.res.idx; } } else animPh += dt * Math.PI * 1.2; drawField(s, animPh); animRaf = setTimeout(() => requestAnimationFrame(step), s.kind === "time" ? 45 : 30); }; animRaf = requestAnimationFrame(step); }
function stopAnim() { if (animRaf) { clearTimeout(animRaf); cancelAnimationFrame(animRaf); } animRaf = 0; animPh = 0; }
function drawField(s, phase) {
  const R = S.ui.res, F = s.field, idx = Math.min(R.idx, F.values.length - 1), v = F.values[idx], n = F.pos.length / 3, vals = new Float32Array(n);
  let q = s.kind === "frf" ? R.q : "re", unit = "", title = "";
  const cph = Math.cos(phase), sph = Math.sin(phase);
  if (s.kind === "eig") { for (let i = 0; i < n; i++) vals[i] = v.re[i] * cph; unit = "Mode shape (normalised) [-]"; title = "Mode " + (idx + 1) + ": " + fmt(s.eig.freqs[idx], 5) + " Hz"; }
  else if (s.kind === "time") { for (let i = 0; i < n; i++) vals[i] = v.re[i]; unit = "Pressure [Pa]"; title = "t = " + fmt(s.time.snapT[idx] * 1000, 4) + " ms"; $("#r_tl").textContent = "Time: " + fmt(s.time.snapT[idx] * 1000, 4) + " ms (snapshot " + (idx + 1) + " of " + s.time.snapT.length + ")"; }
  else {
    for (let i = 0; i < n; i++) { const a = v.re[i], b = v.im[i]; vals[i] = q === "spl" ? spl(Math.hypot(a, b)) : q === "abs" ? Math.hypot(a, b) : q === "phase" ? (Math.atan2(b, a) * 180) / Math.PI : a * cph - b * sph; }
    unit = QLAB[q]; title = fmt(s.frf.freqs[idx], 5) + " Hz";
  }
  // value range
  let mn = Infinity, mx = -Infinity;
  const usable = F.grid ? (i) => i >= F.grid.nG || !F.grid.inside[i] : () => true;
  if (s.kind === "time") { if (!F._tmax) { let m = 0; F.values.forEach((vv) => { for (let i = 0; i < n; i++) if (usable(i)) m = Math.max(m, Math.abs(vv.re[i])); }); F._tmax = m || 1; } mn = -F._tmax; mx = F._tmax; }
  else if (q === "re" || s.kind === "eig") { let m = 0; for (let i = 0; i < n; i++) if (usable(i)) m = Math.max(m, s.kind === "eig" ? Math.abs(v.re[i]) : Math.hypot(v.re[i], v.im[i])); mn = -m; mx = m || 1; }
  else if (q === "phase") { mn = -180; mx = 180; }
  else { for (let i = 0; i < n; i++) if (usable(i)) { mn = Math.min(mn, vals[i]); mx = Math.max(mx, vals[i]); } if (q === "spl") mn = Math.max(mn, mx - 60); if (q === "abs") mn = 0; }
  const signed = s.kind !== "frf" || q === "re";
  const cmap = R.cmap === "auto" ? (signed ? "coolwarm" : q === "phase" ? "jet" : "viridis") : R.cmap;
  let tris = F.tris, cull = null, cullT = null;
  const d3 = F.dim === 3;
  if (d3 && s.method === "FEM") {
    if (R.disp === "section") {
      const sec = F.section, l = Math.max(0, Math.min(sec.nz, Math.round((+R.layer || 0) * sec.nz))), nb = sec.nb, base = sec.base, nt = base.length / 3;
      const T = new Uint32Array(F.tris.length + base.length); T.set(F.tris); for (let i = 0; i < base.length; i++) T[F.tris.length + i] = base[i] + l * nb;
      tris = T; cullT = new Array(T.length / 3).fill("front"); for (let t = F.tris.length / 3; t < T.length / 3; t++) cullT[t] = null;
      title += "  ·  section z = " + fmt(sec.z[l], 3) + " m";
    } else cull = "front";
  } else if (d3) { cullT = new Array(F.tris.length / 3).fill(null); for (let t = F.surfStart; t < F.tris.length / 3; t++) cullT[t] = "back"; }
  const sc = { key: "res" + s.id + (R.disp || ""), dim: F.dim, pos: F.pos, tris, vals, vmin: mn, vmax: mx, cmap, unit, title: s.name.replace(/ \d\d:.*/, "") + " – " + title, cull, cullT, markers: s.probes.map((p) => ({ kind: "probe", x: p.x, y: p.y, z: F.dim === 3 ? p.z : 0, label: p.name })), fills: F.dim === 2 && F.body ? [{ pts: F.body, color: "#9a9a9a" }] : null, edgesOK: true };
  vRes.set(sc, true);
  vRes.csv = () => { const L = ["x,y,z," + unit]; for (let i = 0; i < n; i++) if (usable(i)) L.push(F.pos[3 * i] + "," + F.pos[3 * i + 1] + "," + F.pos[3 * i + 2] + "," + vals[i]); return L.join("\n"); };
  $("#hintRes").textContent = F.dim === 3 ? "Drag to rotate, Shift+drag to pan, wheel to zoom." : "Drag to pan, wheel to zoom.";
}

/* ---------------- start-up ---------------- */
function init() {
  vGeo = new View($("#cvGeo"), $("#tbGeo"));
  vBc = new View($("#cvBc"), $("#tbBc"), { edges: false });
  vBc.onPick = (g) => selectGroup(g);
  pMat = new Plot($("#cvMat"), $("#tbMat"));
  pCalc = new Plot($("#cvCalc"), $("#tbCalc"));
  // results: one host with a plot and a field view
  const host = $("#cvRes"), tb = $("#tbRes");
  const tbP = document.createElement("div"); tbP.className = "tb"; tbP.id = "tbResP"; tb.after(tbP);
  const c2 = document.createElement("div"); c2.className = "canvas"; c2.innerHTML = "<canvas></canvas>"; host.after(c2);
  pRes = new Plot(c2, tbP);
  vRes = new View(host, tb, { edges: false });
  const hostP = pRes.host; // swap so hint sits in field view host
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(LSKEY) || localStorage.getItem("acousim.project.v1") || "null"); } catch (_) {}
  const hot = window.claude && window.claude.hot;
  const start = (data) => {
    const p = (data && data.S) || saved;
    if (p && p.geo) { S = merge(DEF(), p); }
    syncInputs(); updTitle(); remesh(); matPanel(); calcInfo(); projPanel(); resList();
    const pg = location.hash.slice(1) || (data && data.S && data.S.ui && data.S.ui.page) || "project";
    go($("#p-" + pg) ? pg : "project");
    if (mesh && (S.geo.dim === 2 || mesh.nn < 6000) && S.geo.domain === "interior" ? true : mesh && S.geo.domain === "exterior" && (mesh.dim === 2 || mesh.bgroup.length < 900)) setTimeout(runCalc, 60);
  };
  if (hot) { hot.snapshot(() => ({ S })); hot.ready ? hot.ready((d) => start(d)) : start(hot.data); } else start(null);
}
init();
}
