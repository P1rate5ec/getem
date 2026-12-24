"""getem stdio MCP server. JSON-RPC 2.0, one message per line, standard library only.

Every tool is a thin call into getem.service with surface="mcp" and returns the
service envelope unchanged:

    content: [{type: "text", text: <envelope as JSON>}]
    structuredContent: <envelope>
    isError: not envelope["ok"]

What is deliberately NOT exposed: approval decisions, outcome writes, settings, or
anything that contacts a person. `run_method` is a dry run unless the caller sets
dry_run to false, and it can only use local providers (auto, ollama, mock).

Nothing but JSON-RPC messages is written to stdout. Notes go to stderr.
"""

from __future__ import annotations

import contextlib
import json
import sys
from typing import Any, Callable, TextIO

from . import __version__, service
from .core import env

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
LATEST_PROTOCOL = PROTOCOL_VERSIONS[0]
LOCAL_PROVIDERS = ("auto", "ollama", "mock")

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603

INSTRUCTIONS = (
    "getem is a local opportunity-radar workbench. Call list_methods, then describe_method and "
    "get_playbook for a method, build an input from example_input, and call run_method. "
    "run_method is a dry run (mock model) unless dry_run is false. Every tool returns the same "
    "envelope: {ok, status, exit_code, data, errors, warnings}. A 'blocked' status means a "
    "compliance check stopped the run: read data.result.compliance and do not try to work "
    "around it. getem never sends email or messages. Outreach text is a draft that waits for "
    "the person's approval, and approvals cannot be decided through MCP."
)


def local_provider(provider: Any, dry_run: bool) -> tuple[str | None, list[str], str | None]:
    """Limit a surface to local providers. Returns (provider, warnings, error).

    'auto' can resolve to a cloud provider when GETEM_ALLOW_CLOUD=1. That switch is
    for the person at the CLI, not for an agent or a browser page, so here 'auto'
    is pinned to Ollama if it answers, else mock. It is always passed explicitly, so
    a GETEM_PROVIDER default cannot pick a cloud provider either.
    """
    provider = "auto" if provider in (None, "") else provider
    if provider not in LOCAL_PROVIDERS:
        return None, [], f"provider must be one of {list(LOCAL_PROVIDERS)} on this surface"
    warnings: list[str] = []
    if provider == "auto" and not dry_run and env.flag("GETEM_ALLOW_CLOUD"):
        d = service.doctor().get("data") or {}
        reachable = bool(((d.get("providers") or {}).get("ollama") or {}).get("reachable"))
        provider = "ollama" if reachable else "mock"
        warnings.append(f"cloud providers are not used on this surface: 'auto' was pinned to {provider}")
    return provider, warnings, None


# -- tools ----------------------------------------------------------------------------

_SLUG = {"type": "string", "description": "Method slug from list_methods, e.g. 'pe-rollup-radar'."}
_OUTCOMES = ["pending", "confirmed", "false"]
_APPROVAL_STATUSES = ["pending", "approved", "rejected", "expired"]


def _schema(props: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(required or []),
            "additionalProperties": False}


def _t_list_methods(a: dict[str, Any]) -> dict[str, Any]:
    return service.list_methods()


def _t_describe_method(a: dict[str, Any]) -> dict[str, Any]:
    return service.describe_method(a["method"])


def _t_get_playbook(a: dict[str, Any]) -> dict[str, Any]:
    return service.get_playbook(a["method"])


def _t_example_input(a: dict[str, Any]) -> dict[str, Any]:
    return service.example_input(a["method"], skeleton=bool(a.get("skeleton", False)))


def _t_run_method(a: dict[str, Any]) -> dict[str, Any]:
    dry_run = bool(a.get("dry_run", True))
    provider, notes, err = local_provider(a.get("provider"), dry_run)
    if err:
        return service.envelope("usage", None, [err])
    r = service.run_method(a["method"], a.get("input", {}), provider=provider, offline=bool(a.get("offline", False)),
                           dry_run=dry_run, surface="mcp")
    r["warnings"] = notes + list(r.get("warnings") or [])
    return r


