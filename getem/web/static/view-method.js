// Method run page: what the method is, a form generated from its input schema,
// an example loader, dry-run / offline / provider choices, and the report.

import { h, api, badge, notices, pageHead, routeLink, show, clear, table, details, extLink, loading, pre, DASH } from "/static/core.js";
import { markdown, inline } from "/static/markdown.js";
import { renderRun } from "/static/report.js";

const PROVIDERS = [["auto", "auto (local Ollama if running, else mock)"], ["ollama", "ollama (local)"], ["mock", "mock (dry run)"]];

function field(inp) {
  const id = `in-${inp.name}`;
  const type = inp.type;
  let control;
  let read;
  let write;
  const err = h("p", { class: "field-error", role: "alert" });
  if (type === "bool") {
    control = h("input", { type: "checkbox", id });
    control.checked = inp.default === true;
    read = () => ({ value: control.checked });
    write = (v) => { control.checked = v === true; };
  } else if (type === "int" || type === "float") {
    control = h("input", { type: "number", id, step: type === "int" ? "1" : "any", inputmode: type === "int" ? "numeric" : "decimal" });
    read = () => {
      if (control.value.trim() === "") return control.validity && control.validity.badInput ? { error: "Enter a number." } : { skip: true };
      const n = Number(control.value);
      if (!Number.isFinite(n) || (type === "int" && !Number.isInteger(n))) return { error: type === "int" ? "Enter a whole number." : "Enter a number." };
      return { value: n };
    };
    write = (v) => { control.value = v === null || v === undefined ? "" : String(v); };
  } else if (type === "str") {
    control = inp.role === "corpus" ? h("textarea", { id, rows: 4 }) : h("input", { type: "text", id, autocomplete: "off" });
    read = () => (control.value === "" ? { skip: true } : { value: control.value });
    write = (v) => { control.value = v === null || v === undefined ? "" : typeof v === "string" ? v : JSON.stringify(v); };
  } else {
    // list, dict and anything newer: edited as JSON
    control = h("textarea", { id, rows: 5, spellcheck: "false", class: "mono", placeholder: type === "dict" ? "{ }" : "[ ]" });
    read = () => {
      if (control.value.trim() === "") return { skip: true };
      try {
        return { value: JSON.parse(control.value) };
      } catch (e) {
        return { error: `Not valid JSON: ${e.message}` };
      }
    };
    write = (v) => { control.value = v === null || v === undefined ? "" : JSON.stringify(v, null, 2); };
  }
  if (inp.description) control.setAttribute("aria-describedby", `${id}-help`);
  const label = h("label", { for: id }, h("span", { class: "field-name", text: inp.name }),
    h("span", { class: "field-type", text: ` ${show(type)}${inp.required ? ", required" : ""}` }));
  const help = h("p", { class: "help", id: `${id}-help` }, show(inp.description),
    inp.default !== null && inp.default !== undefined && type !== "bool" && JSON.stringify(inp.default) !== "[]" && JSON.stringify(inp.default) !== "{}"
      ? ` Default: ${typeof inp.default === "string" ? inp.default : JSON.stringify(inp.default)}.` : "",
    inp.item_schema ? [" Each item: ", h("code", { text: JSON.stringify(inp.item_schema) })] : null);
  const row = type === "bool" ? h("div", { class: "field field-bool" }, h("div", { class: "check" }, control, label), help, err)
    : h("div", { class: "field" }, label, control, help, err);
  return { name: inp.name, row, read, write, err, control };
}

