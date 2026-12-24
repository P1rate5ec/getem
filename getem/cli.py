"""getem: list | describe | example | run | watch | recheck | history | signals | outcome | approve | serve |
login-link | mcp | doctor

Start here: the daily Roll-Up Radar is `getem watch pe-rollup-radar` (see docs/DAILY_RUN.md).

Every command calls getem.service; the process exit code is the service exit code:
0 ok, 1 step error, 2 usage/config error, 3 blocked by a compliance check, 4 invalid
input, 5 partial (ran, but data was missing, skipped or degraded).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from enum import IntEnum
from pathlib import Path
from typing import Any

from . import __version__, service


class Exit(IntEnum):
    OK = 0
    ERROR = 1
    USAGE = 2
    BLOCKED = 3
    INVALID = 4
    PARTIAL = 5


def _err(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)


def _json(v: Any) -> str:
    return json.dumps(v, indent=2, default=str, ensure_ascii=False)


def _fail(r: dict[str, Any]) -> int:
    for e in r["errors"]:
        _err(e)
    return int(r["exit_code"])


def _notes(r: dict[str, Any], quiet: bool = False) -> None:
    if not quiet:
        for w in r["warnings"]:
            print(f"note: {w}", file=sys.stderr)


def _dash(v: Any) -> str:
    return "—" if v is None or v == "" else str(v)


def _table(rows: list[list[Any]], head: list[str]) -> str:
    cells = [head] + [[_dash(c) for c in r] for r in rows]
    w = [max(len(r[i]) for r in cells) for i in range(len(head))]
    return "\n".join("  ".join(c.ljust(w[i]) for i, c in enumerate(r)).rstrip() for r in cells)


def _cmd_list(args) -> int:
    r = service.list_methods()
    rows = r["data"]
    if args.slugs:  # stable for scripts: every slug, registry order, nothing else
        print("\n".join(m["slug"] for m in rows))
        return 0
    if args.json:
        print(_json(rows))
        return 0
    w = max((len(m["slug"]) for m in rows), default=0)

    def line(m: dict[str, Any]) -> str:
        flag = f" [RISK: {m['risk'].upper()}]" if m["risk"] != "low" else ""
        net = " [fetches data]" if m["fetches_data"] else ""
        return f"{m['slug'].ljust(w)}  {m['verdict']:<20} {m['title']}{flag}{net}"

    top = [m for m in rows if m.get("flagship")]
    rest = [m for m in rows if not m.get("flagship")]
    if top:
        print("FLAGSHIP: the daily Roll-Up Radar")
        for m in top:
            print(line(m))
        print(f"  start here: getem watch {top[0]['slug']}   (set GETEM_CONTACT first; "
              "guide: docs/DAILY_RUN.md)\n")
        print(f"Other methods ({len(rest)})")
    for m in rest:
        print(line(m))
    print(f"\n{len(rows)} methods")
    _notes(r)
    return 0


def _cmd_describe(args) -> int:
    r = service.describe_method(args.method)
    if not r["ok"]:
        return _fail(r)
    d = r["data"]
    if args.json:
        print(_json(d))
        return 0
    print(f"{d['title']}  ({d['slug']})\n\n{d['summary']}\n")
    print(f"Verdict: {d['verdict']} - {d['verdict_why']}\nRisk level: {d['risk_level']}")
    for w in d["warnings"]:
        print(f"  ! {w}")
    print("\nInputs:")
    for f in d["inputs"]:
        req = "required" if f["required"] else f"optional, default={f['default']!r}"
        ch = f" one of {f['choices']}" if f.get("choices") else ""
        print(f"  {f['name']} ({f['type']}, {req}{ch}): {f['description']}")
        if f.get("item_schema"):
            print(f"      items: {f['item_schema']}")
    print("\nSteps:")
    for i, s in enumerate(d["steps"], 1):
        extra = f" [connector: {s['connector']}]" if s.get("connector") else ""
        extra += " [structured JSON]" if s.get("structured_output") else ""
        print(f"  {i}. [{s['kind']}] {s['name']}: {s['description']}{extra}")
    if d["compliance"]:
        print("\nCompliance checks:")
        for c in d["compliance"]:
            print(f"  - {c['id']}{' (blocking)' if c['blocking'] else ''}: {c['description']}")
    if d["excluded_features"]:
        print("\nNot implemented on purpose:")
        for x in d["excluded_features"]:
            print(f"  - {x}")
    if d.get("state_of_the_art"):
        print(f"\nState of the art (2025-2026): {d['state_of_the_art']}")
    print(f"\nStart from: getem example {d['slug']} > in.json")
    return 0


def _cmd_example(args) -> int:
    r = service.example_input(args.method, skeleton=args.skeleton)
    if not r["ok"]:
        return _fail(r)
    print(_json(r["data"]))
    return 0


def _load_input(path: str | None) -> Any:
    if not path:
        return {}
    try:
        raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise ValueError(f"cannot read input file: {e}") from e
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"input is not valid JSON: {e}") from e


def _run_signals(rec: dict[str, Any]) -> list[dict[str, Any]]:
    return service._signals_from(rec["result"])


def _emit_run(r: dict[str, Any], args) -> int:
    rec = r["data"]
    if rec is None:
        return _fail(r)
    payload = _json(rec["result"])
    fmt = getattr(args, "format", "md")
    out_dir = getattr(args, "out", None)
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        slug = rec["method"]
        (out / f"{slug}.json").write_text(payload, encoding="utf-8")
        (out / f"{slug}.md").write_text(rec["report_md"], encoding="utf-8")
        extra = ""
        sig = _run_signals(rec)
        if sig:
            (out / f"{slug}.csv").write_text(service.signals_to_csv(sig), encoding="utf-8")
            extra = " and .csv"
        print(f"{rec['status']}: wrote {out / (slug + '.md')} and .json{extra}")
    elif fmt == "json":
        print(payload)
    elif fmt == "envelope":
        print(_json(r))
    elif fmt == "csv":
        print(service.signals_to_csv(_run_signals(rec)), end="")
    else:
        print(rec["report_md"])
    quiet = getattr(args, "quiet", False)
    u = rec["result"]["run"]["usage"]
    if not quiet:
        _notes({"warnings": [w for w in r["warnings"] if w not in rec["result"].get("warnings", [])]})
        unsaved = any("run was not saved" in str(w) for w in r["warnings"])
        line = (f"[error] run {rec['run_id']} was NOT saved (result status: {rec['status']})" if unsaved
                else f"[{rec['status']}] run {rec['run_id']} saved")
        if rec["signals_stored"]:
            line += f"; {rec['signals_stored']} signal(s) stored"
        if u["llm_calls"]:
            cost = u.get("cost_usd_estimate")
            line += (f"; {rec['model']}: {u['llm_calls']} LLM call(s), {u['cached_calls']} cached, "
                     f"{u['input_tokens']}+{u['output_tokens']} tokens" + (f", ~{cost:.4f} USD" if cost else ""))
        print(line, file=sys.stderr)
    if any("run was not saved" in str(w) for w in r["warnings"]):
        return 1   # a run that could not be stored is never a success, whatever the result says
    return int(r["exit_code"])


def _cmd_run(args) -> int:
    try:
        data = _load_input(args.input)
    except ValueError as e:
        _err(str(e))
        return Exit.INVALID
    if args.no_cache:  # also bypass the connector cache
        os.environ["GETEM_NO_CACHE"] = "1"
    r = service.run_method(
        args.method, data, provider=args.provider, model=args.model, offline=args.offline,
        dry_run=args.dry_run, surface="cli", concurrency=args.concurrency, mask_emails=not args.no_mask,
        cache=not args.no_cache, max_tokens=args.max_tokens, timeout=args.timeout)
    return _emit_run(r, args)


def _show_ledger(r: dict[str, Any], as_json: bool) -> int:
    d = r["data"]
    if d is None:
        return _fail(r)
    if as_json:
        print(_json(d))
        return int(r["exit_code"])
    c = d["counts"]
    print(f"Feed days for {d['method']} up to {d['latest_expected']} (UTC), newest first: {c['captured']} captured, "
          f"{c['recovered']} recovered, {c['gap']} gap(s), {c['pending']} pending. Look-back: {d['lookback_days']} day(s).")
    if d["days"]:
        print(_table([[x["feed_date"], str(x["status"]).upper() if x["status"] == "gap" else x["status"],
                       _dash(x["count"]), x["attempts"], _dash(x["last_tried_at"]), _dash(x["run_id"]),
                       _dash(str(x["reason"])[:110] if x["reason"] else None)] for x in d["days"]],
                     ["FEED DAY", "STATUS", "NAMES", "TRIES", "LAST TRIED (UTC)", "RUN", "REASON / NOTE"]))
    print(f"ledger: {d['ledger_file']}\narchive: {d['archive_dir']}")
    _notes(r, False)
    return int(r["exit_code"])


def _cmd_watch(args) -> int:
    if args.gaps:
        return _show_ledger(service.feed_ledger(args.method, lookback=args.lookback), args.json)
    data = None
    if args.input:
        try:
            data = _load_input(args.input)
        except ValueError as e:
            _err(str(e))
            return Exit.INVALID
        if args.save:
            s = service.set_watch_input(args.method, data, surface="cli")
            if not s["ok"]:
                return _fail(s)
            print(f"saved watch input for {s['data']['method']}", file=sys.stderr)
    kw = dict(offline=args.offline, data=data, provider=args.provider, model=args.model, dry_run=args.dry_run)

    def show(r: dict[str, Any]) -> None:
        rec = r["data"]
        if rec is None:
            _fail(r)
            return
        _notes(r, args.quiet)
        sig = sorted(_run_signals(rec), key=lambda s: -int(s.get("score") or 0))
        print(f"[{r['status']}] {rec['method']} run {rec['run_id']} at {rec['started_at']}: "
              f"{rec['signals_stored']} signal(s) stored")
        outs = {st["name"]: st.get("output") for st in rec["result"].get("steps", [])
                if isinstance(st.get("output"), dict)}
        feed, radar = outs.get("feed"), outs.get("radar") or {}
        for row in (rec.get("replay") or {}).get("days") or []:
            print(f"replay: {row['feed_date']} from {row['from']} ({row['file']}): run {_dash(row['run_id'])} "
                  f"[{row['run_status']}], {row['scanned']} names, {row['signals_stored']} signal(s)"
                  + (f", kept as {row['kept_as']}" if row.get("kept_as") else ""))
        cu = rec.get("catch_up")
        if cu:
            for row in cu["days"]:
                print(f"day {row['feed_date']}: {str(row['ledger_status']).upper() if row['ledger_status'] == 'gap' else row['ledger_status']}"
                      f" — run {_dash(row['run_id'])} [{row['run_status']}], {row['signals_stored']} signal(s)"
                      + (", downloaded" if row["downloaded"] else "")
                      + (f" — {str(row['reason'])[:200]}" if row.get("reason") else ""))
            if cu["gaps_in_window"]:
                print(f"GAPS (unrecovered, last {cu['lookback_days']} day(s)): {', '.join(cu['gaps_in_window'])}")
        if feed is not None:
            if feed.get("status") == "ok":
                print(f"feed: {_dash(feed.get('source'))} for {_dash(feed.get('feed_date'))}, "
                      f"{radar.get('scanned', feed.get('total', 0))} names scanned, {radar.get('flagged', 0)} flagged")
            else:
                print(f"feed: {str(feed.get('status')).upper()} — {feed.get('note')}")
        if sig:
            print(_table([[s.get("score"), s.get("key"), s.get("trade"), s.get("first_seen")] for s in sig[:15]],
                         ["SCORE", "KEY", "TRADE", "FIRST SEEN"]))
        for e in r["errors"]:
            _err(e)

    if args.replay:
        r = service.replay(args.method, args.replay, feed_date=args.feed_date, keep=args.keep,
                           provider=args.provider, model=args.model, dry_run=args.dry_run)
        show(r)
        return int(r["exit_code"])
    if args.feed_date or args.keep:
        _err("--feed-date and --keep go with --replay")
        return Exit.USAGE
    kw["lookback"] = args.lookback
    if args.every:
        from . import watch as watch_mod
        try:
            return watch_mod.run_forever(args.method, args.every, on_result=show, **kw)
        except KeyboardInterrupt:
            return 0
    r = service.watch(args.method, **kw)
    show(r)
    return int(r["exit_code"])


def _cmd_history(args) -> int:
    r = service.history(args.method, limit=args.limit, weeks=args.weeks)
    if not r["ok"]:
        return _fail(r)
    d = r["data"]
    if args.json:
        print(_json(d))
        return 0
    print(f"Runs{' for ' + d['method'] if d['method'] else ''} (latest first)")
    if d["runs"]:
        print(_table([[x["started_at"], x["method"], x["status"], x["provider"],
                       "offline" if x["offline"] else "online", x["surface"], x["run_id"]] for x in d["runs"]],
                     ["STARTED (UTC)", "METHOD", "STATUS", "PROVIDER", "NET", "SURFACE", "RUN"]))
    else:
        print("  — no runs stored yet")
    print("\nTop signals")
    if d["top_signals"]:
        print(_table([[s["score"], s["key"], s["trade"], s["first_seen"], s["last_seen"], s["outcome"]]
                      for s in d["top_signals"]],
                     ["SCORE", "KEY", "TRADE", "FIRST SEEN", "LAST SEEN", "OUTCOME"]))
    else:
        print("  — none")
    print(f"\nTrades by week (last {args.weeks} week(s) with data)")
    trend = d["trade_trend"]
    if trend:
        weeks = sorted({t["iso_week"] for t in trend})
        trades = sorted({t["trade"] for t in trend},
                        key=lambda tr: (-sum(t["count"] for t in trend if t["trade"] == tr), tr))
        cell = {(t["trade"], t["iso_week"]): t["count"] for t in trend}
        # CHANGE is the latest week against the ISO week right before it, and only that week:
        # when there is no data for it the cell is "—", never a number across a gap.
        change: dict[str, list[int]] = {}
        for c in d.get("trade_change") or []:
            if c["iso_week"] == weeks[-1]:
                change.setdefault(c["trade"], []).extend([] if c["change"] is None else [c["change"]])
        rows = []
        for tr in trades:
            vals = [cell.get((tr, w)) for w in weeks]
            delta = f"{sum(change[tr]):+d}" if change.get(tr) else None
            rows.append([tr] + [v if v is not None else 0 for v in vals] + [delta])
        print(_table(rows, ["TRADE"] + weeks + ["CHANGE"]))
    else:
        print("  — none")
    return 0


def _cmd_signals(args) -> int:
    if args.history:
        r = service.signal_history(args.history)
        if not r["ok"]:
            return _fail(r)
        print(_json(r["data"]))
        return 0
    if args.export:
        return _export_signals(args)
    if args.out:
        _err("-o/--out goes with --export csv|json")
        return Exit.USAGE
    r = service.search_signals(args.method, q=args.query, trade=args.trade, min_score=args.min_score,
                               outcome=args.outcome, limit=args.limit or 50, include_people=args.include_people)
    if not r["ok"]:
        return _fail(r)
    if args.format == "json":
        print(_json(r["data"]))
    elif args.format == "csv":
        print(service.signals_to_csv(r["data"]), end="")
    elif r["data"]:
        print(_table([[s["score"], s["key"], s["trade"], s["first_seen"], s["outcome"], s["signal_id"]]
                      for s in r["data"]], ["SCORE", "KEY", "TRADE", "FIRST SEEN", "OUTCOME", "SIGNAL"]))
    else:
        print("— no signals")
    return 0


def _write_or_print(text: str, out: str | None) -> bool:
    """Print text, or write it to a file. False (with an error) when the file cannot be written."""
    if not out:
        print(text, end="" if text.endswith("\n") else "\n")
        return True
    try:
        Path(out).write_text(text, encoding="utf-8")
    except OSError as e:
        _err(f"cannot write {out}: {e.strerror or e}")
        return False
    print(f"wrote {out}", file=sys.stderr)
    return True


def _export_signals(args) -> int:
    """getem signals --export csv|json: the fixed, versioned export layout (all matching
    signals up to 1000 unless --limit says otherwise)."""
    filters = dict(q=args.query, trade=args.trade, min_score=args.min_score, outcome=args.outcome,
                   limit=args.limit or 1000, include_people=args.include_people)
    if args.export == "csv":
        r = service.signals_csv(args.method, **filters)
        text = r["data"]["csv"] if r["ok"] else None
    else:
        r = service.signals_export(args.method, **filters)
        text = _json(r["data"]) + "\n" if r["ok"] else None
    if text is None:
        return _fail(r)
    if not _write_or_print(text, args.out):
        return Exit.ERROR
    _notes(r)
    return int(r["exit_code"])


def _cmd_brief(args) -> int:
    r = service.weekly_brief(args.method, week=args.week, top=args.top, include_people=args.include_people)
    if not r["ok"]:
        return _fail(r)
    text = r["data"]["markdown"] if args.format == "md" else _json(r["data"]) + "\n"
    if not _write_or_print(text, args.out):
        return Exit.ERROR
    _notes(r)
    return int(r["exit_code"])


def _cmd_scoreboard(args) -> int:
    from . import brief
    r = service.scoreboard(args.method)
    if not r["ok"]:
        return _fail(r)
    if args.json:
        print(_json(r["data"]))
        return int(r["exit_code"])
    print(f"Scoreboard for {r['data']['method'] or 'all methods'}")
    print(re.sub(r"\\(.)", r"\1", "\n".join(brief.scoreboard_md(r["data"]))))  # drop Markdown escapes
    _notes(r)
    return int(r["exit_code"])


def _cmd_outcome(args) -> int:
    r = service.record_outcome(args.signal_id, args.outcome, args.note, surface="cli",
                               confirmed_on=args.date, proof_url=args.proof)
    if not r["ok"]:
        return _fail(r)
    d = r["data"]
    line = f"{d['key']}: outcome set to {d['outcome']}"
    if d["outcome"] == "confirmed":
        line += (f"; announced {_dash(d['confirmed_on'])}, lead time "
                 + (f"{d['lead_days']} day(s)" if d["lead_days"] is not None else "—")
                 + f", proof {_dash(d['proof_url'])}")
    print(line)
    _notes(r)
    return 0


def _cmd_recheck(args) -> int:
    r = service.recheck_form_d(args.method, limit=args.limit, offline=args.offline, surface="cli")
    d = r["data"]
    if d is None:
        return _fail(r)
    if args.json:
        print(_json(r))
        return int(r["exit_code"])
    print(f"[{r['status']}] Form D re-check for {d['method']} as of {d['as_of']}: {d['pending']} pending signal(s), "
          f"{d['due']} due, {d['checked']} checked, {len(d['updated'])} updated, {d['remaining']} left for the next run")
    rows = [[u["key"], u["first_seen"], f["filed"], f["days_after_first_seen"], f["match_kind"], f["entity"],
             f"{u['score_before']} -> {u['score_after']}"] for u in d["updated"] for f in u["filings"]]
    if rows:
        print(_table(rows, ["KEY", "FIRST SEEN", "FORM D FILED", "DAYS AFTER", "MATCH", "FILER", "SCORE"]))
    for k, v in d["sources_down"].items():
        print(f"SOURCE DOWN: {k}: {v}")
    _notes(r, args.quiet)
    return int(r["exit_code"])


def _cmd_approve(args) -> int:
    if not args.approval_id:
        r = service.list_approvals(None if args.all else "pending")
        if not r["ok"]:
            return _fail(r)
        if args.json:
            print(_json(r["data"]))
        elif r["data"]:
            print(_table([[a["approval_id"], a["status"], a["kind"], a["payload"].get("method"),
                           a["created_at"], a["expires_at"]] for a in r["data"]],
                         ["APPROVAL", "STATUS", "KIND", "METHOD", "CREATED (UTC)", "EXPIRES (UTC)"]))
            print("\nShow one: getem approve <id> --show   Decide: getem approve <id> [--reject] [--note TEXT]")
        else:
            print("— nothing is waiting for approval")
        return 0
    if args.show:
        r = service.list_approvals(None)
        hit = [a for a in r["data"] if a["approval_id"] == args.approval_id]
        if not hit:
            _err(f"unknown approval '{args.approval_id}'")
            return Exit.USAGE
        print(_json(hit[0]))
        return 0
    r = service.decide_approval(args.approval_id, "reject" if args.reject else "approve", args.note, surface="cli")
    if not r["ok"]:
        return _fail(r)
    print(f"{r['data']['approval_id']}: {r['data']['status']}")
    _notes(r)
    return 0


def _cmd_serve(args) -> int:
    from . import api
    return int(api.serve(port=args.port, quiet=args.quiet) or 0)


def _cmd_login_link(args) -> int:
    """Ask a running `getem serve` for a fresh one-time browser login link. Uses the local
    bearer token from GETEM_HOME to call POST /api/login-link on 127.0.0.1 (never through a
    proxy) and prints only the link: the token itself is never printed."""
    import http.client
    from . import api
    port = int(args.port)
    if not 0 < port < 65536:
        _err("--port must be 1-65535")
        return Exit.USAGE
    try:  # read, never create: a token that does not exist yet means no server has run here
        token = api.token_path().read_text(encoding="utf-8").strip()
    except OSError:
        token = ""
    if not token:
        _err(f"no API token in {api.token_path().parent}: start the server with 'getem serve' "
             "(it prints a login link itself); use the same GETEM_HOME for both")
        return Exit.USAGE
    host = f"{api.BIND_HOST}:{port}"
    try:
        con = http.client.HTTPConnection(api.BIND_HOST, port, timeout=10)
        con.request("POST", "/api/login-link", body=b"{}", headers={
            "Host": host, "Authorization": f"Bearer {token}", "Content-Type": "application/json",
            "Accept": "application/json", "User-Agent": f"getem/{__version__} login-link"})
        res = con.getresponse()
        raw = res.read(65536)
        con.close()
    except OSError as e:
        _err(f"no getem server answered on http://{host} ({e.strerror or type(e).__name__}). "
             "Start it with 'getem serve' (or pass --port)")
        return Exit.ERROR
    try:
        env_ = json.loads(raw.decode("utf-8"))
    except ValueError:
        env_ = None
    url = ((env_ or {}).get("data") or {}).get("url") if isinstance(env_, dict) else None
    if res.status != 200 or not isinstance(url, str) or not url.startswith(f"http://{host}/login?code="):
        if res.status == 401:
            _err(f"the server on {host} refused this computer's token: it was probably started with a "
                 "different GETEM_HOME")
        else:
            why = "; ".join((env_ or {}).get("errors") or []) if isinstance(env_, dict) else ""
            _err(f"the server on {host} did not make a login link (HTTP {res.status}){': ' + why if why else ''}")
        return Exit.ERROR
    ttl = (env_.get("data") or {}).get("expires_in_s")
    if args.json:
        print(_json({"url": url, "expires_in_s": ttl}))
    else:
        print(url)
        mins = f"{int(ttl) // 60} minutes" if isinstance(ttl, int) else "a few minutes"
        print(f"one-time login link: open it in your browser; it works once, within {mins}. Keep it private.",
              file=sys.stderr)
    return 0


def _cmd_mcp(args) -> int:
    from . import mcp_server
    return int(mcp_server.serve() or 0)


def _radar_readiness(d: dict[str, Any]) -> list[str]:
    """The doctor's first block: is the daily Roll-Up Radar ready, in plain words.
    Read-only: it reads the store and the feed ledger and changes nothing."""
    radar = service.FLAGSHIP
    out = [f"Roll-Up Radar ({radar}) readiness"]
    todo: list[str] = []

    def item(ok: bool | None, text: str) -> None:
        out.append(f"  [{'ok' if ok else ('--' if ok is None else '!!')}] {text}")

    env_set = d.get("env") or {}
    if env_set.get("GETEM_CONTACT"):
        item(True, "GETEM_CONTACT is set (sent to sec.gov only, for SEC EDGAR Form D lookups)")
    else:
        item(False, "GETEM_CONTACT is not set: Form D lookups and the filing-first search are skipped "
                    "(\"not checked\"), so scores stay low")
        todo.append('export GETEM_CONTACT="Your Name you@example.com"')
    if env_set.get("GETEM_OFFLINE"):
        item(False, "GETEM_OFFLINE is set: the daily job cannot fetch the live feed (every run is a gap)")
        todo.append("unset GETEM_OFFLINE for the scheduled job")
    try:
        led = service.feed_ledger(radar)
    except Exception as e:  # doctor must never crash on a damaged ledger
        led = service.envelope("error", None, [f"{type(e).__name__}: {e}"])
    v = led.get("data")
    if not v:
        item(False, "feed ledger could not be read: " + "; ".join(led.get("errors") or ["unknown error"]))
    else:
        kept = [x for x in v["days"] if x["status"] in ("captured", "recovered")]
        if kept:
            last = kept[0]
            item(True, f"last captured feed day: {last['feed_date']} ({_dash(last['count'])} names); "
                       f"latest expected: {v['latest_expected']}")
        else:
            item(None if not v["days"] or not any(x["recorded"] for x in v["days"]) else False,
                 "no live feed day captured yet (the first real run is: getem watch " + radar + ")")
            todo.append(f"getem watch {radar}")
        gaps = sorted(v.get("gaps_in_window") or [])
        if gaps:
            item(False, f"unrecovered gaps in the last {v['lookback_days']} day(s): {', '.join(gaps)} "
                        f"(details: getem watch {radar} --gaps)")
        older = [x["feed_date"] for x in v["days"] if x["status"] == "gap" and not x["in_window"]]
        if older:
            item(False, f"{len(older)} older day(s) are permanent gaps (the free list no longer has them)")
        pending = [x["feed_date"] for x in v["days"] if x["status"] == "pending"]
        if len(pending) > 1:
            item(False, f"{len(pending)} day(s) waiting to be fetched: is the daily job scheduled? "
                        "(docs/DAILY_RUN.md)")
        if not gaps and kept:
            item(True, "no gaps in the look-back window")
    try:
        runs = service.history(radar, limit=1)["data"]["runs"]
    except Exception:
        runs = []
    if runs:
        x = runs[0]
        item(x["status"] == "ok", f"last radar run: {x['started_at']} [{x['status']}]"
                                  + (" OFFLINE (sample or file, not live)" if x.get("offline") else "")
                                  + f" via {x.get('surface')}")
    else:
        item(None, "no radar run stored yet")
    loose = (d.get("permissions") or {}).get("loose") or []
    if loose:
        item(False, f"{len(loose)} data file(s) readable by other users (see the notes below; "
                    "getem serve tightens them, or chmod go-rwx)")
    else:
        item(True, "data folder permissions: owner-only")
    s = d.get("store") or {}
    if not s.get("ok"):
        item(False, f"store cannot be opened: {s.get('error')}")
    p = (d.get("providers") or {}).get("ollama") or {}
    item(True if p.get("reachable") else None,
         "Ollama is running: the optional summary is written by your local model" if p.get("reachable") else
         "Ollama is not running: the scan and scores are unaffected; only the optional summary is a "
         "placeholder (mock)")
    out.append("  data folder: " + str(d.get("home")))
    if todo:
        out.append("  next: " + "  then  ".join(todo))
    return out


def _cmd_doctor(args) -> int:
    r = service.doctor()
    d = r["data"]
    if args.json:
        print(_json(r))
        return int(r["exit_code"])
    p = d["providers"]
    print(f"getem {d['version']} on Python {d['python']}\n")
    for ln in _radar_readiness(d):
        print(ln)
    print("\nDetails")
    print(f"methods: {d['methods']}; plugin files: {d['plugin_files'] or 'none'}")
    for f in d["plugin_failures"]:
        print(f"  plugin failure: {f}")
    print(f"provider for --provider auto: {p['auto_resolves_to']}")
    o = p["ollama"]
    print(f"  ollama: {'reachable' if o['reachable'] else 'not reachable'} at {o['url']} (model {o['model']})")
    print("  mock: always available (offline dry run)")
    c = p["cloud"]
    print(f"  cloud ({', '.join(c['explicit_only'])}): only with --provider or GETEM_ALLOW_CLOUD=1 "
          f"(currently {'on' if c['allowed_in_auto'] else 'off'}); never required")
    for k, v in d["env"].items():
        print(f"  {k}: {'set' if v else 'not set'}")
    s = d["store"]
    if s.get("ok"):
        n = s["counts"]
        print(f"store: {s['path']} (schema v{s['schema_version']}; {n['runs']} runs, {n['signals']} signals, "
              f"{n['approvals']} approvals)")
    else:
        print(f"store: {s['path']} FAILED: {s.get('error')}")
    print(f"cache: {d['cache']['dir']} ({'enabled' if d['cache']['enabled'] else 'disabled'})")
    print(f"connectors ({len(d['connectors'])}): {', '.join(d['connectors'])}")
    print("optional extras: " + "; ".join(
        f"{m}: {'installed' if x['installed'] else 'not installed (' + x['install'] + ')'}"
        for m, x in d["extras"].items()))
    sk = d["skills_dir"]
    print(f"skills: {sk['path']} ({'found' if sk['found'] else 'not found'})")
    print("spec lint: " + ("ok" if d["lint"]["ok"] else f"{len(d['lint']['problems'])} problem(s)"))
    for x in d["lint"]["problems"]:
        print(f"  {x}")
    _notes(r)
    return int(r["exit_code"])


def _run_flags(a: argparse.ArgumentParser) -> None:
    a.add_argument("--provider", default=None,
                   help="auto (default: local Ollama if reachable, else mock) | ollama | mock | anthropic | openai")
    a.add_argument("--model", help="model id, e.g. qwen3 for Ollama")
    a.add_argument("--offline", action="store_true", help="never call public-data connectors")
    a.add_argument("--dry-run", action="store_true", help="force the mock provider (no model is called)")
    a.add_argument("--quiet", "-q", action="store_true")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="getem", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"getem {__version__}")
    p.add_argument("-v", "--verbose", action="store_true", help="show tracebacks")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("list", help="list the methods")
    a.add_argument("--json", action="store_true")
    a.add_argument("--slugs", action="store_true", help="print only the slugs, one per line")
    a.set_defaults(fn=_cmd_list)

    a = sub.add_parser("describe", help="show a method's inputs, steps and risks")
    a.add_argument("method")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_describe)

    a = sub.add_parser("example", help="print a starter input file for a method")
    a.add_argument("method")
    a.add_argument("--skeleton", action="store_true", help="empty skeleton instead of the worked example")
    a.set_defaults(fn=_cmd_example)

    a = sub.add_parser("run", help="run a method and store the run")
    a.add_argument("method")
    a.add_argument("--input", "-i", help="JSON input file, or - for stdin")
    _run_flags(a)
    a.add_argument("--max-tokens", type=int, default=8000, help="max output tokens per LLM step")
    a.add_argument("--timeout", type=float, default=180, help="seconds per LLM request")
    a.add_argument("--concurrency", type=int, default=4, help="parallel independent LLM steps")
    a.add_argument("--no-cache", action="store_true", help="bypass the on-disk caches")
    a.add_argument("--no-mask", action="store_true", help="send emails to the model unmasked")
    a.add_argument("--format", choices=["md", "json", "csv", "envelope"], default="md",
                   help="md report (default), result JSON, signals CSV, or the service envelope")
    a.add_argument("--out", help="directory to write <slug>.md, <slug>.json (and .csv when there are signals)")
    a.set_defaults(fn=_cmd_run)

    a = sub.add_parser("watch", help="one scheduled radar run (or repeat with --every)")
    a.add_argument("method")
    a.add_argument("--input", "-i", help="JSON input file to use instead of the saved or bundled one")
    a.add_argument("--save", action="store_true", help="with --input: save it as this method's watch input")
    a.add_argument("--every", type=float, metavar="HOURS", help="keep running and repeat every N hours (min 1)")
    a.add_argument("--lookback", type=int, metavar="DAYS",
                   help="pe-rollup-radar: how many feed days back to look for missed days and fetch them, oldest "
                        "first (default 7, or GETEM_NRD_LOOKBACK_DAYS; max 30). WhoisDS keeps only a few days of "
                        "free lists, so a day missed for longer stays a gap in the ledger")
    a.add_argument("--gaps", action="store_true",
                   help="pe-rollup-radar: print the feed ledger (every expected day: captured, gap with reason and "
                        "tries, recovered, pending) and exit; exit code 5 when a recent day is an unrecovered gap")
    a.add_argument("--json", action="store_true", help="with --gaps: print the ledger as JSON")
    a.add_argument("--replay", metavar="FILE|DATE|FIRST..LAST|all",
                   help="pe-rollup-radar: scan again, fully offline, a dated domain file (text, .gz or .zip), a kept "
                        "day (YYYY-MM-DD), a range of kept days or all kept days; each day is its own stored run, "
                        "dated with its feed day and labelled as a replay")
    a.add_argument("--feed-date", metavar="YYYY-MM-DD",
                   help="with --replay FILE: the day the file is for (default: the date in the file name)")
    a.add_argument("--keep", action="store_true",
                   help="with --replay FILE: also keep the file in the feed archive and mark that day captured "
                        "(or recovered) in the ledger")
    _run_flags(a)
    a.set_defaults(fn=_cmd_watch)

    a = sub.add_parser("history", help="stored runs, top signals and the weekly trade trend")
    a.add_argument("method", nargs="?")
    a.add_argument("--weeks", type=int, default=8)
    a.add_argument("--limit", type=int, default=20)
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_history)

    a = sub.add_parser("signals", help="search stored signals")
    a.add_argument("method", nargs="?")
    a.add_argument("--query", "-q")
    a.add_argument("--trade")
    a.add_argument("--min-score", type=int)
    a.add_argument("--outcome", choices=["pending", "confirmed", "false"])
    a.add_argument("--limit", type=int, default=None, help="most signals to list (default 50; with --export 1000)")
    a.add_argument("--format", choices=["table", "json", "csv"], default="table")
    a.add_argument("--export", choices=["csv", "json"],
                   help="the fixed, versioned export layout (CSV columns / JSON {layout_version, fields, signals})")
    a.add_argument("-o", "--out", metavar="FILE", help="with --export: write to FILE instead of printing")
    a.add_argument("--history", metavar="SIGNAL_ID",
                   help="print one signal with its score history and outcome history (JSON)")
    a.add_argument("--include-people", action="store_true",
                   help="with --format json or --export json: keep the names of people listed in public "
                        "Form D filings (left out by default)")
    a.set_defaults(fn=_cmd_signals)

    a = sub.add_parser("brief", help="the one-page weekly brief (Markdown or JSON), built from the store")
    a.add_argument("method", nargs="?", default="pe-rollup-radar")
    a.add_argument("--week", metavar="YYYY-Www", help="ISO week, e.g. 2026-W51 (default: the week of yesterday, UTC)")
    a.add_argument("--format", choices=["md", "json"], default="md")
    a.add_argument("-o", "--out", metavar="FILE", help="write the brief to FILE instead of printing it")
    a.add_argument("--top", type=int, default=10, help="most new names and filing-first finds to list (1-100)")
    a.add_argument("--include-people", action="store_true",
                   help="also print related-person names from public Form D filings (left out by default)")
    a.set_defaults(fn=_cmd_brief)

    a = sub.add_parser("scoreboard", help="how the radar's calls turned out: counts, lead times, hit rate")
    a.add_argument("method", nargs="?", default="pe-rollup-radar")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_scoreboard)

    a = sub.add_parser("outcome", help="record what happened to a signal")
    a.add_argument("signal_id")
    a.add_argument("outcome", choices=["pending", "confirmed", "false"])
    a.add_argument("--note")
    a.add_argument("--date", metavar="YYYY-MM-DD", help="date of the first public announcement (with 'confirmed')")
    a.add_argument("--proof", metavar="URL", help="http(s) link that proves the outcome")
    a.set_defaults(fn=_cmd_outcome)

    a = sub.add_parser("recheck", help="re-check stored pending radar signals for a Form D filed since they were first seen")
    a.add_argument("method", nargs="?", default="pe-rollup-radar")
    a.add_argument("--limit", type=int, default=25, help="most signals to re-check in this run (the rest are next in line)")
    a.add_argument("--offline", action="store_true", help="make no SEC calls (reports partial: nothing was checked)")
    a.add_argument("--json", action="store_true")
    a.add_argument("--quiet", "-q", action="store_true")
    a.set_defaults(fn=_cmd_recheck)

    a = sub.add_parser("approve", help="review outbound drafts (nothing is ever sent by getem)")
    a.add_argument("approval_id", nargs="?", help="omit to list what is pending")
    a.add_argument("--reject", action="store_true")
    a.add_argument("--note")
    a.add_argument("--show", action="store_true", help="print the draft instead of deciding")
    a.add_argument("--all", action="store_true", help="list every approval, not only pending ones")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_approve)

    a = sub.add_parser("serve", help="local web UI and JSON API on 127.0.0.1")
    a.add_argument("--port", type=int, default=8765)
    a.add_argument("--quiet", "-q", action="store_true")
    a.set_defaults(fn=_cmd_serve)

    a = sub.add_parser("login-link", help="print a fresh one-time browser login link for a running 'getem serve'")
    a.add_argument("--port", type=int, default=8765, help="the port 'getem serve' listens on (default 8765)")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_login_link)

    a = sub.add_parser("mcp", help="stdio MCP server")
    a.set_defaults(fn=_cmd_mcp)

    a = sub.add_parser("doctor", help="check providers, store, connectors, extras and specs")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=_cmd_doctor)

    args = p.parse_args(argv)
    try:
        return int(args.fn(args))
    except BrokenPipeError:
        return 0
    except Exception as e:
        if args.verbose:
            raise
        _err(f"{type(e).__name__}: {e} (rerun with -v for a traceback)")
        return Exit.ERROR


if __name__ == "__main__":
    sys.exit(main())