def _t_history(a: dict[str, Any]) -> dict[str, Any]:
    return service.history(a.get("method") or None, limit=a.get("limit", 20), weeks=a.get("weeks", 8))


def _t_search_signals(a: dict[str, Any]) -> dict[str, Any]:
    # names of people listed in Form Ds are left out by the service; MCP offers no way to ask for them
    return service.search_signals(a.get("method") or None, q=a.get("q"), trade=a.get("trade"),
                                  min_score=a.get("min_score"), outcome=a.get("outcome"), limit=a.get("limit", 50))


def _t_list_approvals(a: dict[str, Any]) -> dict[str, Any]:
    return service.list_approvals(a.get("status") or None)


def _t_weekly_brief(a: dict[str, Any]) -> dict[str, Any]:
    # related-person names from Form Ds are never handed to an agent (no include_people here)
    return service.weekly_brief(a.get("method") or "pe-rollup-radar", week=a.get("week") or None, top=a.get("top", 10))


def _t_scoreboard(a: dict[str, Any]) -> dict[str, Any]:
    return service.scoreboard(a.get("method") or "pe-rollup-radar")


def _t_feed_ledger(a: dict[str, Any]) -> dict[str, Any]:
    return service.feed_ledger(a.get("method") or "pe-rollup-radar", lookback=a.get("lookback"))


def _tool(name: str, title: str, description: str, schema: dict[str, Any], fn: Callable[[dict[str, Any]], dict[str, Any]],
          read_only: bool = True) -> dict[str, Any]:
    return {"name": name, "title": title, "description": description, "inputSchema": schema, "fn": fn,
            "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": False,
                            "openWorldHint": not read_only}}


