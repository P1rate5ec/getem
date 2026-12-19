// Scoreboard: how the radar's calls turned out. The hit rate comes from the service and is
// null until enough signals are decided; this page never computes one itself.

import { h, api, notices, pageHead, show, table, qs, routeLink, extLink, badge, empty, DASH } from "/static/core.js";

function rate(g, min) {
  return g.sample_too_small || g.hit_rate === null || g.hit_rate === undefined
    ? `too few decided signals to show a rate (${show(g.decided)} of ${show(min)})`
    : `${(g.hit_rate * 100).toFixed(1)}% (${show(g.confirmed)} confirmed of ${show(g.decided)} decided)`;
}

export async function render(ctx) {
  const method = ctx.facet.options?.method || "pe-rollup-radar";
  ctx.root.append(pageHead("Scoreboard",
    "Every signal gets an outcome later: confirmed (with a proof link and the date it was announced), false, or still pending."));
  const { env } = await api("/api/scoreboard" + qs({ method }));
  const n = notices(env);
  if (n) ctx.root.append(n);
  const d = env.data;
  if (!env.ok || !d) {
    ctx.root.append(empty("The scoreboard could not be read."));
    return;
  }
  const ld = d.lead_days || {};
  ctx.root.append(h("dl", { class: "facts" },
    h("dt", { text: "Signals" }), h("dd", { text: show(d.total) }),
    h("dt", { text: "Pending" }), h("dd", { text: show(d.pending) }),
    h("dt", { text: "Confirmed" }), h("dd", { text: `${show(d.confirmed)} (without a proof link: ${show(d.confirmed_unproven)})` }),
    h("dt", { text: "False" }), h("dd", { text: show(d.false) }),
    h("dt", { text: "Hit rate" }), h("dd", { text: rate(d, d.min_decided) }),
    h("dt", { text: "Lead time" }), h("dd", { text: ld.n
      ? `median ${show(ld.median)} day(s), range ${show(ld.min)} to ${show(ld.max)}, from ${ld.n} dated confirmation(s)`
      : `${DASH} (no dated confirmation yet)` })));
  ctx.root.append(h("p", { class: "help",
    text: "Lead time is the announcement date minus the day getem first saw the signal. Hit rate = confirmed / (confirmed + false)." }));

  const groups = d.by_version || [];
  if (groups.length) {
    ctx.root.append(h("h2", { text: "By rules version and origin" }),
      table(["Origin", "Score rules", "Filters", "Signals", "Pending", "Confirmed", "False", "Hit rate"], groups, (g) => [
        show(g.origin), show(g.score_version), show(g.filter_version), show(g.total), show(g.pending),
        show(g.confirmed), show(g.false), rate(g, d.min_decided)]));
  }

  const decided = [];
  for (const outcome of ["confirmed", "false"]) {
    const r = await api("/api/signals" + qs({ method, outcome, limit: 100 }));
    if (Array.isArray(r.env.data)) decided.push(...r.env.data);
  }
  ctx.root.append(h("h2", { text: "Decided signals" }));
  if (!decided.length) {
    ctx.root.append(empty("No outcome recorded yet.", h("p", null, "Open a signal from the ",
      routeLink("/radar", "Roll-Up Radar"), " page to record what happened to it.")));
    return;
  }
  ctx.root.append(table(["Signal", "Outcome", "First seen", "Announced", "Lead days", "Proof"], decided, (s) => [
    routeLink(`/signals/${encodeURIComponent(s.signal_id)}`, show(s.key)), badge("status", s.outcome),
    show(s.first_seen), show(s.confirmed_on), show(s.lead_days),
    s.proof_url ? extLink(s.proof_url, "proof") : (s.outcome === "confirmed" ? "none (unproven)" : DASH)]));
}
