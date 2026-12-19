// Roll-Up Radar: the scored signal feed and the week-over-week trade trend.
// Scores and reasons are computed in code by the method; this page only shows them.

import { h, api, badge, notices, pageHead, routeLink, show, clear, table, when, empty, qs, pre, loading, extLink, safeUrl, DASH } from "/static/core.js";
import { gapsBlock } from "/static/radar-gaps.js";
import { runPanel } from "/static/radar-run.js";

const OUTCOMES = [["confirmed", "Confirmed"], ["false", "False alarm"], ["pending", "Reset to pending"]];

function scoreTone(n) {
  return typeof n !== "number" ? "plain" : n >= 8 ? "bad" : n >= 5 ? "warn" : "muted";
}

function evidenceItem(e) {
  const url = safeUrl(e.source_url);
  return h("li", null,
    h("strong", { text: show(e.fact) }), " from ", h("code", { text: show(e.source) }), ", ", when(e.retrieved_at), ". ",
    url ? extLink(url, "source") : h("span", { class: "muted", text: e.source_url ? show(e.source_url) : "no link" }),
    e.data && typeof e.data === "object" ? pre(e.data) : null);
}

export async function render(ctx) {
  const method = ctx.facet.options?.method || "pe-rollup-radar";
  const m = encodeURIComponent(method);
  ctx.root.append(pageHead("Roll-Up Radar",
    "Newly registered .com names that pair a local trade with group, partners, holdings, alliance or brands. A lead to check, not a fact, and not financial advice."));

  const csv = h("a", { class: "btn", download: "getem-signals.csv", text: "Download CSV" });
  ctx.root.append(h("div", { class: "actions" }, csv, routeLink(`/runs?method=${m}`, "Radar runs", "btn"),
    routeLink(`/methods/${m}`, "Full input form", "btn")));

  // asked from the list, so a build without the method is not an error anywhere
  const list = await api("/api/methods");
  const installed = (list.env.data || []).some((x) => x.slug === method);
  if (!installed) {
    ctx.root.append(h("p", { class: "notice notice-warn",
      text: `The ${method} method is not installed in this build yet. The feed below fills in once it is installed and has run.` }));
  }

  // the short "run today's radar" path (radar-run.js); the feed below reloads after a run
  ctx.root.append(runPanel({ method, installed, onDone: () => { loadSignals(); loadTrend(); } }));

  // -- filters -------------------------------------------------------------------
  const q = h("input", { type: "search", id: "r-q", placeholder: "Search names…", autocomplete: "off" });
  const trade = h("select", { id: "r-trade", "aria-label": "Trade" }, h("option", { value: "", text: "Any trade" }));
  const minScore = h("select", { id: "r-min", "aria-label": "Minimum score" }, h("option", { value: "", text: "Any score" }),
    [9, 8, 7, 6, 5, 4, 3, 2].map((n) => h("option", { value: String(n), text: `Score ${n}+` })));
  const outcome = h("select", { id: "r-outcome", "aria-label": "Outcome" }, h("option", { value: "", text: "Any outcome" }),
    ["pending", "confirmed", "false"].map((o) => h("option", { value: o, text: o })));
  const feed = h("div", { class: "feed", "aria-live": "polite" });
  const flash = h("div", { "aria-live": "polite" });
  const form = h("form", { class: "filters", role: "search" },
    h("label", { for: "r-q", class: "sr-only", text: "Search signals" }), q, trade, minScore, outcome,
    h("button", { type: "submit", class: "btn", text: "Apply" }));
  form.addEventListener("submit", (e) => { e.preventDefault(); loadSignals(); });
  for (const el of [trade, minScore, outcome]) el.addEventListener("change", () => loadSignals());

  const filters = () => ({ method, q: q.value.trim(), trade: trade.value, min_score: minScore.value, outcome: outcome.value });

  function row(s) {
    const outcomeCell = h("td", null, badge("status", s.outcome));
    const why = h("details", { class: "why" }, h("summary", { text: `Why ${show(s.score)}` }),
      (s.reasons || []).length
        ? table(["Factor", "Points", "Detail"], s.reasons, (r) => [show(r.factor),
          typeof r.points === "number" ? (r.points > 0 ? "+" : "") + r.points : show(r.points), show(r.detail)])
        : h("p", { class: "muted", text: "No reasons were recorded." }),
      h("h4", { text: "Evidence" }),
      (s.evidence || []).length ? h("ul", { class: "evidence" }, s.evidence.map(evidenceItem))
        : h("p", { class: "muted", text: "No evidence was recorded." }));
    const buttons = h("div", { class: "outcome-buttons" }, OUTCOMES.map(([value, label]) =>
      h("button", { type: "button", class: "btn btn-small", text: label, on: { click: async () => {
        const r = await api("/api/outcome", { method: "POST", body: { signal_id: s.signal_id, outcome: value } });
        clear(flash);
        if (r.env.ok) {
          clear(outcomeCell).append(badge("status", r.env.data?.outcome ?? value));
          flash.append(h("p", { class: "banner banner-good", role: "status", text: `Outcome for ${show(s.key)} recorded: ${value}.` }));
        } else {
          flash.append(h("p", { class: "banner banner-bad", role: "status", text: "The outcome was not recorded." }), notices(r.env));
        }
      } } })));
    return [
      h("td", null, h("span", { class: `score score-${scoreTone(s.score)}`, text: show(s.score) })),
      h("td", null, h("strong", null, routeLink(`/signals/${encodeURIComponent(s.signal_id)}`, show(s.key))),
        h("div", { class: "muted small", text: show(s.kind) }), why),
      show(s.trade), show(s.first_seen), show(s.last_seen), outcomeCell, h("td", null, buttons),
    ];
  }

  async function loadSignals() {
    csv.setAttribute("href", "/api/signals" + qs({ ...filters(), format: "csv", limit: 1000 }));
    clear(feed).append(loading());
    const { env } = await api("/api/signals" + qs({ ...filters(), limit: 200 }));
    clear(feed);
    const n = notices(env);
    if (n) feed.append(n);
    const rows = Array.isArray(env.data) ? env.data : [];
    if (!rows.length) {
      const filtered = q.value.trim() || trade.value || minScore.value || outcome.value;
      feed.append(empty(filtered ? "No signal matches these filters." : "No signals yet.",
        filtered || !installed ? null : h("p", { text: "Run today's radar above to fill this feed. The bundled sample works without a network." })));
      return;
    }
    feed.append(h("p", { class: "muted count", text: `${rows.length} signal(s), highest score first` }),
      table(["Score", "Signal", "Trade", "First seen", "Last seen", "Outcome", "Mark as"], rows, row, "rows signals"));
  }

  // -- trend ---------------------------------------------------------------------
  const trendBox = h("div", null, loading());
  async function loadTrend() {
    clear(trendBox);
    if (!installed) {
      trendBox.append(h("p", { class: "muted", text: "No trend yet." }));
      return;
    }
    const { env } = await api("/api/history" + qs({ method, weeks: 12, limit: 5 }));
    const n = notices(env);
    if (n) trendBox.append(n);
    const trend = env.data?.trade_trend || [];
    if (!trend.length) {
      trendBox.append(h("p", { class: "muted", text: "No weekly counts yet. They build up as the radar runs on different days." }));
    } else {
      const weeks = [...new Set(trend.map((t) => t.iso_week))].sort();
      const trades = [...new Set(trend.map((t) => t.trade))].sort();
      const by = new Map(trend.map((t) => [`${t.trade}|${t.iso_week}`, t.count]));
      const max = Math.max(1, ...trend.map((t) => (typeof t.count === "number" ? t.count : 0)));
      for (const t of trades) if (t) trade.append(h("option", { value: t, text: t }));
      const total = (t) => weeks.reduce((sum, w) => sum + (by.get(`${t}|${w}`) || 0), 0);
      trades.sort((a, b) => total(b) - total(a) || String(a).localeCompare(String(b)));
      trendBox.append(table(["Trade", ...weeks], trades, (t) => [show(t), ...weeks.map((w) => {
        const c = by.get(`${t}|${w}`);
        if (typeof c !== "number") return h("td", { class: "num muted", text: DASH });
        const bar = h("span", { class: "bar", "aria-hidden": "true" });
        bar.style.width = `${Math.round((c / max) * 100)}%`;
        return h("td", { class: "num" }, h("span", { class: "bar-wrap" }, bar), ` ${c}`);
      })], "trend"),
      h("p", { class: "help", text: "Count of distinct signals first seen in each ISO week. A dash means none were recorded that week." }));
    }
    const runs = env.data?.runs || [];
    if (runs.length) {
      trendBox.append(h("h3", { text: "Latest radar runs" }), table(["Started", "Status", "Flags", "Run"], runs, (r) => [
        when(r.started_at), badge("status", r.status),
        [r.dry_run ? "dry run" : null, r.offline ? "offline" : null].filter(Boolean).join(", ") || DASH,
        routeLink(`/runs/${encodeURIComponent(r.run_id)}`, "open")]));
    }
  }

  ctx.root.append(gapsBlock(method));  // feed-day gaps from the ledger (radar-gaps.js)
  ctx.root.append(h("h2", { text: "Signals" }), form, flash, feed, h("h2", { text: "Trade trend by ISO week" }), trendBox);
  await Promise.all([loadSignals(), loadTrend()]);
}
