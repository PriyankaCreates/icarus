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
  const b = $("#alert");
  b.hidden = lv === 0 && !replayWhen;
  b.querySelector("b").textContent = L.word;
  b.querySelector("span").textContent = replayWhen
    ? `Replay, ${replayWhen}`
    : lv === 3 ? "Protons above 10 MeV are over NOAA's storm level now." : `${pct} chance a proton storm starts within 24 hours.`;
  $("#nav-level").textContent = L.word;
}

function renderToday(latest) {
  const storm = latest.storm_in_progress;
  const f24 = latest.forecasts["24"];
  const lv = levelOf(f24.probability, f24.threshold, storm);
  $$("[data-issued]").forEach((e) => (e.textContent = fmtIssued(latest.issued_utc)));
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

async function main() {
  let scene = null;
  const dataP = Promise.all([get("data/latest.json"), get("data/recent.json"), get("data/replay_2017.json"), get("data/results.json")]);
  if (webglAvailable()) {
    try { scene = await createScene($("#sky")); } catch (e) { console.warn("3D view unavailable:", e); }
  }
  document.body.classList.add(scene ? "has-3d" : "no-webgl");
  document.body.classList.remove("loading");

  const [latest, recent, rep, res] = await dataP.catch((e) => {
    $("#big-caption").textContent = "Today's forecast could not be loaded just now.";
    throw e;
  });
  const today = renderToday(latest);
  scene?.set(today);
  renderResults(res);
  get("data/track.json").then(renderTrack).catch(() => { $("#track-note").textContent = "The track record could not be loaded just now."; });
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
