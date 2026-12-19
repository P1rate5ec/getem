// The report view for one run record. Used by the method page (fresh run) and the
// run page (stored run), so a run looks the same wherever it is opened.

import { h, show, badge, notices, table, pre, details, when, routeLink, DASH } from "/static/core.js";
import { markdown } from "/static/markdown.js";

const BANNER = {
  ok: ["good", "Run finished."],
  partial: ["warn", "Run finished, but some data was missing, skipped or degraded."],
  blocked: ["bad", "Blocked by a compliance check. Nothing was gathered or generated."],
  invalid: ["bad", "The input is not valid. Nothing was run."],
  error: ["bad", "A step failed."],
  usage: ["bad", "The request could not be run."],
};

function facts(rec) {
  const u = rec.result?.run?.usage || {};
  const rows = [
    ["Run", rec.run_id ? routeLink(`/runs/${encodeURIComponent(rec.run_id)}`, rec.run_id) : DASH],
    ["Method", rec.method ? routeLink(`/methods/${encodeURIComponent(rec.method)}`, rec.method) : DASH],
    ["Provider", rec.provider ? `${rec.provider}${rec.model && rec.model !== rec.provider ? " / " + rec.model : ""}` : DASH],
    ["Started", when(rec.started_at)],
    ["Finished", when(rec.finished_at)],
    ["Started from", show(rec.surface)],
    ["LLM calls", u.llm_calls === undefined ? DASH : `${show(u.llm_calls)} (${show(u.cached_calls)} cached)`],
  ];
  return h("dl", { class: "facts" }, rows.map(([k, v]) => [h("dt", { text: k }), h("dd", null, v)]));
}

/** env: the service envelope whose data is a run record (data may be null). */
export function renderRun(env) {
  const rec = env.data;
  const status = rec?.status || env.status;
  const [tone, line] = BANNER[status] || ["plain", ""];
  const box = h("section", { class: "run-report" });
  box.append(h("div", { class: `banner banner-${tone}`, role: "status" },
    h("strong", { text: String(status || "").toUpperCase() }), " ", line,
    rec?.dry_run ? h("span", { class: "tag", text: "DRY RUN: the mock provider wrote the LLM sections" }) : null,
    rec?.offline ? h("span", { class: "tag", text: "offline: connectors skipped" }) : null));
  const n = notices(env);
  if (n) box.append(n);
  if (!rec) return box;

  if (rec.approvals_created?.length) {
    box.append(h("p", { class: "callout" }, "Drafts from this run wait for your review: ",
      routeLink("/approvals", "open Approvals"), ". getem never sends anything."));
  }
  if (rec.signals_stored) {
    box.append(h("p", { class: "callout" }, `${rec.signals_stored} signal(s) stored. `, routeLink("/radar", "Open the radar feed"), "."));
  }
  box.append(facts(rec));

  const res = rec.result || {};
  box.append(h("h2", { text: "Compliance checks" }));
  box.append((res.compliance || []).length
    ? table(["Check", "Status", "Detail"], res.compliance, (c) => [h("code", { text: show(c.id) }), badge("status", c.status), show(c.message)])
    : h("p", { class: "muted", text: "No compliance checks were recorded for this run." }));

  if ((res.disclaimers || []).length) {
    box.append(h("ul", { class: "disclaimers" }, res.disclaimers.map((d) => h("li", { text: d }))));
  }

  box.append(h("h2", { text: "Report" }));
  box.append(rec.report_md ? h("div", { class: "report" }, markdown(rec.report_md))
    : h("p", { class: "muted", text: "This run has no report." }));

  if ((res.steps || []).length) {
    box.append(details("Steps",
      table(["Step", "Kind", "Status", "Source", "Note"], res.steps,
        (s) => [show(s.name), show(s.kind), badge("status", s.status), show(s.source), show(s.note)])));
  }
  box.append(details("Report as Markdown text", pre(rec.report_md || "")));
  box.append(details("Raw JSON (the stored run record)", pre(rec)));
  return box;
}
