// "Run today's radar": the short path on the Roll-Up Radar page.
// A few sensible defaults up front, the rest folded away. The scan, the lookups and the
// score are code and need no model; only the optional summary paragraph uses one.
// After a run, the page says plainly what the names were (LIVE, SAMPLE DATA, a REPLAY,
// a local file or nothing) and lists every gap. Nothing here hides a missing source.

import { h, api, show, clear, routeLink, details, DASH } from "/static/core.js";
import { renderRun } from "/static/report.js";

const SAMPLE_FILE = "nrd-2026-12-17-sample";
const SUMMARY = [
  ["auto", "auto: your local Ollama if it is running, else a placeholder (mock)"],
  ["ollama", "ollama: your local model (fails if Ollama is not running)"],
  ["mock", "mock: placeholder summary, no model at all (a dry run of the summary only)"],
];

function stepOutputs(rec) {
  const out = {};
  for (const s of rec?.result?.steps || []) out[s.name] = s;
  return out;
}

/** What the names in this run were. Returns [tone, label, text]. */
export function dataKind(feed) {
  const f = feed || {};
  const src = f.source;
  const day = show(f.feed_date);
  if (src === "nrd_feed") {
    return f.status === "ok"
      ? ["good", "LIVE", `Live WhoisDS list for ${day}${f.cached ? " (already kept in the archive, not downloaded again)" : ""}.`]
      : ["warn", "LIVE, DEGRADED", `Live WhoisDS list for ${day}, but: ${show(f.note)}`];
  }
  if (src === "replay") return ["warn", "REPLAY", `A replay of the list dated ${day}. Not a live capture.`];
  if (src === "fixture") {
    if (String(f.source_url || "").includes(SAMPLE_FILE)) {
      return ["warn", "SAMPLE DATA", `The bundled sample list of ${day} (about 200 names). Not live: use it to see how a run looks.`];
    }
    return f.status === "ok"
      ? ["warn", "LOCAL FILE", `Names from a local file dated ${day} (${show(f.source_url)}). Not the live feed.`]
      : ["bad", "STAND-IN FILE", `The live feed failed and a local file dated ${day} was used instead. Not today's names.`];
  }
  if (src === "input") return ["warn", "YOUR NAMES", `Names you supplied, dated ${day}. Not the live feed.`];
  return ["bad", "NO NAMES", `No names were loaded. ${show(f.note)}`];
}

/** Every gap in a radar run, in plain words. */
export function gaps(rec) {
  const steps = stepOutputs(rec);
  const out = [];
  const feed = steps.feed?.output;
  if (feed && /LIVE FEED FAILED/.test(String(feed.note || ""))) out.push(String(feed.note));
  for (const [name, s] of Object.entries(steps)) {
    if (s.status && s.status !== "ok" && !(name === "feed" && out.length)) {
      out.push(`step "${name}" is ${s.status}${s.note ? ": " + s.note : ""}`);
    }
  }
  for (const name of ["evidence", "filings"]) {
    const down = steps[name]?.output?.sources_down;
    if (down && typeof down === "object") {
      for (const [k, v] of Object.entries(down)) out.push(`SOURCE DOWN: ${k}: ${show(v)}`);
    }
  }
  const ev = steps.evidence?.output;
  if (ev && ev.offline) out.push("Offline: no live lookups (RDAP, website, certificates, SEC Form D). Every check says \"not checked\" and scores 0 points.");
  if (ev && ev.switched_off && typeof ev.switched_off === "object") {
    for (const [k, v] of Object.entries(ev.switched_off)) out.push(`Switched off: ${k}: ${show(v)}`);
  }
  const fi = steps.filings?.output;
  if (fi && fi.ran === false && fi.note) out.push(`Filing-first Form D search: ${fi.note}`);
  return [...new Set(out)];
}

/** The data-status box shown above the report of a radar run. */
export function dataStatus(env) {
  const rec = env.data;
  const box = h("section", { class: "radar-status" });
  if (!rec) return box;
  const steps = stepOutputs(rec);
  const feed = steps.feed?.output;
  const radar = steps.radar?.output || {};
  const [tone, label, text] = dataKind(feed);
  box.append(h("div", { class: `banner banner-${tone}`, role: "status" }, h("strong", { text: label }), " ", text));
  const live = feed?.source === "nrd_feed";
  box.append(h("p", null,
    `Feed day ${show(feed?.feed_date)}: ${show(radar.scanned)} names scanned, ${show(radar.flagged)} flagged, `,
    `${show(rec.signals_stored)} signal(s) stored. Run status: `, h("strong", { text: String(rec.status || DASH).toUpperCase() }), "."));
  const g = gaps(rec);
  box.append(g.length
    ? h("div", { class: "notice notice-warn" }, h("strong", { text: `Gaps in this run (${g.length})` }),
      h("ul", null, g.map((x) => h("li", { text: x }))),
      h("p", { class: "help", text: "A gap is never filled in: an unchecked source scores 0 points and says \"not checked\"." }))
    : h("p", { class: "muted", text: live ? "No gaps: the feed was read and every required source answered." : "No source gaps were reported." }));
  if (rec.dry_run || rec.provider === "mock") {
    box.append(h("p", { class: "help", text: "Summary: placeholder text from the mock provider. The scan, the checks and the scores are code and are unaffected; only the summary paragraph is mocked." }));
  }
  return box;
}

