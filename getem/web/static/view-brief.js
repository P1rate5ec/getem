// Weekly brief: the one page a buyer reads on Monday. Built in code from the store by
// GET /api/brief (getem/brief.py); this page only shows it and offers the Markdown file.

import { h, api, notices, pageHead, clear, loading, qs, navigate, empty } from "/static/core.js";
import { markdown } from "/static/markdown.js";

const WEEK = /^\d{4}-W\d{2}$/;

export async function render(ctx) {
  const method = ctx.facet.options?.method || "pe-rollup-radar";
  const asked = (ctx.query.get("week") || "").toUpperCase();
  const week = WEEK.test(asked) ? asked : "";
  ctx.root.append(pageHead("Weekly brief",
    "New names this week, what changed on older ones, which trades are heating up, and how earlier calls turned out. Counted in code from your store; not financial advice."));

  // type=week gives "2026-W51" where the browser supports it; elsewhere it is a text box
  const input = h("input", { type: "week", id: "b-week", value: week || null, placeholder: "2026-W51",
    pattern: "\\d{4}-W\\d{2}", "aria-label": "ISO week" });
  const form = h("form", { class: "filters" }, h("label", { for: "b-week", text: "Week " }), input,
    h("button", { type: "submit", class: "btn", text: "Show" }));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const v = String(input.value || "").trim().toUpperCase();
    navigate("/brief" + qs({ week: WEEK.test(v) ? v : "" }));
  });
  const download = h("a", { class: "btn", text: "Download Markdown" });
  const box = h("div", { class: "brief", "aria-live": "polite" }, loading());
  ctx.root.append(form, h("div", { class: "actions" }, download), box);

  const { env } = await api("/api/brief" + qs({ method, week }));
  clear(box);
  const n = notices(env);
  if (n) box.append(n);
  const d = env.data;
  if (!env.ok || !d || typeof d.markdown !== "string") {
    box.append(empty("The brief could not be built."));
    download.remove();
    return;
  }
  ctx.setTitle(`Brief ${d.week}`);
  download.setAttribute("href", "/api/brief" + qs({ method, week: d.week, format: "md" }));
  download.setAttribute("download", `getem-brief-${d.week}.md`);
  if (!week) input.value = d.week;
  // markdown() builds DOM nodes with textContent only: a crafted name cannot add HTML
  box.append(markdown(d.markdown));
}
