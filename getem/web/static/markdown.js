// A small, safe Markdown renderer. It builds DOM nodes with textContent only, so
// no HTML in the source can ever run. It covers what getem reports and playbooks
// use: headings, paragraphs, quotes, lists, tables, code fences, rules, and inline
// bold, italic, code and http(s) links. Anything else shows as plain text.

import { h, safeUrl } from "/static/core.js";

// The last alternative is a CommonMark backslash escape (\* \_ \< ...): the character shows as itself.
const INLINE = /(`+)([\s\S]*?)\1|\*\*([\s\S]+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)|(?<![A-Za-z0-9_])_([^_\s][^_]*)_(?![A-Za-z0-9_])|\*([^*\s][^*]*)\*|\\([!-\/:-@[-`{-~])/g;

export function inline(text, depth = 0) {
  const out = [];
  let last = 0;
  const src = String(text);
  if (depth > 4) return [src];
  for (const m of src.matchAll(INLINE)) {
    if (m.index > last) out.push(src.slice(last, m.index));
    if (m[1]) out.push(h("code", { text: m[2] }));
    else if (m[3] !== undefined) out.push(h("strong", null, inline(m[3], depth + 1)));
    else if (m[4] !== undefined) {
      const url = safeUrl(m[5]);
      out.push(url ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, inline(m[4], depth + 1))
        : m[0]);
    } else if (m[6] !== undefined) out.push(h("em", null, inline(m[6], depth + 1)));
    else if (m[7] !== undefined) out.push(h("em", null, inline(m[7], depth + 1)));
    else if (m[8] !== undefined) out.push(m[8]);
    last = m.index + m[0].length;
  }
  if (last < src.length) out.push(src.slice(last));
  return out;
}

function cells(line) {
  let s = line.trim();
  if (s.startsWith("|")) s = s.slice(1);
  if (s.endsWith("|") && !s.endsWith("\\|")) s = s.slice(0, -1);
  return s.split(/(?<!\\)\|/).map((c) => c.replace(/\\\|/g, "|").trim());
}

const isRule = (l) => /^\s*([-*_])(\s*\1){2,}\s*$/.test(l);
const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l) && l.includes("-");
const listItem = (l) => l.match(/^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/);
const startsBlock = (l) => /^\s*(#{1,6}\s|>|```|~~~)/.test(l) || isRule(l) || !!listItem(l);

function blocks(lines, depth) {
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    const fence = line.match(/^\s*(```|~~~)/);
    if (fence) {
      const buf = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith(fence[1])) buf.push(lines[i++]);
      i++;
      out.push(h("pre", { class: "code" }, h("code", { text: buf.join("\n") })));
      continue;
    }
    const head = line.match(/^\s*(#{1,6})\s+(.*?)\s*#*\s*$/);
    if (head) {
      // report headings start one level down: the page already has its own h1
      out.push(h("h" + Math.min(6, head[1].length + 1), null, inline(head[2])));
      i++;
      continue;
    }
    if (isRule(line)) { out.push(h("hr")); i++; continue; }
    if (/^\s*>/.test(line)) {
      const buf = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, ""));
      out.push(h("blockquote", null, depth < 4 ? blocks(buf, depth + 1) : buf.join("\n")));
      continue;
    }
    if (line.includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      const header = cells(line);
      const rows = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) rows.push(cells(lines[i++]));
      out.push(h("div", { class: "table-wrap" }, h("table", null,
        h("thead", null, h("tr", null, header.map((c) => h("th", { scope: "col" }, inline(c))))),
        h("tbody", null, rows.map((r) => h("tr", null, header.map((_, n) => h("td", null, inline(r[n] ?? "")))))))));
      continue;
    }
    const first = listItem(line);
    if (first) {
      const ordered = /\d/.test(first[2]);
      const items = [];
      while (i < lines.length) {
        const m = listItem(lines[i]);
        if (m) { items.push(m[3]); i++; }
        else if (lines[i].trim() && /^\s{2,}/.test(lines[i]) && items.length) { items[items.length - 1] += " " + lines[i].trim(); i++; }
        else break;
      }
      out.push(h(ordered ? "ol" : "ul", null, items.map((t) => h("li", null, inline(t)))));
      continue;
    }
    const buf = [line.trim()];
    i++;
    while (i < lines.length && lines[i].trim() && !startsBlock(lines[i])) buf.push(lines[i++].trim());
    out.push(h("p", null, inline(buf.join(" "))));
  }
  return out;
}

/** Render Markdown text into a <div class="md">. */
export function markdown(text) {
  const src = typeof text === "string" ? text : "";
  return h("div", { class: "md" }, blocks(src.replace(/\r\n?/g, "\n").split("\n"), 0));
}