TOOLS: list[dict[str, Any]] = [
    _tool("list_methods", "List methods",
          "List every getem method with its slug, title, verdict, risk level and tags.",
          _schema({}), _t_list_methods),
    _tool("describe_method", "Describe a method",
          "Inputs, steps, compliance checks, caveats and sources for one method.",
          _schema({"method": _SLUG}, ["method"]), _t_describe_method),
    _tool("get_playbook", "Get a method's playbook",
          "The step-by-step playbook (SKILL.md) for one method. Read it before running the method.",
          _schema({"method": _SLUG}, ["method"]), _t_get_playbook),
    _tool("example_input", "Example input",
          "A working example input for one method. Set skeleton to true for an empty template instead.",
          _schema({"method": _SLUG, "skeleton": {"type": "boolean", "default": False}}, ["method"]),
          _t_example_input),
    _tool("run_method", "Run a method",
          "Run one method through the shared pipeline and store the run. It is a DRY RUN (mock model, no real "
          "analysis) unless dry_run is false. Only local providers are available. Compliance checks run first "
          "and fail closed: a blocked run returns the compliance table and nothing else. It never contacts "
          "anyone: outreach text is stored as a draft that the person must approve outside MCP.",
          _schema({
              "method": _SLUG,
              "input": {"type": "object", "description": "The method input. See describe_method and example_input."},
              "dry_run": {"type": "boolean", "default": True,
                          "description": "true (default) forces the mock provider."},
              "offline": {"type": "boolean", "default": False,
                          "description": "true skips every network connector."},
              "provider": {"type": "string", "enum": list(LOCAL_PROVIDERS), "default": "auto",
                           "description": "auto = local Ollama if it answers, else mock. Used when dry_run is false."},
          }, ["method", "input"]), _t_run_method, read_only=False),
    _tool("history", "Run history",
          "Recent runs, top signals and the week-over-week trade trend, for one method or all of them.",
          _schema({"method": {"type": "string", "description": "Optional method slug."},
                   "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20},
                   "weeks": {"type": "integer", "minimum": 1, "maximum": 104, "default": 8}}), _t_history),
    _tool("search_signals", "Search signals",
          "Search stored radar signals. Each has a 1-10 score computed in code, the reasons behind it and its evidence. "
          "Names of people listed in Form D filings are never included here.",
          _schema({"method": {"type": "string", "description": "Optional method slug."},
                   "q": {"type": "string", "description": "Text to find in the signal key."},
                   "trade": {"type": "string"},
                   "min_score": {"type": "integer", "minimum": 1, "maximum": 10},
                   "outcome": {"type": "string", "enum": _OUTCOMES},
                   "limit": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 50}}), _t_search_signals),
    _tool("weekly_brief", "Weekly brief",
          "Read-only. The one-page weekly brief for the Roll-Up Radar, built in code from the store (no model): "
          "feed coverage with gaps, new names ranked by score with reasons and evidence links, what changed on older "
          "names, filing-first finds, trades heating up against the previous ISO week, the scoreboard, and methods "
          "and limits. data.markdown is the page; quote its facts and numbers as they are. Related-person names from "
          "Form D filings are never included here. Not financial advice.",
          _schema({"method": {"type": "string", "description": "Method slug (default pe-rollup-radar)."},
                   "week": {"type": "string", "description": "ISO week like 2026-W51 (default: the week of yesterday, UTC)."},
                   "top": {"type": "integer", "minimum": 1, "maximum": 100, "default": 10}}), _t_weekly_brief),
    _tool("scoreboard", "Scoreboard",
          "Read-only. How the radar's calls turned out: pending, confirmed (with or without a proof link), false, "
          "lead times, and a hit rate only once 20 signals are decided (hit_rate is null before that: do not "
          "compute one yourself). Grouped by score version, filter version and origin.",
          _schema({"method": {"type": "string", "description": "Method slug (default pe-rollup-radar)."}}), _t_scoreboard),
    _tool("feed_ledger", "Feed ledger",
          "Read-only. The Roll-Up Radar's feed days: captured, gap (with reason and tries), recovered or pending. "
          "Status 'partial' when a recent day is an unrecovered gap.",
          _schema({"method": {"type": "string", "description": "Method slug (default pe-rollup-radar)."},
                   "lookback": {"type": "integer", "minimum": 1, "maximum": 30}}), _t_feed_ledger),
    _tool("list_approvals", "List approvals",
          "Read-only list of outbound drafts waiting for the person's review. Approvals cannot be decided "
          "through MCP, and getem never sends anything.",
          _schema({"status": {"type": "string", "enum": _APPROVAL_STATUSES}}), _t_list_approvals),
]
_BY_NAME = {t["name"]: t for t in TOOLS}

_JSON_TYPES: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
}


def _check_args(schema: dict[str, Any], args: Any) -> str | None:
    """Check tool arguments against the tool's inputSchema (the subset used here)."""
    if not isinstance(args, dict):
        return "arguments must be an object"
    props = schema["properties"]
    for name in schema["required"]:
        if name not in args:
            return f"missing argument '{name}'"
    for name, value in args.items():
        p = props.get(name)
        if p is None:
            return f"unknown argument '{name}'"
        if not _JSON_TYPES[p["type"]](value):
            return f"argument '{name}' must be {p['type']}"
        if "enum" in p and value not in p["enum"]:
            return f"argument '{name}' must be one of {p['enum']}"
        if "minimum" in p and value < p["minimum"] or "maximum" in p and value > p["maximum"]:
            return f"argument '{name}' must be between {p.get('minimum')} and {p.get('maximum')}"
    return None


def tool_list() -> list[dict[str, Any]]:
    return [{k: v for k, v in t.items() if k != "fn"} for t in TOOLS]


