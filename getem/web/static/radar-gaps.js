// The feed-day gaps block on the Roll-Up Radar page (GET /api/ledger). A track record is
// only worth something when its holes are visible, so missing days are shown, not hidden.

import { h, api, clear, show, table, when, loading, DASH } from "/static/core.js";

export function gapsBlock(method) {
  const box = h("section", { class: "gaps", "aria-live": "polite" }, h("h2", { text: "Feed days" }), loading());
  (async () => {
    const { env } = await api("/api/ledger?method=" + encodeURIComponent(method));
    clear(box).append(h("h2", { text: "Feed days" }));
    const d = env.data;
    if (!d || !Array.isArray(d.days)) {
      box.append(h("p", { class: "muted", text: (env.errors || [])[0] || "The feed ledger could not be read." }));
      return;
    }
    if (!d.days.some((x) => x.recorded) && !d.counts?.captured) {
      box.append(h("p", { class: "muted",
        text: "No feed day is recorded yet. The daily job (getem watch pe-rollup-radar) keeps this ledger; one-off runs do not." }));
      return;
    }
    const c = d.counts || {};
    const gaps = d.days.filter((x) => x.status === "gap");
    const pending = d.days.filter((x) => x.status === "pending");
    box.append(h("p", { class: `banner banner-${gaps.some((x) => x.in_window) ? "bad" : gaps.length || pending.length > 1 ? "warn" : "good"}`,
      role: "status", text: `Up to ${show(d.latest_expected)} (UTC): ${show(c.captured)} captured, ${show(c.recovered)} recovered, `
        + `${show(c.gap)} gap(s), ${show(c.pending)} waiting to be fetched.` }));
    const rows = gaps.concat(pending).slice(0, 30);
    if (rows.length) {
      box.append(table(["Feed day", "Status", "Tries", "Last tried", "Why"], rows, (x) => [show(x.feed_date),
        String(x.status).toUpperCase(), show(x.attempts), when(x.last_tried_at), show(x.reason)]),
      gaps.length + pending.length > rows.length ? h("p", { class: "help", text: `${gaps.length + pending.length - rows.length} more not shown: getem watch pe-rollup-radar --gaps` }) : null);
    } else {
      box.append(h("p", { class: "muted", text: `No gaps. ${DASH} Every expected feed day is captured.` }));
    }
  })();
  return box;
}
