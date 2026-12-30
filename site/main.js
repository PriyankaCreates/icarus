import { createScene, webglAvailable } from "./scene.js";
import { chart, fmtPct } from "./charts.js";

const $ = (s) => document.querySelector(s);
const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(p); return r.json(); });

const LEVELS = {
  quiet: { word: "Quiet", note: "below half the warning level" },
  elevated: { word: "Elevated", note: "at least half the warning level" },
  warning: { word: "Warning", note: "at or above the warning level" },
  storm: { word: "Storm under way", note: ">10 MeV protons are above 10 pfu now" },
};

function level(f, storm) {
  if (storm) return "storm";
  if (f.probability >= f.threshold) return "warning";
  if (f.probability >= 0.5 * f.threshold) return "elevated";
  return "quiet";
}

function fmtIssued(iso) {
  const d = new Date(iso);
  const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  const time = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
  return `${day}, ${time} UTC`;
}

function flareLabel(c) { return c && c !== "n/a" ? c : "none recorded"; }

function renderToday(latest) {
  const storm = latest.storm_in_progress;
  const f24 = latest.forecasts["24"];
  const lv = level(f24, storm);
  $("#issued").textContent = fmtIssued(latest.issued_utc);
  $("#issued").dateTime = latest.issued_utc;
  $("#big").textContent = storm ? "Now" : fmtPct(f24.probability);
  $("#big-caption").textContent = storm
    ? "A proton storm is under way, so the start-of-storm forecast is paused."
    : "chance that a solar proton storm starts in the next 24 hours";
  const st = $("#status");
  st.dataset.level = lv;
  st.querySelector("b").textContent = LEVELS[lv].word;
  st.querySelector("span").textContent = LEVELS[lv].note;

  const rows = ["6", "12", "24"].map((h) => {
    const f = latest.forecasts[h];
    const max = Math.max(f.threshold * 2, f.probability * 1.15, 0.05);
    const w = Math.min(100, (100 * f.probability) / max), tx = (100 * f.threshold) / max;
    return `<li data-level="${level(f, storm)}">
      <span class="h">${h} h</span>
      <span class="gauge" aria-hidden="true"><i style="width:${w.toFixed(1)}%"></i><u style="left:${tx.toFixed(1)}%"></u></span>
      <span class="p">${storm ? "paused" : fmtPct(f.probability)}</span></li>`;
  });
  $("#horizons").innerHTML = rows.join("");
  $("#warn-note").textContent =
    `The tick on each bar is the warning level (${fmtPct(latest.forecasts["6"].threshold)}, ${fmtPct(latest.forecasts["12"].threshold)} and ${fmtPct(f24.threshold)}). A typical quiet hour sits near ${fmtPct(f24.climatology)} for 24 hours.`;
  $("#p10").textContent = latest.p10_now_pfu < 1 ? latest.p10_now_pfu.toFixed(2) : latest.p10_now_pfu.toFixed(1);
  $("#flare").textContent = flareLabel(latest.max_flare_24h);
  return { risk: storm ? 2 : f24.probability / f24.threshold, storm, flare: flareActivity(latest.max_flare_24h) };
}

function flareActivity(c) {
  if (!c || c === "n/a") return 0;
  return { A: 0, B: 0.05, C: 0.2, M: 0.55, X: 1 }[c[0]] ?? 0;
}

function renderResults(r) {
  const c = r.cycles_6h, t = r.test_2012_2025_6h;
  $("#res-cycles").innerHTML = `<b>${c.warned}</b> of ${c.storms}`;
  $("#res-cycles-note").textContent = `storms warned 6 hours ahead, with each solar cycle held out in turn. A simple rising-flux rule warned ${c.rule_warned}.`;
  $("#res-test").innerHTML = `<b>${t.warned}</b> of ${t.storms}`;
  $("#res-test-note").textContent = `storms warned when trained on 1986 to 2011 and tested on 2012 to 2025. The rule warned ${t.rule_warned}.`;
  $("#res-false").innerHTML = `<b>${t.false_per_year}</b> a year`;
  $("#res-false-note").textContent = `false alarms on the 2012 to 2025 test, against ${t.rule_false_per_year} for the rule. Warnings come a median ${t.median_lead_h} hours before onset.`;
}

