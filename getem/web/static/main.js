// Boot and routing. The sidebar and the path -> view mapping both come from the
// facet registry (GET /api/facets, defined in getem/web/facets.py). A view is a
// module in /static that exports render(ctx). Nothing here knows about any one page.

import { h, clear, api, notices, loading, navigate } from "/static/core.js";

const main = document.getElementById("main");
const nav = document.getElementById("nav");
let registry = { groups: [], facets: [] };
let renderSeq = 0;

function matchRoute(route, path) {
  if (route.endsWith("/*")) {
    const base = route.slice(0, -1);
    const rest = path.slice(base.length);
    return path.startsWith(base) && rest && !rest.includes("/") ? { segment: decodeURIComponent(rest) } : null;
  }
  return path === route ? { segment: null } : null;
}

function findFacet(path) {
  const p = path === "/" ? path : path.replace(/\/+$/, "");
  for (const f of registry.facets) {
    for (const r of f.routes || []) {
      let m = null;
      try { m = matchRoute(r, p); } catch { m = null; }
      if (m) return { facet: f, segment: m.segment };
    }
  }
  return null;
}

function buildNav(activeId) {
  clear(nav);
  for (const group of registry.groups) {
    const items = registry.facets.filter((f) => f.nav && f.group === group);
    if (!items.length) continue;
    nav.append(h("div", { class: "nav-group", text: group }));
    nav.append(h("ul", null, items.map((f) => h("li", null,
      h("a", { href: f.path, "data-route": true, class: f.id === activeId ? "active" : null,
        "aria-current": f.id === activeId ? "page" : null, text: f.label })))));
  }
}

async function render() {
  const seq = ++renderSeq;
  const hit = findFacet(location.pathname);
  buildNav(hit ? hit.facet.parent || hit.facet.id : null);
  clear(main).append(loading());
  if (!hit || !/^[A-Za-z0-9][A-Za-z0-9_.-]*\.js$/.test(hit.facet.module || "")) {
    clear(main).append(h("h1", { text: "Page not found" }), h("p", null, "There is no page at this address. ",
      h("a", { href: "/", "data-route": true, text: "Back to the methods" }), "."));
    document.title = "Not found · getem";
    return;
  }
  document.title = `${hit.facet.label} · getem`;
  try {
    const mod = await import(`/static/${hit.facet.module}`);
    if (seq !== renderSeq) return;
    const root = h("div", { class: `view view-${hit.facet.id}` });
    await mod.render({
      root, facet: hit.facet, segment: hit.segment, query: new URLSearchParams(location.search),
      isCurrent: () => seq === renderSeq,
      setTitle: (t) => { if (seq === renderSeq) document.title = `${t} · getem`; },
    });
    if (seq !== renderSeq) return;
    clear(main).append(root);
  } catch (e) {
    if (seq !== renderSeq) return;
    clear(main).append(h("h1", { text: "This page could not be shown" }),
      h("p", { class: "notice notice-bad", text: e && e.message ? e.message : "Unknown error" }));
  }
}

document.addEventListener("click", (ev) => {
  if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
  const a = ev.target instanceof Element ? ev.target.closest("a[data-route]") : null;
  if (!a) return;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin) return;
  ev.preventDefault();
  navigate(url.pathname + url.search);
});
window.addEventListener("popstate", render);
window.addEventListener("getem:route", () => { render(); main.focus({ preventScroll: true }); window.scrollTo(0, 0); });

(async () => {
  const { env } = await api("/api/facets");
  if (!env.ok) {
    clear(main).append(h("h1", { text: "getem could not start" }), notices(env));
    return;
  }
  registry = env.data;
  render();
})();
