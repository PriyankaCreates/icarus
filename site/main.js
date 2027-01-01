import { createScene, webglAvailable } from "./scene.js";
import { chart, fmtPct } from "./charts.js";

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(p); return r.json(); });

// Three alert levels from the model's own warning level (the threshold that
// balanced warnings and false alarms on the training years), plus a storm that
// is already under way.
export const LEVELS = [
  { key: "calm", word: "Calm", line: "No proton storm expected" },
  { key: "possible", word: "Storm possible", line: "A proton storm is possible" },
  { key: "warning", word: "Storm warning", line: "A proton storm is likely to start soon" },
  { key: "storm", word: "Storm under way", line: "A proton storm is under way" },
];
export function levelOf(p, thr, storm) {
  if (storm) return 3;
  if (p >= thr) return 2;
  if (p >= 0.5 * thr) return 1;
  return 0;
}

const fmtIssued = (iso) => {
  const d = new Date(iso);
  const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const time = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
  return `${day}, ${time} UTC`;
};
const flareActivity = (c) => (!c || c === "n/a" ? 0 : ({ A: 0, B: 0.05, C: 0.2, M: 0.55, X: 1 }[c[0]] ?? 0));

function paintLevel(lv, pct, replayWhen) {
  const L = LEVELS[lv];
  document.body.dataset.level = L.key;
  $("#nav-level").textContent = L.word;
  const b = $("#alert");
  if (!b) return;
  b.hidden = lv === 0 && !replayWhen;
  b.querySelector("b").textContent = L.word;
  b.querySelector("span").textContent = replayWhen
    ? `Replay, ${replayWhen}`
    : lv === 3 ? "Protons above 10 MeV are over NOAA's storm level now." : `${pct} chance a proton storm starts within 24 hours.`;
}

