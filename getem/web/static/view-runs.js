// Runs & history: stored runs, newest first, with a click through to each one.

import { h, api, badge, notices, pageHead, routeLink, show, clear, table, when, empty, qs, loading, navigate } from "/static/core.js";

export async function render(ctx) {
  const chosen = ctx.query.get("method") || "";
  const limit = ctx.query.get("limit") || "50";
  const [methods, hist] = await Promise.all([api("/api/methods"), api("/api/history" + qs({ method: chosen, limit }))]);

  ctx.root.append(pageHead("Runs & history", "Every run is stored on this computer and never changed afterwards."));
  const select = h("select", { id: "runs-method", "aria-label": "Method" }, h("option", { value: "", text: "All methods" }),
    (methods.env.data || []).map((m) => h("option", { value: m.slug, text: m.slug })));
  select.value = chosen;
  const lim = h("select", { id: "runs-limit", "aria-label": "How many" }, ["20", "50", "200"].map((n) => h("option", { value: n, text: `Last ${n}` })));
  lim.value = ["20", "50", "200"].includes(limit) ? limit : "50";
  const go = () => navigate("/runs" + qs({ method: select.value, limit: lim.value }));
  select.addEventListener("change", go);
  lim.addEventListener("change", go);
  ctx.root.append(h("form", { class: "filters", on: { submit: (e) => e.preventDefault() } }, select, lim));

  const n = notices(hist.env);
  if (n) ctx.root.append(n);
  const runs = hist.env.data?.runs || [];
  if (!runs.length) {
    ctx.root.append(empty(hist.env.ok ? "No runs stored yet." : "The history could not be loaded.",
      h("p", null, routeLink("/", "Pick a method"), " and run it. A dry run needs no model.")));
    return;
  }
  ctx.root.append(table(["Started", "Method", "Status", "Provider", "Flags", "From", "Run"], runs, (r) => [
    when(r.started_at),
    routeLink(`/methods/${encodeURIComponent(r.method)}`, show(r.method)),
    badge("status", r.status),
    show(r.provider),
    [r.dry_run ? "dry run" : null, r.offline ? "offline" : null].filter(Boolean).join(", ") || "—",
    show(r.surface),
    routeLink(`/runs/${encodeURIComponent(r.run_id)}`, "open"),
  ], "rows"));
}
