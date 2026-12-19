"""Render a PipelineResult as Markdown (safe against Markdown/HTML injection)."""

from __future__ import annotations

import json
import re
from typing import Any

from .base import Tool
from .pipeline import PipelineResult

BT = chr(96)
STATUS_BANNER = {
    "ok": "Completed.",
    "partial": "Completed with gaps: some data was missing, skipped or degraded. Read the notes per step.",
    "blocked": "Blocked by a compliance check. Nothing was gathered or sent to a model.",
    "invalid": "Invalid input. Fix the fields listed under Errors.",
    "error": "A step failed. Later steps were not run.",
}


def _fence_for(text: str) -> str:
    longest = max((len(m) for m in re.findall(BT + "+", text)), default=0)
    return BT * max(3, longest + 1)


def _code(v: Any, lang: str = "json") -> str:
    text = v if isinstance(v, str) else json.dumps(v, indent=2, ensure_ascii=False, default=str)
    f = _fence_for(text)
    return f"{f}{lang}\n{text}\n{f}"


def _prose(text: str) -> str:
    """Model text: demote headings so it can't break the report outline; drop raw HTML
    and remote images (which could leak data when rendered)."""
    text = re.sub(r"(?m)^(#{1,6})\s", lambda m: "#" * min(6, len(m.group(1)) + 3) + " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "[image removed]", text)
    text = re.sub(r"</?(script|iframe|img|style)[^>]*>", "", text, flags=re.I)
    return text


def _cell(s: Any) -> str:
    return "—" if s is None else str(s).replace("|", "/").replace("\n", " ")


MAX_COLS = 10


def _table(rows: list[Any], limit: int = 25) -> str | None:
    """Rows of dicts as a Markdown table: the scalar fields, at most MAX_COLS of them in
    the order they first appear. Fields past that are named under the table (they stay in
    the JSON output), so a record that grows a field never makes the whole table vanish."""
    if not rows or not all(isinstance(r, dict) for r in rows):
        return None
    cols: list[str] = []
    for r in rows[:limit]:
        for k, v in r.items():
            if k not in cols and not isinstance(v, (dict, list)):
                cols.append(k)
    if not cols:
        return None
    cols, extra = cols[:MAX_COLS], cols[MAX_COLS:]
    lines = ["| " + " | ".join(_cell(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(_cell(r.get(c, "")) for c in cols) + " |" for r in rows[:limit]]
    if len(rows) > limit:
        lines.append(f"\n_{len(rows) - limit} more rows in the JSON output._")
    if extra:
        lines.append(f"\n_More fields in the JSON output: {_cell(', '.join(extra))}._")
    return "\n".join(lines)


def _output(v: Any) -> str:
    if v is None:
        return "_(no output)_"
    if isinstance(v, str):
        return _prose(v)
    if isinstance(v, dict):
        for key in ("signals", "rows", "top", "records", "outliers", "groups", "items", "lots", "contacts", "destinations"):
            if isinstance(v.get(key), list):
                t = _table(v[key])
                if t:
                    rest = {k: x for k, x in v.items() if k != key}
                    return t + ("\n\n" + _code(rest) if rest else "")
    if isinstance(v, list):
        t = _table(v)
        if t:
            return t
    return _code(v)


def _usage_line(res: PipelineResult) -> str:
    u = res.usage
    if not u["llm_calls"]:
        return ""
    s = (f" | **LLM calls:** {u['llm_calls']} ({u['cached_calls']} cached), "
         f"{u['input_tokens']} in / {u['output_tokens']} out tokens")
    if u.get("cost_usd_estimate"):
        s += ", about " + format(u["cost_usd_estimate"], ".4f") + " USD"
    return s


def to_markdown(tool: Tool, res: PipelineResult) -> str:
    s = tool.spec
    model = f" ({res.model})" if res.model and res.model != res.provider else ""
    L = [
        f"# {s.title}",
        "",
        f"> **Run: {res.status.upper()}.** {STATUS_BANNER.get(res.status, '')}",
        "",
        f"**Tool:** {BT}{s.slug}{BT} | **Provider:** {res.provider}{model} | "
        f"**Started (UTC):** {res.started_at} | **Took:** {res.seconds:.1f}s" + _usage_line(res),
        "",
    ]
    if res.provider == "mock":
        L += ["> **DRY RUN.** The mock provider wrote the LLM sections. Start Ollama "
              "(ollama serve) for real local analysis.", ""]
    L += [f"**Method verdict (from the research report):** {s.verdict}. {s.verdict_why}", ""]
    if s.risk_level != "low" or s.warnings:
        L += [f"> **Risk level: {s.risk_level.upper()}**"] + [f"> - {w}" for w in s.warnings] + [""]
    if res.disclaimers:
        L += [f"_{d}_" for d in res.disclaimers] + [""]
    L += ["## Compliance checks", "", "| Check | Status | Detail |", "|---|---|---|"]
    L += [f"| {c.id} | {c.status} | {_cell(c.message)} |" for c in res.compliance] or ["| (not run) | | |"]
    L.append("")
    if res.errors:
        L += ["## Errors", ""] + [f"- {e}" for e in res.errors] + [""]
    if res.warnings:
        L += ["## Warnings", ""] + [f"- {w}" for w in res.warnings] + [""]
    if res.steps:
        L += ["## Data completeness", "", "| Step | Kind | Status | Source / note |", "|---|---|---|---|"]
        L += [f"| {st.name} | {st.kind} | {st.status} | {_cell((st.source + ' ' + st.note).strip())} |"
              for st in res.steps]
        L += ["", "## Steps", ""]
        for i, st in enumerate(res.steps, 1):
            L += [f"### {i}. {st.name} ({st.kind}, {st.status})", ""]
            if st.note:
                L += [f"_{st.note}_", ""]
            if st.flags:
                L += [f"> **Flag:** {f}" for f in st.flags] + [""]
            L += [_output(st.output), ""]
    L += ["## Input", "", _code(res.input), ""]
    L += ["## Caveats", ""] + [f"- {c}" for c in s.caveats] + [""]
    if s.excluded_features:
        L += ["## Deliberately not implemented", ""] + [f"- {x}" for x in s.excluded_features] + [""]
    if s.sota:
        L += ["## State of the art (2025-2026)", "", s.sota, ""]
    if s.sources:
        L += ["## Sources (from the research report)", ""]
        L += [f"- [{x.title.replace(']', ')').replace('[', '(')}]({x.href})" for x in s.sources]
        L.append("")
    if s.video_url:
        L += [f"Original video: {s.video_url} ({s.video_date})", ""]
    L += ["_Research aid only. Not legal, tax or financial advice. Verify facts before acting._", ""]
    return "\n".join(L)