function renderToday(latest) {
  const storm = latest.storm_in_progress;
  const f24 = latest.forecasts["24"];
  const lv = levelOf(f24.probability, f24.threshold, storm);
  $$("[data-issued]").forEach((e) => (e.textContent = fmtIssued(latest.issued_utc)));
  const nd = $("#nav-date");
  if (nd) {
    nd.dateTime = latest.issued_utc;
    nd.textContent = "\u00b7 " + new Date(latest.issued_utc.replace("Z", ":00Z")).toLocaleDateString("en-GB",
      { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  }
  $("#big").textContent = storm ? "Now" : fmtPct(f24.probability);
  $("#big-caption").textContent = storm
    ? "A proton storm is under way, so the forecast of a new one starting is paused."
    : "chance that a solar proton storm starts in the next 24 hours.";
  $("#level-word").textContent = LEVELS[lv].word;
  $("#level-line").textContent = LEVELS[lv].line + ".";
  $("#hero-level").textContent = LEVELS[lv].word;
  $("#hero-pct").textContent = storm ? "under way" : fmtPct(f24.probability);
  $("#horizons").innerHTML = ["6", "12", "24"].map((h) => {
    const f = latest.forecasts[h];
    const l = levelOf(f.probability, f.threshold, storm);
    const max = Math.max(f.threshold * 2, f.probability * 1.15, 0.05);
    const w = Math.min(100, (100 * f.probability) / max), tx = (100 * f.threshold) / max, hx = tx / 2;
    return `<li data-level="${LEVELS[l].key}"><span class="h">Next ${h} h</span>
      <span class="gauge" aria-hidden="true"><i style="width:${w.toFixed(1)}%"></i><u style="left:${hx.toFixed(1)}%"></u><u class="w" style="left:${tx.toFixed(1)}%"></u></span>
      <span class="p">${storm ? "paused" : fmtPct(f.probability)}</span></li>`;
  }).join("");
  $("#thresholds").textContent =
    `${fmtPct(0.5 * f24.threshold)} and ${fmtPct(f24.threshold)}`;
  $("#p10").textContent = latest.p10_now_pfu < 1 ? latest.p10_now_pfu.toFixed(2) : latest.p10_now_pfu.toFixed(1);
  $("#flare").textContent = latest.max_flare_24h && latest.max_flare_24h !== "n/a" ? latest.max_flare_24h : "none";
  paintLevel(lv, fmtPct(f24.probability));
  return { level: lv, risk: storm ? 2 : f24.probability / f24.threshold, flare: flareActivity(latest.max_flare_24h), pct: fmtPct(f24.probability) };
}

function renderResults(r) {
  const c = r.cycles_6h, t = r.test_2012_2025_6h;
  $("#res-cycles").textContent = `${c.warned} of ${c.storms}`;
  $("#res-cycles-note").textContent = `storms warned six hours ahead, each solar cycle held out in turn. A simple rule on rising proton flux warned ${c.rule_warned}.`;
  $("#res-test").textContent = `${t.warned} of ${t.storms}`;
  $("#res-test-note").textContent = `storms warned when trained on 1986 to 2011 and tested on 2012 to 2025. The rule warned ${t.rule_warned}.`;
  $("#res-false").textContent = `${t.false_per_year}`;
  $("#res-false-note").textContent = `false alarms a year on that test, against ${t.rule_false_per_year} for the rule. The median warning came ${t.median_lead_h} hours before onset.`;
}

const OUTCOMES = [["hit", "Hits"], ["miss", "Misses"], ["false alarm", "False alarms"], ["all clear", "All clear"], ["pending", "Waiting"]];

function renderTrack(tr) {
  const H = ["6", "12", "24"];
  const tally = $("#track-tally");
  tally.innerHTML = `<span class="hd">Window</span>${OUTCOMES.map(([, w]) => `<span class="hd">${w}</span>`).join("")}` +
    H.map((h) => `<span class="h">${h} h</span>` + OUTCOMES.map(([k]) => {
      const n = tr.totals[h][k] || 0;
      return `<span class="n${n ? "" : " zero"}">${n}</span>`;
    }).join("")).join("");
  const day = (s) => new Date(s).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";
  const rows = tr.forecasts.slice().reverse().slice(0, 30);
  const word = (o) => (o === "pending" ? "waiting" : o === "storm in progress" ? "storm on" : o);
  $("#track-ledger").innerHTML = rows.length
    ? `<li class="head"><span>Issued</span><span class="p">24 h</span>${H.map((h) => `<span>${h} h window</span>`).join("")}</li>` +
      rows.map((f) => `<li><time datetime="${f.issued_utc}">${day(f.issued_utc)}</time><span class="p">${fmtPct(f.p24)}</span>${
        H.map((h) => `<span class="o" data-o="${f["outcome" + h]}"><b>${h} h</b>${word(f["outcome" + h])}${f["warned" + h] ? " (warned)" : ""}</span>`).join("")}</li>`).join("")
    : `<li><span class="empty">No live forecasts yet.</span></li>`;
  const storms = tr.storms.length;
  const scored = H.reduce((a, h) => a + OUTCOMES.slice(0, 4).reduce((b, [k]) => b + (tr.totals[h][k] || 0), 0), 0);
  $("#track-note").innerHTML = `Live since ${day(tr.since)}. ${storms ? `${storms} storm${storms > 1 ? "s" : ""} seen in NOAA's live feed so far.` : "No storm has started since then."} ` +
    (scored ? "" : "The first outcomes appear once the first windows close. ") +
    `Checked against NOAA data up to ${day(tr.checked_through_utc)}. A forecast issued while a storm is under way is not scored.`;
}

function replay(rep, scene, today) {
  const n = rep.time.length;
  const host = $("#replay-chart");
  const draw = () => chart(host, rep, { probKey: "prob24", threshold: rep.threshold24, onsets: rep.onsets, height: 250 });
  let ch = draw();
  const slider = $("#replay-slider"), btn = $("#replay-play"), out = $("#replay-readout");
  slider.max = n - 1;
  slider.value = rep.time.findIndex((t) => t >= "2017-09-10T06:00Z");
  let playing = false, raf = 0, last = 0, active = false;
  const when = (i) => new Date(rep.time[i]).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";

  function at(i) {
    const p = rep.prob24[i], storm = !!rep.storm_in_progress[i];
    const lv = levelOf(p ?? 0, rep.threshold24, storm);
    ch.show(i);
    out.innerHTML = `<time>${when(i)}</time><b data-level="${LEVELS[lv].key}">${LEVELS[lv].word}</b><span>${
      storm ? `protons at ${rep.p10_pfu[i].toFixed(0)} pfu` : `${fmtPct(p)} chance within 24 h`}</span>`;
    if (active) {
      const flare = Math.min(1, Math.max(0, (Math.log10(rep.xray_wm2[i]) + 6) / 2));
      scene?.set({ level: lv, risk: storm ? 2 : p / rep.threshold24, flare });
      paintLevel(lv, fmtPct(p), when(i));
    }
  }
  function setActive(on) {
    active = on;
    document.body.classList.toggle("replaying", on);
    if (!on) { scene?.set(today); paintLevel(today.level, today.pct); ch.hide(); out.innerHTML = ""; }
  }
  slider.addEventListener("input", () => { setActive(true); at(+slider.value); });
  btn.addEventListener("click", () => {
    playing = !playing;
    btn.textContent = playing ? "Pause" : "Play the week";
    btn.setAttribute("aria-pressed", playing);
    if (!playing) return cancelAnimationFrame(raf);
    setActive(true);
    if (+slider.value >= n - 1) slider.value = 0;
    last = performance.now();
    const step = (now) => {
      if (!playing) return;
      if (now - last > 80) { slider.value = Math.min(n - 1, +slider.value + 1); at(+slider.value); last = now; }
      if (+slider.value >= n - 1) { playing = false; btn.textContent = "Play the week"; return; }
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  });
  $("#alert-exit").addEventListener("click", () => { playing = false; btn.textContent = "Play the week"; setActive(false); });
  addEventListener("resize", () => { ch = draw(); if (active) at(+slider.value); });
  new IntersectionObserver(([e]) => { if (!e.isIntersecting && active && !playing) setActive(false); }, { threshold: 0 })
    .observe($("#replay"));
  // a live copy of the Sun-to-Earth scene beside the controls, drawn only while it is on screen
  const view = $("#replay-view");
  if (scene && view) {
    view.hidden = false;
    new IntersectionObserver(([e]) => scene.inset(view.querySelector("canvas"), e.isIntersecting), { threshold: 0 }).observe(view);
  }
}

function anchors() {
  return $$("[data-shot]").map((el) => {
    const r = el.getBoundingClientRect();
    return { y: r.top + scrollY + r.height / 2, shot: el.dataset.shot };
  });
}

// the big title shrinks into the corner as the page scrolls, and stays there as the logo
function flyingMark() {
  const h1 = $("h1"), mark = $(".mark");
  if (!h1 || !mark) return;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let g = null, raf = 0;
  const measure = () => {
    mark.style.transform = "none";
    const m = mark.getBoundingClientRect(), r = h1.getBoundingClientRect();
    g = { mLeft: m.left, mTop: m.top, hLeft: r.left, hDoc: r.top + scrollY,
      k: parseFloat(getComputedStyle(h1).fontSize) / parseFloat(getComputedStyle(mark).fontSize) };
    update();
  };
  const update = () => {
    raf = 0;
    if (!g) return;
    const end = Math.max(1, g.hDoc - g.mTop);
    const p = Math.min(1, Math.max(0, scrollY / end));
    if (reduced) { mark.style.opacity = p >= 1 ? 1 : 0; return; }
    const e = p * p * (3 - 2 * p);
    const natTop = g.hDoc - scrollY;
    const x = (g.hLeft - g.mLeft) * (1 - e), y = (natTop - g.mTop) * (1 - p);
    const k = g.k + (1 - g.k) * e;
    mark.style.transform = p >= 1 ? "none" : `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${k.toFixed(4)})`;
  };
  if (!reduced) document.body.classList.add("fly-mark");
  addEventListener("scroll", () => { if (!raf) raf = requestAnimationFrame(update); }, { passive: true });
  addEventListener("resize", measure);
  measure();
  if (document.fonts) document.fonts.ready.then(measure);
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function renderCalendar(cal, track) {
  const day = (s) => s.slice(0, 10);
  const hm = (s) => s.slice(11, 16) + " UTC";
  const map = new Map();  // date -> { cls, text }
  for (const f of cal.false_alarms) {
    if (!map.has(day(f))) map.set(day(f), { cls: "false", text: `false alarm: warned from ${hm(f)}, no storm followed` });
  }
  for (const s of cal.storms) {
    map.set(day(s.onset), s.warned
      ? { cls: "hit", text: `storm began ${hm(s.onset)}, warned ${s.lead_h} h ahead` }
      : { cls: "miss", text: `storm began ${hm(s.onset)}, not warned` });
  }
  const liveFrom = track && track.since ? day(track.since) : null;
  const words = { "hit": "storm came, warned", "miss": "storm came, not warned", "false alarm": "warned, no storm came",
    "all clear": "no warning, no storm", "pending": "waiting for the 6-hour window to close", "storm in progress": "storm already under way" };
  const liveCls = { "hit": "hit live", "miss": "miss live", "false alarm": "false live", "pending": "pending" };
  for (const f of (track && track.forecasts) || []) {
    const o = f.outcome6;
    map.set(day(f.issued_utc), { cls: liveCls[o] || "live", text: `live forecast, ${(100 * f.p6).toFixed(1)}% within 6 h: ${words[o] || o}` });
  }
  const years = [];
  for (let y = +cal.from.slice(0, 4); y <= +cal.to.slice(0, 4); y++) years.push(y);
  if (liveFrom && !years.includes(+liveFrom.slice(0, 4))) years.push(+liveFrom.slice(0, 4));
  const inData = (d) => (d >= cal.from && d <= cal.to) || map.has(d);
  const fmt = (d) => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const yearsEl = $("#cal-years"), grid = $("#cal-grid"), key = $("#cal-key"), detail = $("#cal-detail");

  function show(y) {
    yearsEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", +b.dataset.y === y));
    let html = "";
    const n = { hit: 0, miss: 0, false: 0 };
    for (let m = 0; m < 12; m++) {
      const first = new Date(Date.UTC(y, m, 1)), days = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
      let cells = "";
      for (let i = 0; i < (first.getUTCDay() + 6) % 7; i++) cells += '<i class="pad"></i>';
      for (let d = 1; d <= days; d++) {
        const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const v = map.get(ds);
        if (v) { const c = v.cls.split(" ")[0]; if (c in n) n[c]++; }
        const cls = v ? v.cls : inData(ds) ? "" : "none";
        const label = `${fmt(ds)}: ${v ? v.text : inData(ds) ? "no warning, no storm" : "no forecast for this day"}`;
        cells += `<i class="${cls}" data-d="${ds}" tabindex="0" title="${label}" aria-label="${label}"></i>`;
      }
      html += `<div class="cal-month"><h3>${MONTHS[m]}</h3><div class="cal-days">${cells}</div></div>`;
    }
    grid.innerHTML = html;
    const storms = n.hit + n.miss;
    key.innerHTML = `<span><i class="hit"></i>storm warned <b>${n.hit}</b></span>` +
      `<span><i class="miss"></i>storm missed <b>${n.miss}</b></span>` +
      `<span><i class="false"></i>false alarm <b>${n.false}</b></span><span><i></i>quiet day</span>` +
      `<span>${storms ? `${n.hit} of ${storms} storms warned in ${y}` : `no storms in ${y}`}</span>`;
    detail.textContent = "Tap or hover over a day to see what happened.";
  }
  yearsEl.innerHTML = years.map((y) => `<button type="button" role="tab" data-y="${y}">${y}</button>`).join("");
  yearsEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) show(+b.dataset.y); });
  const pick = (e) => { const c = e.target.closest("i[data-d]"); if (c) detail.textContent = c.getAttribute("aria-label"); };
  grid.addEventListener("click", pick);
  grid.addEventListener("mouseover", pick);
  grid.addEventListener("focusin", pick);
  show(years.includes(2024) ? 2024 : years[years.length - 1]);
}

// ---------- the small menu on phones ----------
function menu() {
  const btn = $(".menu-btn"), nav = $("#menu");
  if (!btn || !nav) return;
  btn.addEventListener("click", () => {
    const open = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", open);
    document.body.classList.toggle("menu-open", open);
  });
  nav.addEventListener("click", (e) => {
    if (e.target.closest("a")) { btn.setAttribute("aria-expanded", "false"); document.body.classList.remove("menu-open"); }
  });
}

// ---------- NOAA's official alerts ----------
const NOAA = "https://services.swpc.noaa.gov/products/";
const KINDS = /^(ALERT|WARNING|WATCH|SUMMARY|CONTINUED ALERT|EXTENDED WARNING|CANCEL WARNING|CANCEL WATCH|CANCEL SUMMARY)\s*:\s*(.*)$/i;

function parseAlert(a) {
  const lines = String(a.message || "").split(/\r?\n/).map((l) => l.trim());
  let kind = "", title = "";
  for (const l of lines) { const m = l.match(KINDS); if (m) { kind = m[1].toUpperCase(); title = m[2]; break; } }
  const t = String(a.issue_datetime || "").replace(" ", "T").slice(0, 16) + "Z";
  return { id: a.product_id || "", t, kind: kind || "MESSAGE", title: title || lines.find((l) => l) || "", text: lines.join("\n") };
}

function withTimeout(p, ms) {
  return Promise.race([p, new Promise((_, bad) => setTimeout(() => bad(new Error("timeout")), ms))]);
}

async function loadNoaa() {
  const list = $("#noaa-alerts"), scalesEl = $("#noaa-scales"), asof = $("#noaa-asof");
  let alerts = null, scales = null, source = "", fetched = "";
  try {
    const [a, s] = await withTimeout(Promise.all([
      fetch(NOAA + "alerts.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("alerts"); return r.json(); }),
      fetch(NOAA + "noaa-scales.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("scales"); return r.json(); }),
    ]), 8000);
    alerts = a; scales = s; source = "live from NOAA"; fetched = new Date().toISOString().slice(0, 16) + "Z";
  } catch (e) {
    try {
      const saved = await get("data/noaa.json");
      alerts = saved.alerts; scales = saved.scales; source = "from the copy saved by this site's daily run"; fetched = saved.fetched_utc;
    } catch (e2) { /* both unreachable */ }
  }
  if (!alerts) {
    list.innerHTML = `<li class="empty">NOAA's alerts could not be reached just now. They are always at <a href="https://www.swpc.noaa.gov/">swpc.noaa.gov</a>.</li>`;
    return;
  }
  const when = (t) => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";
  if (scales && scales["0"]) {
    const now = scales["0"];
    const names = { R: "Radio blackouts", S: "Solar radiation storms", G: "Geomagnetic storms" };
    scalesEl.innerHTML = ["R", "S", "G"].map((k) => {
      const v = now[k] || {}, n = String(v.Scale ?? "0").trim() || "0";
      return `<div class="scale${k === "S" ? " key" : ""}" data-on="${n !== "0" && n !== "null"}"><b>${k}${n === "null" ? "0" : n}</b><span>${names[k]}</span><small>${v.Text && v.Text !== "none" ? v.Text : "none"}</small></div>`;
    }).join("");
  }
  const parsed = alerts.map(parseAlert).filter((a) => a.t.length > 10).sort((x, y) => (x.t < y.t ? 1 : -1));
  const cutoff = Date.now() - 3 * 86400000;
  const recent = parsed.filter((a) => new Date(a.t).getTime() >= cutoff).slice(0, 12);
  const show = recent.length ? recent : parsed.slice(0, 6);
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  list.innerHTML = show.length ? show.map((a) => {
    const proton = /^(ALTPX|WARPX|WATPX|SUMPX|ALTPC|WARPC)/.test(a.id) || /proton/i.test(a.title);
    return `<li${proton ? ' class="proton"' : ""}><time datetime="${a.t}">${when(a.t)}</time><b>${esc(a.kind.toLowerCase())}</b>` +
      `<details><summary>${esc(a.title)}</summary><pre>${esc(a.text)}</pre></details></li>`;
  }).join("") : `<li class="empty">No alerts issued recently.</li>`;
  asof.textContent = `${recent.length ? "" : "No alerts in the last three days; the most recent are shown. "}Read ${source}, ${when(fetched)}.`;
}

// ---------- the pages other than the landing page ----------
async function subpage(page) {
  menu();
  get("data/latest.json").then((latest) => {
    const f24 = latest.forecasts["24"];
    const lv = levelOf(f24.probability, f24.threshold, latest.storm_in_progress);
    paintLevel(lv, fmtPct(f24.probability));
    const nd = $("#nav-date");
    if (nd) {
      nd.dateTime = latest.issued_utc;
      nd.textContent = "\u00b7 " + new Date(latest.issued_utc.replace("Z", ":00Z")).toLocaleDateString("en-GB",
        { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
    }
  }).catch(() => {});
  if (page === "record") {
    const trackP = get("data/track.json");
    trackP.then(renderTrack).catch(() => { $("#track-note").textContent = "The track record could not be loaded just now."; });
    Promise.all([get("data/calendar.json"), trackP.catch(() => null)]).then(([c, t]) => renderCalendar(c, t))
      .catch(() => { $("#cal-key").textContent = "The storm calendar could not be loaded just now."; });
  }
  if (page === "alerts") loadNoaa();
}

async function main() {
  const page = document.body.dataset.page || "home";
  if (page !== "home") return subpage(page);
  menu();
  let scene = null;
  const dataP = Promise.all([get("data/latest.json"), get("data/recent.json"), get("data/replay_2017.json"), get("data/results.json")]);
  if (webglAvailable()) {
    try { scene = await createScene($("#sky")); } catch (e) { console.warn("3D view unavailable:", e); }
  }
  document.body.classList.add(scene ? "has-3d" : "no-webgl");
  flyingMark();
  document.body.classList.remove("loading");

  const [latest, recent, rep, res] = await dataP.catch((e) => {
    $("#big-caption").textContent = "Today's forecast could not be loaded just now.";
    throw e;
  });
  const today = renderToday(latest);
  scene?.set(today);
  renderResults(res);

  const thr = latest.forecasts["24"].threshold;
  const drawWeek = () => chart($("#week-chart"), recent, { probKey: "prob24", threshold: thr, height: 260 });
  drawWeek();
  replay(rep, scene, today);

  const place = () => scene?.setAnchors(anchors());
  place();
  document.fonts?.ready.then(place);
  addEventListener("resize", () => { drawWeek(); place(); });
  addEventListener("load", place);
  const onScroll = () => document.body.classList.toggle("scrolled", scrollY > 40);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  document.body.classList.add("ready");
}

main();