/** The panel. opts: {method, installed, onDone}. */
export function runPanel(opts) {
  const method = opts.method || "pe-rollup-radar";
  const ack = h("input", { type: "checkbox", id: "rr-ack" });
  const ackErr = h("p", { class: "field-error", role: "alert" });
  const runLive = h("button", { type: "submit", class: "btn btn-primary", text: "Run today's radar (live)" });
  const runSample = h("button", { type: "button", class: "btn", text: "Try the bundled sample (offline)" });
  const status = h("p", { class: "muted", role: "status" });
  const result = h("div", { class: "result", "aria-live": "polite" });

  // -- advanced, folded away --------------------------------------------------------
  const feedDate = h("input", { type: "date", id: "rr-date" });
  const checkLimit = h("input", { type: "number", id: "rr-limit", min: "0", max: "200", step: "1", placeholder: "25", inputmode: "numeric" });
  const minScore = h("input", { type: "number", id: "rr-min", min: "1", max: "10", step: "1", placeholder: "1", inputmode: "numeric" });
  const filingFirst = h("select", { id: "rr-ff" }, ["auto", "on", "off"].map((v) => h("option", { value: v, text: v })));
  const summary = h("select", { id: "rr-provider" }, SUMMARY.map(([v, t]) => h("option", { value: v, text: t })));
  const advanced = details("Advanced options",
    h("div", { class: "fields" },
      h("div", { class: "field" }, h("label", { for: "rr-date", text: "Feed day" }), feedDate,
        h("p", { class: "help", text: "Leave empty for the latest day (yesterday, UTC). The free list keeps only a few days." })),
      h("div", { class: "field" }, h("label", { for: "rr-limit", text: "Live lookups per run" }), checkLimit,
        h("p", { class: "help", text: "Most flagged names to check against RDAP, the site, certificates and SEC (default 25; 0 = none)." })),
      h("div", { class: "field" }, h("label", { for: "rr-min", text: "Minimum score to store" }), minScore,
        h("p", { class: "help", text: "1-10, default 1 (store everything flagged)." })),
      h("div", { class: "field" }, h("label", { for: "rr-ff", text: "Filing-first Form D search" }), filingFirst,
        h("p", { class: "help", text: "auto: on for live runs when GETEM_CONTACT is set. It searches recent SEC Form D filings by trade words." })),
      h("div", { class: "field" }, h("label", { for: "rr-provider", text: "Summary writer (optional)" }), summary,
        h("p", { class: "help", text: "Only the short summary paragraph uses a model. The scan and the score never do. Cloud providers are a command-line choice." }))),
    h("p", null, "Every input, as a full form: ", routeLink(`/methods/${encodeURIComponent(method)}`, "the radar's method page"), "."));

  function intOr(el) {
    const v = el.value.trim();
    if (v === "") return undefined;
    const n = Number(v);
    return Number.isInteger(n) ? n : NaN;
  }

  async function go(sample) {
    clear(result);
    ackErr.textContent = "";
    if (!ack.checked) {
      ackErr.textContent = "Tick the box first: the radar is research, not investment advice.";
      ack.focus();
      return;
    }
    let input;
    if (sample) {
      const ex = await api(`/api/example/${encodeURIComponent(method)}`);
      if (!ex.env.ok || !ex.env.data) { status.textContent = "Could not load the bundled sample."; return; }
      input = { ...ex.env.data, acknowledge_not_advice: true };
    } else {
      input = { acknowledge_not_advice: true, source: "feed", filing_first: filingFirst.value };
      if (feedDate.value) input.feed_date = feedDate.value;
      for (const [key, el, lo, hi] of [["check_limit", checkLimit, 0, 200], ["min_score", minScore, 1, 10]]) {
        const n = intOr(el);
        if (Number.isNaN(n) || (n !== undefined && (n < lo || n > hi))) {
          status.textContent = `Fix "${el.id === "rr-limit" ? "Live lookups per run" : "Minimum score"}": a whole number ${lo}-${hi}.`;
          return;
        }
        if (n !== undefined) input[key] = n;
      }
    }
    runLive.disabled = runSample.disabled = true;
    status.textContent = sample ? "Scanning the bundled sample…" : "Fetching the live list and checking the flagged names… this can take a minute.";
    const provider = summary.value;
    const r = await api("/api/run", { method: "POST", body: { method, input, offline: !!sample, dry_run: false, provider } });
    runLive.disabled = runSample.disabled = false;
    status.textContent = r.env.data ? `Done: ${r.env.status}.` : "The run did not start.";
    result.append(h("h2", { text: "Result" }), dataStatus(r.env), renderRun(r.env));
    result.scrollIntoView({ behavior: "smooth", block: "start" });
    if (opts.onDone) opts.onDone(r.env);
  }

  const form = h("form", { class: "run-form", novalidate: true },
    h("h2", { text: "Run today's radar" }),
    h("p", { text: "Reads yesterday's list of newly registered .com names, flags trade + group/partners/holdings/brands names, checks the flagged ones against public records (RDAP, the website, certificates, SEC Form D) and scores each 1-10 in code. No model is needed for any of that." }),
    h("div", { class: "field field-bool" }, h("div", { class: "check" }, ack,
      h("label", { for: "rr-ack", text: " I understand this is research, not investment or trading advice." })), ackErr),
    h("div", { class: "actions" }, runLive, runSample, status),
    h("p", { class: "help" }, "This is one run for one day. The daily job, which also catches up missed days and keeps a gap ledger, is ",
      h("code", { text: "getem watch pe-rollup-radar" }), " on a schedule: see docs/DAILY_RUN.md. Set ",
      h("code", { text: "GETEM_CONTACT" }), " before a live run, or the SEC Form D checks are skipped."),
    advanced);
  form.addEventListener("submit", (e) => { e.preventDefault(); go(false); });
  runSample.addEventListener("click", () => go(true));
  if (opts.installed === false) runLive.disabled = runSample.disabled = true;
  return h("div", null, form, result);
}