function replayControls(rep, scene, todayState) {
  const n = rep.time.length;
  const host = $("#replay-chart");
  let ch = chart(host, rep, { probKey: "prob6", threshold: rep.threshold6, onsets: rep.onsets, height: 260 });
  const slider = $("#replay-slider"), btn = $("#replay-play"), out = $("#replay-readout");
  slider.max = n - 1;
  const start = rep.time.findIndex((t) => t >= "2017-09-10T06:00Z");
  slider.value = start;
  let playing = false, raf = 0, last = 0, active = false;

  function at(i) {
    const p = rep.prob6[i], storm = !!rep.storm_in_progress[i];
    ch.show(i);
    const d = new Date(rep.time[i]);
    const when = d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";
    out.innerHTML = storm
      ? `<time>${when}</time><span>Storm under way, protons at ${rep.p10_pfu[i].toFixed(0)} pfu</span>`
      : `<time>${when}</time><span>6-hour storm chance <b>${fmtPct(p)}</b>${p >= rep.threshold6 ? ", warning on" : ""}</span>`;
    if (active) scene?.set({ risk: storm ? 2 : p / rep.threshold6, storm, flare: Math.min(1, Math.max(0, (Math.log10(rep.xray_wm2[i]) + 6) / 2)) });
  }
  function setActive(on) {
    active = on;
    document.body.classList.toggle("replaying", on);
    if (!on) { scene?.set(todayState); ch.hide(); }
  }
  slider.addEventListener("input", () => { setActive(true); at(+slider.value); });
  btn.addEventListener("click", () => {
    playing = !playing;
    btn.textContent = playing ? "Pause" : "Play";
    btn.setAttribute("aria-pressed", playing);
    if (playing) {
      setActive(true);
      if (+slider.value >= n - 1) slider.value = 0;
      last = performance.now();
      const step = (now) => {
        if (!playing) return;
        if (now - last > 70) { slider.value = Math.min(n - 1, +slider.value + 1); at(+slider.value); last = now; }
        if (+slider.value >= n - 1) { playing = false; btn.textContent = "Play"; return; }
        raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    } else cancelAnimationFrame(raf);
  });
  $("#replay-exit").addEventListener("click", () => { playing = false; btn.textContent = "Play"; setActive(false); });
  window.addEventListener("resize", () => {
    ch = chart(host, rep, { probKey: "prob6", threshold: rep.threshold6, onsets: rep.onsets, height: 260 });
    if (active) at(+slider.value);
  });
  // the scene follows the replay only while the replay section is on screen
  new IntersectionObserver(([e]) => { if (!e.isIntersecting && active && !playing) setActive(false); }, { threshold: 0.05 })
    .observe($("#replay"));
}

async function main() {
  let scene = null;
  if (webglAvailable()) {
    try { scene = createScene($("#sky"), { sun: $("#label-sun"), earth: $("#label-earth") }); }
    catch (e) { console.warn("3D view unavailable:", e); }
  }
  if (!scene) document.body.classList.add("no-webgl");
  const onScroll = () => document.body.classList.toggle("scrolled", window.scrollY > window.innerHeight * 0.45);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  const [latest, recent, rep, res] = await Promise.all([
    get("data/latest.json"), get("data/recent.json"), get("data/replay_2017.json"), get("data/results.json"),
  ]).catch((e) => { $("#big-caption").textContent = "The forecast could not be loaded just now."; throw e; });

  const today = renderToday(latest);
  scene?.set(today);
  renderResults(res);
  const thr = latest.forecasts["24"].threshold;
  const draw = () => chart($("#week-chart"), recent, { probKey: "prob24", threshold: thr, height: 280 });
  draw();
  window.addEventListener("resize", draw);
  replayControls(rep, scene, today);
  document.body.classList.add("ready");
}

main();
