// One stored run.

import { h, api, pageHead, routeLink, notices } from "/static/core.js";
import { renderRun } from "/static/report.js";

export async function render(ctx) {
  const { env } = await api(`/api/runs/${encodeURIComponent(ctx.segment)}`);
  ctx.root.append(h("p", { class: "crumbs" }, routeLink("/runs", "Runs & history"), " / ", h("code", { text: ctx.segment })));
  if (!env.ok || !env.data) {
    ctx.root.append(pageHead("Run not found", null), notices(env));
    return;
  }
  ctx.setTitle(`Run ${env.data.run_id}`);
  ctx.root.append(pageHead(`Run ${env.data.run_id}`, null,
    routeLink(`/methods/${encodeURIComponent(env.data.method)}`, "Run this method again", "btn")));
  // the stored record's own status drives the banner; this GET itself succeeded
  ctx.root.append(renderRun({ ...env, status: env.data.status, errors: env.data.result?.errors || [], warnings: env.data.result?.warnings || [] }));
}
