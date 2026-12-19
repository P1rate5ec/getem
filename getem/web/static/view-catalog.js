// Method catalog: every method with its verdict and risk, with search and filters.

import { h, api, badge, notices, pageHead, routeLink, show, empty, clear } from "/static/core.js";

export async function render(ctx) {
  const { env } = await api("/api/methods");
  // the flagship first, then the rest in their usual order (the API order is unchanged)
  const all = Array.isArray(env.data) ? env.data : [];
  const methods = [...all.filter((m) => m.flagship), ...all.filter((m) => !m.flagship)];
  ctx.root.append(pageHead("Methods",
    "Each method is a checked pipeline: validate, compliance, gather, analyse, write. Verdicts and risks come from the research report."));
  const n = notices(env);
  if (n) ctx.root.append(n);
  const flag = methods.find((m) => m.flagship);
  if (flag) {
    ctx.root.append(h("section", { class: "callout" },
      h("strong", { text: `Flagship: ${show(flag.title)}` }),
      h("p", { text: "A daily scan of newly registered .com names for the start of a private-equity roll-up of a local trade. Research aid, not investment advice." }),
      h("p", { class: "actions" }, routeLink("/radar", "Run today's radar", "btn btn-primary"))));
  }

  const search = h("input", { type: "search", id: "f-q", placeholder: "Search title, slug, tag…", autocomplete: "off" });
  const uniq = (key) => [...new Set(methods.map((m) => m[key]).filter(Boolean))].sort();
  const select = (id, label, values) => h("select", { id, "aria-label": label },
    h("option", { value: "", text: `Any ${label.toLowerCase()}` }), values.map((v) => h("option", { value: v, text: v })));
  const verdict = select("f-verdict", "Verdict", uniq("verdict"));
  const risk = select("f-risk", "Risk", uniq("risk"));
  const fetches = h("input", { type: "checkbox", id: "f-fetch" });
  const count = h("p", { class: "muted count", role: "status" });
  const grid = h("div", { class: "cards" });

  ctx.root.append(h("form", { class: "filters", role: "search", on: { submit: (e) => e.preventDefault() } },
    h("label", { for: "f-q", class: "sr-only", text: "Search methods" }), search, verdict, risk,
    h("label", { class: "check" }, fetches, " fetches public data")), count, grid);

  function card(m) {
    return h("article", { class: "card" },
      h("h2", null, routeLink(`/methods/${encodeURIComponent(m.slug)}`, show(m.title))),
      h("p", { class: "slug" }, h("code", { text: show(m.slug) })),
      h("p", { class: "badges" }, m.flagship ? h("span", { class: "badge badge-good", text: "flagship" }) : null,
        badge("verdict", m.verdict), badge("risk", m.risk),
        m.fetches_data ? h("span", { class: "badge badge-plain", text: "fetches data" }) : null),
      h("p", { class: "summary", text: show(m.summary) }),
      (m.tags || []).length ? h("p", { class: "tags" }, m.tags.map((t) => h("span", { class: "tag", text: t }))) : null);
  }

  function apply() {
    const q = search.value.trim().toLowerCase();
    const hits = methods.filter((m) => {
      if (verdict.value && m.verdict !== verdict.value) return false;
      if (risk.value && m.risk !== risk.value) return false;
      if (fetches.checked && !m.fetches_data) return false;
      if (!q) return true;
      return [m.slug, m.title, m.summary, m.verdict, ...(m.tags || [])].join(" ").toLowerCase().includes(q);
    });
    clear(grid).append(...hits.map(card));
    count.textContent = `${hits.length} of ${methods.length} methods`;
    if (!hits.length) grid.append(empty(methods.length ? "No method matches these filters." : "No methods are installed."));
  }
  for (const el of [search, verdict, risk, fetches]) el.addEventListener("input", apply);
  apply();
}