def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Run one tool and wrap the service envelope as an MCP tool result."""
    try:
        with contextlib.redirect_stdout(sys.stderr):  # nothing may leak onto the protocol stream
            env_ = _BY_NAME[name]["fn"](args)
    except Exception as e:  # never a traceback to the client
        env_ = service.envelope("error", None, [f"internal error: {type(e).__name__}"])
    text = json.dumps(env_, ensure_ascii=False, default=str)
    return {"content": [{"type": "text", "text": text}], "structuredContent": json.loads(text),
            "isError": not env_.get("ok", False)}


# -- JSON-RPC -------------------------------------------------------------------------

class _RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _error(id_: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _dispatch(method: str, params: Any) -> dict[str, Any]:
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise _RpcError(INVALID_PARAMS, "params must be an object")
    if method == "initialize":
        asked = params.get("protocolVersion")
        if not isinstance(asked, str):
            raise _RpcError(INVALID_PARAMS, "protocolVersion is required")
        return {"protocolVersion": asked if asked in PROTOCOL_VERSIONS else LATEST_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "getem", "title": "getem", "version": __version__},
                "instructions": INSTRUCTIONS}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": tool_list()}
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in _BY_NAME:
            raise _RpcError(INVALID_PARAMS, f"unknown tool: {name!r}" if isinstance(name, str) else "tool name is required")
        args = params.get("arguments")
        args = {} if args is None else args
        problem = _check_args(_BY_NAME[name]["inputSchema"], args)
        if problem:
            raise _RpcError(INVALID_PARAMS, f"{name}: {problem}")
        return call_tool(name, args)
    raise _RpcError(METHOD_NOT_FOUND, f"method not found: {method}")


def handle_message(msg: Any) -> dict[str, Any] | None:
    """Handle one decoded JSON-RPC message. Returns the response, or None for a
    notification or a response sent by the client."""
    if not isinstance(msg, dict):
        return _error(None, INVALID_REQUEST, "a request must be an object")
    if "method" not in msg:
        if "result" in msg or "error" in msg:
            return None  # a reply from the client: this server sends no requests, so ignore it
        return _error(msg.get("id"), INVALID_REQUEST, "method is required")
    method, has_id, id_ = msg.get("method"), "id" in msg, msg.get("id")
    if not has_id:
        return None  # a notification never gets a reply, whatever it says
    if msg.get("jsonrpc") != "2.0" or not isinstance(method, str) or isinstance(id_, (dict, list, bool)):
        return _error(id_ if isinstance(id_, (str, int, float)) and not isinstance(id_, bool) else None,
                      INVALID_REQUEST, "not a JSON-RPC 2.0 request")
    try:
        return {"jsonrpc": "2.0", "id": id_, "result": _dispatch(method, msg.get("params"))}
    except _RpcError as e:
        return _error(id_, e.code, e.message)
    except Exception as e:
        return _error(id_, INTERNAL_ERROR, f"internal error: {type(e).__name__}")


def handle_line(line: str) -> str | None:
    """One input line in, one output line (without the newline) or None out."""
    line = line.strip()
    if not line:
        return None
    try:
        msg = json.loads(line)
    except ValueError:
        return json.dumps(_error(None, PARSE_ERROR, "parse error: the line is not valid JSON"))
    if isinstance(msg, list):  # JSON-RPC batch (part of protocol 2025-03-26)
        if not msg:
            return json.dumps(_error(None, INVALID_REQUEST, "empty batch"))
        out = [r for r in (handle_message(m) for m in msg) if r is not None]
        return json.dumps(out, default=str) if out else None
    resp = handle_message(msg)
    return None if resp is None else json.dumps(resp, default=str)


def serve(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Read newline-delimited JSON-RPC from stdin until EOF. Returns 0."""
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    for stream in (stdin, stdout):
        try:  # MCP is UTF-8 whatever the locale says; in-memory test streams have no reconfigure
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):
            pass
    try:
        while True:
            line = stdin.readline()
            if not line:
                break
            out = handle_line(line)
            if out is not None:
                stdout.write(out + "\n")  # json.dumps output is ASCII and has no raw newlines
                stdout.flush()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    return 0