export async function render(ctx) {
  const slug = ctx.segment;
  const { env } = await api(`/api/methods/${encodeURIComponent(slug)}`);
  if (!env.ok || !env.data) {
    ctx.root.append(pageHead("Method not found", null), notices(env),
      h("p", null, routeLink("/", "Back to the methods")));
    return;
  }
  const d = env.data;
  ctx.setTitle(d.title || slug);
  ctx.root.append(h("p", { class: "crumbs" }, routeLink("/", "Methods"), " / ", h("code", { text: d.slug })));
  if (slug === "pe-rollup-radar") {
    ctx.root.append(h("p", { class: "callout" }, "This is the full form with every input. For the short path with sensible defaults, use ",
      routeLink("/radar", "Run today's radar"), "."));
  }
  ctx.root.append(pageHead(show(d.title), d.method || null));
  ctx.root.append(h("p", { class: "badges" }, badge("verdict", d.verdict), badge("risk", d.risk_level)),
    d.verdict_why ? h("p", { class: "muted", text: d.verdict_why }) : null,
    h("p", { text: show(d.summary) }));
  if ((d.warnings || []).length) {
    ctx.root.append(h("ul", { class: "notice notice-warn" }, d.warnings.map((w) => h("li", { text: w }))));
  }

  // -- about -------------------------------------------------------------------
  const about = h("div", { class: "about" });
  about.append(h("h3", { text: "Steps" }), table(["Step", "Kind", "What it does"], d.steps || [],
    (s) => [show(s.name), show(s.kind), show(s.description)]));
  about.append(h("h3", { text: "Compliance checks (run first, fail closed)" }), table(["Check", "Blocking", "Rule"],
    d.compliance || [], (c) => [h("code", { text: show(c.id) }), c.blocking ? "yes" : "no", show(c.description)]));
  const list = (title, items) => ((items || []).length ? [h("h3", { text: title }), h("ul", null, items.map((t) => h("li", { text: show(t) })))] : []);
  about.append(...list("Caveats", d.caveats), ...list("Left out on purpose", d.excluded_features));
  if (d.state_of_the_art) about.append(h("h3", { text: "State of the art" }), h("p", null, inline(d.state_of_the_art)));
  const sources = [...(d.sources || [])];
  if (d.video?.url) sources.push({ title: `Source video${d.video.date ? " (" + d.video.date + ")" : ""}`, href: d.video.url });
  if (sources.length) about.append(h("h3", { text: "Sources" }), h("ul", null, sources.map((s) => h("li", null, extLink(s.href, s.title)))));
  ctx.root.append(details("About this method", about));

  const playbookBody = h("div", null, loading("Open to load the playbook."));
  const playbook = details("Playbook (the human how-to)", playbookBody);
  playbook.addEventListener("toggle", async () => {
    if (!playbook.open || playbook.dataset.loaded) return;
    playbook.dataset.loaded = "1";
    const r = await api(`/api/playbook/${encodeURIComponent(slug)}`);
    clear(playbookBody);
    const n = notices(r.env);
    if (n) playbookBody.append(n);
    playbookBody.append(r.env.data?.skill_md ? markdown(r.env.data.skill_md.replace(/^---\n[\s\S]*?\n---\n/, ""))
      : h("p", { class: "muted", text: "No playbook was found for this method." }));
  });
  ctx.root.append(playbook);

  // -- input form --------------------------------------------------------------
  const fields = (d.inputs || []).map(field);
  let extra = {}; // keys in loaded data that are not declared inputs: kept, so validation can name them
  const extraNote = h("p", { class: "help" });
  const jsonBox = h("textarea", { id: "in-json", rows: 16, spellcheck: "false", class: "mono", "aria-label": "Input as JSON" });
  const jsonErr = h("p", { class: "field-error", role: "alert" });
  const jsonMode = h("input", { type: "checkbox", id: "json-mode" });
  const fieldBox = h("div", { class: "fields" }, fields.map((f) => f.row), extraNote);
  const jsonWrap = h("div", { class: "field", hidden: true }, jsonBox, jsonErr);

  function collectJson() {
    jsonErr.textContent = "";
    try {
      return { data: JSON.parse(jsonBox.value.trim() === "" ? "{}" : jsonBox.value), ok: true };
    } catch (e) {
      jsonErr.textContent = `Not valid JSON: ${e.message}`;
      return { ok: false };
    }
  }
  function collectFields() {
    const data = { ...extra };
    let ok = true;
    for (const f of fields) {
      const r = f.read();
      f.err.textContent = r.error || "";
      if (r.error) ok = false;
      else if (!r.skip) data[f.name] = r.value;
    }
    return { data, ok };
  }
  const collect = () => (jsonMode.checked ? collectJson() : collectFields());
  function fill(obj) {
    const src = obj && typeof obj === "object" && !Array.isArray(obj) ? obj : {};
    const known = new Set(fields.map((f) => f.name));
    for (const f of fields) { f.write(src[f.name]); f.err.textContent = ""; }
    extra = Object.fromEntries(Object.entries(src).filter(([k]) => !known.has(k)));
    const keys = Object.keys(extra);
    extraNote.textContent = keys.length ? `Also sending ${keys.length} extra key(s) from the loaded input: ${keys.join(", ")}.` : "";
    jsonBox.value = JSON.stringify(src, null, 2);
  }
  jsonMode.addEventListener("change", () => {
    if (jsonMode.checked) {
      const c = collectFields();
      if (c.ok) jsonBox.value = JSON.stringify(c.data, null, 2);
    } else {
      const c = collectJson();
      if (!c.ok) { jsonMode.checked = true; return; } // stay in JSON mode until the text parses
      fill(c.data);
    }
    jsonWrap.hidden = !jsonMode.checked;
    fieldBox.hidden = jsonMode.checked;
  });

  const status = h("p", { class: "muted", role: "status" });
  const exampleBtn = h("button", { type: "button", class: "btn", text: "Load example" });
  exampleBtn.addEventListener("click", async () => {
    const r = await api(`/api/example/${encodeURIComponent(slug)}`);
    if (r.env.ok) { fill(r.env.data); status.textContent = "Example loaded."; }
    else status.textContent = (r.env.errors || []).join(" ") || "Could not load the example.";
  });
  const clearBtn = h("button", { type: "button", class: "btn", text: "Clear" });
  clearBtn.addEventListener("click", () => { fill({}); status.textContent = "Cleared."; });

  // The radar's scan, lookups and score are code: a dry run only mocks its summary, so it is
  // not ticked by default there (it is for the other methods, whose output is mostly model text).
  const radar = slug === "pe-rollup-radar";
  const dry = h("input", { type: "checkbox", id: "opt-dry" });
  dry.checked = !radar;
  const offline = h("input", { type: "checkbox", id: "opt-offline" });
  const provider = h("select", { id: "opt-provider" }, PROVIDERS.map(([v, t]) => h("option", { value: v, text: t })));
  const syncProvider = () => { provider.disabled = dry.checked; };
  dry.addEventListener("change", syncProvider);
  syncProvider();

  const runBtn = h("button", { type: "submit", class: "btn btn-primary", text: "Run" });
  const result = h("div", { class: "result", "aria-live": "polite" });
  const form = h("form", { class: "run-form", novalidate: true },
    h("div", { class: "form-head" }, h("h2", { text: "Input" }),
      h("div", { class: "actions" }, exampleBtn, clearBtn, h("label", { class: "check" }, jsonMode, " edit as JSON"))),
    fieldBox, jsonWrap,
    h("fieldset", { class: "options" }, h("legend", { text: "Run options" }),
      h("label", { class: "check" }, dry, radar ? " Dry run: mock only the summary paragraph (the scan, lookups and scores still run)"
        : " Dry run (mock provider, no model needed; data steps still run)"),
      h("label", { class: "check" }, offline, " Offline (skip every network connector)"),
      h("label", { for: "opt-provider" }, "Provider ", provider),
      h("p", { class: "help", text: "Only local providers are offered here. Cloud providers are a command-line choice." })),
    h("div", { class: "actions" }, runBtn, status));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const c = collect();
    if (!c.ok) { status.textContent = "Fix the marked fields first."; return; }
    runBtn.disabled = true;
    status.textContent = "Running…";
    clear(result);
    const r = await api("/api/run", { method: "POST", body: { method: slug, input: c.data, dry_run: dry.checked,
      offline: offline.checked, provider: dry.checked ? "mock" : provider.value } });
    runBtn.disabled = false;
    status.textContent = r.env.data ? `Done: ${r.env.status}.` : "The run did not start.";
    result.append(h("h2", { text: "Result" }), renderRun(r.env));
    result.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  ctx.root.append(form, result);
  if (!fields.length) fieldBox.prepend(h("p", { class: "muted", text: `This method takes no input (${DASH}).` }));
}
