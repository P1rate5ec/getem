// Approvals: outbound drafts wait here. Approving records the decision and nothing
// else. getem has no sender.

import { h, api, badge, notices, pageHead, routeLink, show, clear, when, empty, qs, pre, details, loading, navigate } from "/static/core.js";

const STATUSES = ["pending", "approved", "rejected", "expired"];

function draftBody(output) {
  return typeof output === "string" ? h("pre", { class: "draft", text: output }) : pre(output);
}

export async function render(ctx) {
  const status = STATUSES.includes(ctx.query.get("status")) ? ctx.query.get("status") : ctx.query.has("status") ? "" : "pending";
  ctx.root.append(pageHead("Approvals", "Anything outbound is a draft that waits here for you."));
  ctx.root.append(h("p", { class: "callout" },
    h("strong", { text: "getem never sends anything. " }),
    "Approving a draft only records your decision. You send the message yourself, and consent rules (CASL / GDPR) still apply to every recipient."));
  const select = h("select", { id: "apr-status", "aria-label": "Status" }, h("option", { value: "", text: "Any status" }),
    STATUSES.map((s) => h("option", { value: s, text: s })));
  select.value = status;
  select.addEventListener("change", () => navigate("/approvals" + qs({ status: select.value || "all" })));
  ctx.root.append(h("form", { class: "filters", on: { submit: (e) => e.preventDefault() } }, select));
  const flash = h("div", { "aria-live": "polite" });
  const listBox = h("div", { class: "approvals" });
  ctx.root.append(flash, listBox);

  async function load() {
    clear(listBox).append(loading());
    const { env } = await api("/api/approvals" + qs({ status }));
    clear(listBox);
    const n = notices(env);
    if (n) listBox.append(n);
    const rows = Array.isArray(env.data) ? env.data : [];
    if (!rows.length) {
      listBox.append(empty(status ? `No ${status} approvals.` : "No approvals yet.",
        h("p", { class: "muted", text: "A run of an outreach method that passes its consent checks puts its drafts here." })));
      return;
    }
    listBox.append(...rows.map(card));
  }

  function card(a) {
    const p = a.payload || {};
    const note = h("input", { type: "text", id: `note-${a.approval_id}`, maxlength: "500", autocomplete: "off" });
    const drafts = Array.isArray(p.drafts) ? p.drafts : [];
    const box = h("article", { class: "card approval" },
      h("h2", null, show(p.title || a.kind), " ", badge("status", a.status)),
      h("dl", { class: "facts" },
        h("dt", { text: "Approval" }), h("dd", null, h("code", { text: show(a.approval_id) })),
        h("dt", { text: "Method" }), h("dd", null, p.method ? routeLink(`/methods/${encodeURIComponent(p.method)}`, p.method) : "—"),
        h("dt", { text: "Run" }), h("dd", null, p.run_id ? routeLink(`/runs/${encodeURIComponent(p.run_id)}`, p.run_id) : "—"),
        h("dt", { text: "Created" }), h("dd", { text: when(a.created_at) }),
        h("dt", { text: "Expires" }), h("dd", { text: when(a.expires_at) }),
        h("dt", { text: "Decided" }), h("dd", { text: when(a.decided_at) }),
        h("dt", { text: "Note" }), h("dd", { text: show(a.note) })),
      p.consent_note ? h("p", { class: "notice notice-warn", text: p.consent_note }) : null,
      details(`View drafts (${drafts.length})`, drafts.length
        ? drafts.map((d) => h("section", { class: "draft-block" }, h("h3", { text: show(d.step) }), draftBody(d.output)))
        : h("p", { class: "muted", text: "This approval has no drafts." })));
    if (a.status === "pending") {
      const decide = async (decision) => {
        for (const b of box.querySelectorAll("button")) b.disabled = true;
        const r = await api(`/api/approvals/${encodeURIComponent(a.approval_id)}`, { method: "POST", body: { decision, note: note.value.trim() || null } });
        clear(flash).append(h("p", { class: `banner banner-${r.env.ok ? "good" : "bad"}`, role: "status" },
          r.env.ok ? `Recorded: ${show(r.env.data?.status)}. Nothing was sent.` : "The decision was not recorded."));
        const n = notices(r.env);
        if (n) flash.append(n);
        await load();
      };
      box.append(h("div", { class: "decide" },
        h("label", { for: note.id, text: "Note (optional)" }), note,
        h("div", { class: "actions" },
          h("button", { type: "button", class: "btn btn-primary", text: "Approve (record only)", on: { click: () => decide("approve") } }),
          h("button", { type: "button", class: "btn", text: "Reject", on: { click: () => decide("reject") } })),
        h("p", { class: "help", text: "Approving does not send anything. It only records that you reviewed these drafts." })));
    }
    return box;
  }
  await load();
}
