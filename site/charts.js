// Two stacked panels on one time axis: proton flux (log) above, storm chance below.
// Plain SVG, so it stays sharp and needs no library.

const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
};

const fmtTime = (iso) => {
  const d = new Date(iso);
  return d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";
};
export const fmtPct = (p) => (p == null ? "n/a" : p < 0.001 ? "<0.1%" : (100 * p).toFixed(p < 0.1 ? 1 : 0) + "%");
const fmtFlux = (v) => (v >= 10 ? v.toFixed(0) : v >= 1 ? v.toFixed(1) : v.toFixed(2)) + " pfu";

export function chart(host, d, { probKey = "prob24", threshold = null, onsets = [], height = 300 } = {}) {
  host.innerHTML = "";
  const W = Math.max(320, host.clientWidth || 640);
  const narrow = W < 560;
  const H = height, L = 46, R = narrow ? 14 : 104, T = 24, gap = 30, B = 28;
  const h1 = Math.round((H - T - B - gap) * 0.6), h2 = H - T - B - gap - h1;
  const n = d.time.length;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, class: "chart", role: "img" }, host);
  const x = (i) => L + (W - L - R) * (i / Math.max(1, n - 1));
  const lo = -1, hi = 4;
  const yF = (v) => T + h1 * (1 - (Math.log10(Math.max(v, 0.1)) - lo) / (hi - lo));
  const pmax = Math.max(0.5, Math.ceil(Math.max(...d[probKey].filter((v) => v != null), 0.01) * 10) / 10);
  const top2 = T + h1 + gap;
  const yP = (v) => top2 + h2 * (1 - v / pmax);

  // grid and axes
  for (let e = lo; e <= hi; e++) {
    el("line", { x1: L, x2: W - R, y1: yF(10 ** e), y2: yF(10 ** e), class: "grid" }, svg);
    el("text", { x: L - 8, y: yF(10 ** e) + 4, class: "tick", "text-anchor": "end" }, svg).textContent = e === 0 ? "1" : `10${sup(e)}`;
  }
  for (const v of [0, pmax / 2, pmax]) {
    el("line", { x1: L, x2: W - R, y1: yP(v), y2: yP(v), class: "grid" }, svg);
    el("text", { x: L - 8, y: yP(v) + 4, class: "tick", "text-anchor": "end" }, svg).textContent = `${Math.round(v * 100)}%`;
  }
  el("text", { x: L, y: T - 2, class: "axis-label" }, svg).textContent = ">10 MeV protons, pfu";
  el("text", { x: L, y: top2 - 8, class: "axis-label" }, svg).textContent = probKey === "prob24" ? "chance a storm starts within 24 h" : "chance a storm starts within 6 h";

  // day ticks
  let last = "", lastLabel = -1e9;
  d.time.forEach((iso, i) => {
    const day = iso.slice(0, 10);
    if (day !== last && iso.slice(11, 13) === "00") {
      el("line", { x1: x(i), x2: x(i), y1: T, y2: top2 + h2, class: "grid day" }, svg);
      if (x(i) - lastLabel >= (narrow ? 56 : 60)) {
        const dd = new Date(iso);
        el("text", { x: x(i), y: H - 8, class: "tick", "text-anchor": "middle" }, svg).textContent =
          dd.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
        lastLabel = x(i);
      }
    }
    last = day;
  });

  // labels for the reference lines sit in the right margin, clear of the data
  function note(y, a, b) {
    if (narrow) return;
    const t = el("text", { x: W - R + 10, y: y - 2, class: "tick note" }, svg);
    t.textContent = a;
    el("text", { x: W - R + 10, y: y + 11, class: "tick" }, svg).textContent = b;
  }
  // storm level
  el("line", { x1: L, x2: W - R, y1: yF(10), y2: yF(10), class: "storm-level" }, svg);
  note(yF(10), "storm level", "10 pfu");
  if (threshold != null && threshold < pmax) {
    el("line", { x1: L, x2: W - R, y1: yP(threshold), y2: yP(threshold), class: "threshold" }, svg);
    note(yP(threshold), "warning", "level");
  }

  // onsets
  for (const o of onsets) {
    const i = d.time.findIndex((t) => t >= o);
    if (i < 0) continue;
    el("line", { x1: x(i), x2: x(i), y1: T, y2: top2 + h2, class: "onset" }, svg);
  }

  // flux line
  const path = (vals, f) => {
    let s = "", pen = false;
    vals.forEach((v, i) => {
      if (v == null) { pen = false; return; }
      s += (pen ? "L" : "M") + x(i).toFixed(1) + "," + f(v).toFixed(1); pen = true;
    });
    return s;
  };
  el("path", { d: path(d.p10_pfu, yF), class: "flux" }, svg);

  // probability area, broken where a storm is already under way
  const pv = d[probKey];
  let seg = [];
  const flush = () => {
    if (seg.length > 1) {
      const top = seg.map(([i, v], k) => (k ? "L" : "M") + x(i).toFixed(1) + "," + yP(v).toFixed(1)).join("");
      el("path", { d: top + `L${x(seg[seg.length - 1][0]).toFixed(1)},${yP(0)}L${x(seg[0][0]).toFixed(1)},${yP(0)}Z`, class: "prob-area" }, svg);
      el("path", { d: top, class: "prob" }, svg);
    }
    seg = [];
  };
  pv.forEach((v, i) => (v == null ? flush() : seg.push([i, v])));
  flush();

  // hover layer
  const cursor = el("line", { x1: 0, x2: 0, y1: T, y2: top2 + h2, class: "cursor", visibility: "hidden" }, svg);
  const dotF = el("circle", { r: 4, class: "dot-flux", visibility: "hidden" }, svg);
  const dotP = el("circle", { r: 4, class: "dot-prob", visibility: "hidden" }, svg);
  const tip = document.createElement("div");
  tip.className = "tip"; tip.hidden = true; host.appendChild(tip);
  const hit = el("rect", { x: L, y: T, width: W - L - R, height: top2 + h2 - T, fill: "transparent" }, svg);

  function show(i, fromUser = true) {
    i = Math.max(0, Math.min(n - 1, i));
    const cx = x(i);
    cursor.setAttribute("x1", cx); cursor.setAttribute("x2", cx); cursor.setAttribute("visibility", "visible");
    dotF.setAttribute("cx", cx); dotF.setAttribute("cy", yF(d.p10_pfu[i])); dotF.setAttribute("visibility", "visible");
    if (pv[i] != null) { dotP.setAttribute("cx", cx); dotP.setAttribute("cy", yP(pv[i])); dotP.setAttribute("visibility", "visible"); }
    else dotP.setAttribute("visibility", "hidden");
    if (fromUser) {
      tip.hidden = false;
      tip.innerHTML = `<b>${fmtTime(d.time[i])}</b><span>Protons ${fmtFlux(d.p10_pfu[i])}</span><span>${
        pv[i] == null ? "Storm under way" : "Storm chance " + fmtPct(pv[i])}</span>`;
      const left = (cx / W) * host.clientWidth;
      tip.style.left = Math.min(host.clientWidth - 170, Math.max(0, left + 12)) + "px";
    }
  }
  function hide() {
    [cursor, dotF, dotP].forEach((e) => e.setAttribute("visibility", "hidden"));
    tip.hidden = true;
  }
  const idx = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    return Math.round(((px - L) / (W - L - R)) * (n - 1));
  };
  hit.addEventListener("pointermove", (e) => show(idx(e)));
  hit.addEventListener("pointerleave", hide);
  return { show: (i) => show(i, false), hide };
}

function sup(e) {
  const m = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴" };
  return String(e).split("").map((c) => m[c]).join("");
}
