// Doctor: what is installed, reachable and configured on this computer.

import { h, api, badge, notices, pageHead, show, table } from "/static/core.js";

const yesNo = (v) => (v === true ? "yes" : v === false ? "no" : show(v));

function kv(obj) {
  return h("dl", { class: "facts" }, Object.entries(obj || {}).map(([k, v]) => [
    h("dt", { text: k.replace(/_/g, " ") }),
    h("dd", null, v !== null && typeof v === "object" && !Array.isArray(v) ? kv(v)
      : Array.isArray(v) ? (v.length ? v.map((x) => show(x)).join(", ") : "none") : yesNo(v)),
  ]));
}

export async function render(ctx) {
  const { env } = await api("/api/doctor");
  const d = env.data || {};
  ctx.root.append(pageHead("Doctor", "Checks on this computer only. Nothing here calls a cloud service."));
  ctx.root.append(h("div", { class: `banner banner-${env.status === "ok" ? "good" : "bad"}`, role: "status" },
    h("strong", { text: env.status === "ok" ? "OK" : String(env.status).toUpperCase() }),
    env.status === "ok" ? " Everything checked is in order." : " Something needs attention."));
  const n = notices(env);
  if (n) ctx.root.append(n);
  if (!env.data) return;

  const section = (title, node) => ctx.root.append(h("section", null, h("h2", { text: title }), node));
  section("Install", kv({ version: d.version, python: d.python, data_folder: d.home, methods: d.methods,
    api_token_file: d.home ? `${d.home}/api_token (mode 600; needed for API calls and webhooks)` : null }));
  const p = d.providers || {};
  section("Model providers", table(["Provider", "State", "Detail"], [
    ["auto", `uses ${show(p.auto_resolves_to)}`, "Local Ollama if it answers, else the mock dry run."],
    ["ollama", p.ollama?.reachable ? "reachable" : "not reachable", `${show(p.ollama?.url)}, model ${show(p.ollama?.model)}`],
    ["mock", "available", "Dry run. Writes placeholder text, no model needed."],
    ["cloud", p.cloud?.allowed_in_auto ? "allowed in auto" : "only when asked for by name",
      `anthropic key set: ${yesNo(p.cloud?.anthropic_key_set)}; openai key set: ${yesNo(p.cloud?.openai_key_set)}`],
  ], (r) => r));
  const st = d.store || {};
  section("Store", h("div", null, kv({ path: st.path, ok: st.ok, schema_version: st.schema_version, error: st.error || null }),
    st.counts ? table(["Table", "Rows"], Object.entries(st.counts), (r) => r) : null));
  section("Cache", kv(d.cache));
  const perm = d.permissions || {};
  section("File permissions", kv({
    owner_only: perm.loose ? (perm.loose.length ? "no" : "yes") : null,
    loose: (perm.loose || []).map((x) => `${x.path} is ${x.mode} (want ${x.want})`).join("; ") || null,
    fixed_on_start: (perm.fixed || []).join("; ") || null }));
  section("Connectors", (d.connectors || []).length
    ? h("ul", { class: "pills" }, d.connectors.map((c) => h("li", null, h("code", { text: c })))) : h("p", { class: "muted", text: "none" }));
  section("Optional extras", table(["Module", "Installed", "Install with"], Object.entries(d.extras || {}),
    ([name, x]) => [name, badge("status", x.installed ? "ok" : "missing"), h("code", { text: show(x.install) })]));
  section("Settings found in the environment", table(["Variable", "Set"], Object.entries(d.env || {}), ([k, v]) => [h("code", { text: k }), yesNo(v)]));
  section("Playbooks folder", kv(d.skills_dir));
  section("Method spec lint", (d.lint?.problems || []).length
    ? h("ul", { class: "notice notice-bad" }, d.lint.problems.map((x) => h("li", { text: x })))
    : h("p", { text: "No problems found." }));
  section("Plugins", kv({ files: d.plugin_files || [], failures: d.plugin_failures || [] }));
}
