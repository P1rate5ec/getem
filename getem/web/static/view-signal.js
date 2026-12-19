// One signal: its reasons and evidence, its score history, its outcome history, and the
// form that records an outcome with the announcement date and a proof link.

import { h, api, badge, notices, pageHead, show, clear, table, when, empty, loading, extLink, safeUrl, routeLink, pre, DASH } from "/static/core.js";

export async function render(ctx) {
  const id = String(ctx.segment || "");
  const box = h("div", null, loading());
  ctx.root.append(box);

  async function load(flash) {
    const { env } = await api(`/api/signals/${encodeURIComponent(id)}/history`);
    clear(box);
    if (flash) box.append(flash);
    const n = notices(env);
    if (n) box.append(n);
    const d = env.data;
    if (!env.ok || !d || !d.signal) {
      box.append(pageHead("Signal"), empty("There is no such signal.", h("p", null, routeLink("/radar", "Back to the radar"))));
      return;
    }
    const s = d.signal;
    ctx.setTitle(show(s.key));
    box.append(pageHead(show(s.key), `${show(s.trade)} · score ${show(s.score)} of 10 · first seen ${show(s.first_seen)}`,
      routeLink("/radar", "Back to the radar", "btn")));
    box.append(h("dl", { class: "facts" },
      h("dt", { text: "Signal" }), h("dd", null, h("code", { text: show(s.signal_id) })),
      h("dt", { text: "Origin" }), h("dd", { text: show(s.origin) }),
      h("dt", { text: "Registered" }), h("dd", { text: show(s.registered_on) }),
      h("dt", { text: "Form D filed" }), h("dd", { text: show(s.form_d_filed_on) }),
      h("dt", { text: "Outcome" }), h("dd", null, badge("status", s.outcome)),
      h("dt", { text: "Announced" }), h("dd", { text: show(s.confirmed_on) }),
      h("dt", { text: "Lead days" }), h("dd", { text: show(s.lead_days) }),
      h("dt", { text: "Proof" }), h("dd", null, s.proof_url ? extLink(s.proof_url) : (s.unproven ? "none (unproven)" : DASH)),
      h("dt", { text: "Rules" }), h("dd", { text: `score ${show(s.score_version)}, filters ${show(s.filter_version)}` })));

    box.append(h("h2", { text: "Record an outcome" }), outcomeForm(s));

    box.append(h("h2", { text: "Why this score" }), (s.reasons || []).length
      ? table(["Factor", "Points", "Detail"], s.reasons, (r) => [show(r.factor),
        typeof r.points === "number" ? (r.points > 0 ? "+" : "") + r.points : show(r.points), show(r.detail)])
      : h("p", { class: "muted", text: "No reasons were recorded." }));
    box.append(h("h2", { text: "Evidence" }), (s.evidence || []).length
      ? h("ul", { class: "evidence" }, s.evidence.map((e) => h("li", null,
        h("strong", { text: show(e.fact) }), " from ", h("code", { text: show(e.source) }), ", ", when(e.retrieved_at), ". ",
        safeUrl(e.source_url) ? extLink(e.source_url, "source") : h("span", { class: "muted", text: "no link" }),
        e.data && typeof e.data === "object" ? pre(e.data) : null)))
      : h("p", { class: "muted", text: "No evidence was recorded." }));
    box.append(h("h2", { text: "Score history" }), (d.scores || []).length
      ? table(["When", "Score", "Change", "Incoming", "Score rules", "Run"], d.scores, (x) => [when(x.at), show(x.score),
        show(x.change), show(x.incoming_score), show(x.score_version),
        x.run_id ? routeLink(`/runs/${encodeURIComponent(x.run_id)}`, "open") : DASH])
      : h("p", { class: "muted", text: "No score history." }));
    box.append(h("h2", { text: "Outcome history" }), (d.outcomes || []).length
      ? table(["Recorded", "Outcome", "Announced", "Lead days", "Proof", "Note"], d.outcomes, (o) => [when(o.recorded_at),
        badge("status", o.outcome), show(o.confirmed_on), show(o.lead_days), o.proof_url ? extLink(o.proof_url, "proof") : DASH,
        show(o.note)])
      : h("p", { class: "muted", text: "No outcome recorded yet." }));
  }

  function outcomeForm(s) {
    const outcome = h("select", { id: "o-outcome" }, ["confirmed", "false", "pending"].map((o) =>
      h("option", { value: o, text: o === "false" ? "false alarm" : o })));
    const date = h("input", { type: "date", id: "o-date", autocomplete: "off" });
    const proof = h("input", { type: "url", id: "o-proof", maxlength: "2000", placeholder: "https://…", autocomplete: "off" });
    const note = h("input", { type: "text", id: "o-note", maxlength: "500", autocomplete: "off" });
    const button = h("button", { type: "submit", class: "btn btn-primary", text: "Record outcome" });
    const sync = () => {
      date.disabled = outcome.value !== "confirmed";
      proof.disabled = outcome.value === "pending";
    };
    outcome.addEventListener("change", sync);
    sync();
    const form = h("form", { class: "outcome-form" },
      h("label", { for: "o-outcome", text: "Outcome" }), outcome,
      h("label", { for: "o-date", text: "Announced on (confirmed only)" }), date,
      h("label", { for: "o-proof", text: "Proof link (http or https)" }), proof,
      h("label", { for: "o-note", text: "Note (optional)" }), note,
      h("div", { class: "actions" }, button),
      h("p", { class: "help", text: "Outcomes are kept as a history; the newest one counts. A confirmation without a proof link is counted but marked unproven." }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      button.disabled = true;
      const body = { signal_id: s.signal_id, outcome: outcome.value, note: note.value.trim() || null,
        confirmed_on: !date.disabled && date.value ? date.value : null,
        proof_url: !proof.disabled && proof.value.trim() ? proof.value.trim() : null };
      const r = await api("/api/outcome", { method: "POST", body });
      const flash = h("div", { "aria-live": "polite" },
        h("p", { class: `banner banner-${r.env.ok ? "good" : "bad"}`, role: "status",
          text: r.env.ok ? `Recorded: ${show(r.env.data?.outcome)}.` : "The outcome was not recorded." }), notices(r.env));
      if (r.env.ok) await load(flash);
      else {
        button.disabled = false;
        form.prepend(flash);
      }
    });
    return form;
  }

  await load(null);
}
