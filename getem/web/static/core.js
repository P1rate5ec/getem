// Shared helpers for every view. All page content is built with DOM calls and
// textContent: data from connectors and models is untrusted and is never parsed as HTML.

// The page never sees the API token: the browser is logged in with an HttpOnly session
// cookie, and POST calls carry this session's CSRF token (see getem/api.py).
const CSRF = document.querySelector('meta[name="getem-csrf"]')?.content || "";
export const VERSION = document.querySelector('meta[name="getem-version"]')?.content || "";
export const DASH = "—";

/** Text for a value; missing values show as a dash, never as 0 or "null". */
export function show(v) {
  if (v === null || v === undefined || v === "") return DASH;
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

/** Only http and https links from data are ever made clickable. */
export function safeUrl(u) {
  if (typeof u !== "string") return null;
  try {
    const url = new URL(u.trim());
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function isInternalPath(p) {
  return typeof p === "string" && p.startsWith("/") && !p.startsWith("//");
}

/**
 * Make an element. attrs: {class, text, on: {event: fn}, href, ...attributes}.
 * Children are nodes or strings (strings become text nodes). Event-handler
 * attributes are refused, and href must be an internal path or an http(s) URL.
 */
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = show(v);
    else if (k === "on") for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
    else if (k === "href") {
      const ok = isInternalPath(v) ? v : safeUrl(v);
      if (ok) el.setAttribute("href", ok);
    } else if (/^on/i.test(k)) continue;
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

export function clear(el) {
  el.replaceChildren();
  return el;
}

/** A link built from data: http(s) only, opens in a new tab with no opener or referrer. */
export function extLink(url, label) {
  const ok = safeUrl(url);
  if (!ok) return h("span", { text: label || show(url) });
  return h("a", { href: ok, target: "_blank", rel: "noopener noreferrer", text: label || ok });
}

/** A link to another page of this app (handled by the router in main.js). */
export function routeLink(path, label, cls) {
  return h("a", { href: path, "data-route": true, class: cls, text: label });
}

export function navigate(path) {
  history.pushState(null, "", path);
  window.dispatchEvent(new Event("getem:route"));
}

/**
 * Call the JSON API. Always resolves to {http, env}, where env is the service
 * envelope. A network failure becomes an error-shaped envelope.
 */
export async function api(path, opts = {}) {
  const init = { method: opts.method || "GET", headers: { Accept: "application/json" }, cache: "no-store",
    credentials: "same-origin" };
  if (init.method !== "GET") {
    init.headers["X-Getem-CSRF"] = CSRF;
    init.headers["Content-Type"] = "application/json";
    init.headers["X-Getem-Surface"] = "web";
    init.body = JSON.stringify(opts.body ?? {});
  }
  try {
    const res = await fetch(path, init);
    let env;
    try {
      env = await res.json();
    } catch {
      env = null;
    }
    if (!env || typeof env !== "object" || !("status" in env)) {
      env = { ok: false, status: "error", exit_code: 1, data: null, errors: [`unexpected answer (HTTP ${res.status})`], warnings: [] };
    }
    return { http: res.status, env };
  } catch (e) {
    return { http: 0, env: { ok: false, status: "error", exit_code: 1, data: null,
      errors: ["Could not reach the local getem server. Is 'getem serve' still running?"], warnings: [] } };
  }
}

export function qs(params) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== "") u.set(k, v);
  const s = u.toString();
  return s ? "?" + s : "";
}

const VERDICT_CLASS = { "solid": "good", "useful with caveats": "warn", "overhyped": "muted", "risky": "bad" };
const RISK_CLASS = { low: "good", medium: "warn", high: "bad" };
const STATUS_CLASS = { ok: "good", pass: "good", approved: "good", confirmed: "good", partial: "warn", pending: "warn",
  warn: "warn", degraded: "warn", missing: "warn", skipped: "muted", expired: "muted", blocked: "bad", block: "bad",
  invalid: "bad", error: "bad", fail: "bad", rejected: "bad", false: "bad" };

export function badge(kind, value) {
  const v = show(value);
  const key = v.toLowerCase();
  const tone = (kind === "verdict" ? VERDICT_CLASS[key] : kind === "risk" ? RISK_CLASS[key] : STATUS_CLASS[key]) || "plain";
  const label = kind === "risk" && v !== DASH ? `${v} risk` : v;
  return h("span", { class: `badge badge-${tone}`, text: label });
}

/** Errors and warnings from an envelope, as a block (or null when there are none). */
export function notices(env) {
  const errs = env.errors || [];
  const warns = env.warnings || [];
  if (!errs.length && !warns.length) return null;
  return h("div", { class: "notices" },
    errs.length ? h("ul", { class: "notice notice-bad" }, errs.map((e) => h("li", { text: e }))) : null,
    warns.length ? h("ul", { class: "notice notice-warn" }, warns.map((w) => h("li", { text: w }))) : null);
}

/** table(["A","B"], rows, row => [cell, cell]) where a cell is a node or a value. */
export function table(headers, rows, cells, cls) {
  const body = rows.map((r) => h("tr", null, cells(r).map((c) => (c instanceof Node && c.tagName === "TD" ? c
    : h("td", null, c instanceof Node ? c : show(c))))));
  return h("div", { class: "table-wrap" },
    h("table", { class: cls }, h("thead", null, h("tr", null, headers.map((t) => h("th", { scope: "col", text: t })))),
      h("tbody", null, body)));
}

export function pre(value) {
  return h("pre", { class: "code", text: typeof value === "string" ? value : JSON.stringify(value, null, 2) });
}

export function details(summary, ...body) {
  return h("details", null, h("summary", { text: summary }), ...body);
}

/** "2026-12-17T14:03:11+00:00" -> "2026-12-17 14:03 UTC" (no local-time guessing). */
export function when(ts) {
  if (typeof ts !== "string" || !ts) return DASH;
  const m = ts.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/);
  return m ? `${m[1]} ${m[2]} UTC` : ts;
}

export function pageHead(title, lede, ...actions) {
  return h("header", { class: "page-head" },
    h("div", null, h("h1", { text: title }), lede ? h("p", { class: "lede", text: lede }) : null),
    actions.length ? h("div", { class: "actions" }, actions) : null);
}

export function loading(text) {
  return h("p", { class: "muted", role: "status", text: text || "Loading…" });
}

export function empty(text, ...extra) {
  return h("div", { class: "empty" }, h("p", { text }), ...extra);
}
