"""Method #30: Roll-Up Radar: spot private-equity roll-ups from new trade domain names

Built for getem from the reel of Dec 17, 2026 (https://www.instagram.com/reel/DhDdkdWy6JH/);
notes in docs/Rollup_Radar_Reel_and_Proposal.md. Unlike methods 1-29 this module was written
by hand: the filter and the score live in _rollup.py, the data sources in connectors/rollup.py.

Steps: feed (load the day's new names) -> candidates (filter in code) -> evidence (RDAP,
site, certificates, Form D: supplied or looked up) -> filings (filing-first Form D search,
its own signals) -> radar (score 1-10 in code, publish signals) -> shortlist (compact table) -> summary (optional LLM, words only).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..core.base import Tool
from ..core.env import repo_root
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec
from . import _rollup as R

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
MAX_FILE_BYTES = 60 * 1024 * 1024
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_FEED_KEY = "_rollup_feed_domains"   # private context slot: the full name list is not put in the report
_NEAR_KEY = "_rollup_near_misses"    # private context slot: near misses are printed once, by the radar step


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_nrd_file(nrd_file: str) -> tuple[Path | None, str]:
    """Find a local domain list: as given (absolute or relative to the current folder),
    then under the getem checkout, then the copy bundled in getem/data with the same file name."""
    p = Path(str(nrd_file)).expanduser()
    tries = [(p, "as given")] if p.is_absolute() else [(Path.cwd() / p, "current folder"), (repo_root() / p, "getem folder")]
    tries.append((DATA_DIR / p.name, "bundled copy"))
    for cand, where in tries:
        try:
            if cand.is_file():
                return cand, where
        except OSError:
            continue
    return None, ""


def _by_domain(rows: Any) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get("domain"):
            out.setdefault(str(r["domain"]).strip().lower(), []).append(r)
    return out


OPTIONAL_SOURCES = frozenset({"cert_transparency"})


class PeRollupRadarTool(Tool):
    spec = ToolSpec(
        slug='pe-rollup-radar',
        title='Roll-Up Radar: spot private-equity roll-ups from new trade domain names',
        method='Daily new-domain feed, trade + group/partners filter, RDAP and SEC Form D checks, scored 1-10',
        summary=("Pull every newly registered domain each day, keep the .com names that pair a local trade with "
                 "'group', 'partners', 'holdings', 'alliance' or 'brands' (like 'Texas roofing group'), check the "
                 "registration date, whether a site is up, and whether a fund with that name or its initials "
                 "recently filed a Form D with the SEC. Score each name 1-10 for 'a roll-up may be starting' "
                 "and track which trades keep showing up week over week."),
        inputs=(
            InputField('acknowledge_not_advice', type='bool',
                       description='Confirm you understand this is research, not investment or trading advice.'),
            InputField('source', description="Where the day's names come from: 'auto' (live feed when online, else nrd_file), 'feed' (live only) or 'file' (nrd_file only).",
                       required=False, default='auto', choices=('auto', 'feed', 'file')),
            InputField('nrd_file', description='Path to a local newly-registered-domain list, one domain per line: plain text, .gz or .zip. Give feed_date with it (or put the date in the file name) and the run is treated as that day.',
                       required=False, role='config'),
            InputField('feed_date', description='Date of the feed, YYYY-MM-DD (default: yesterday for the live feed, or the date in the file name).',
                       required=False, role='config'),
            InputField('replay', type='bool', description='Mark this run as a replay of a kept or old dated list (set by "getem watch pe-rollup-radar --replay"). The run and its signals are labelled as a replay.',
                       required=False, default=False, role='config'),
            InputField('domains', type='list', description='Domain names supplied directly (skips the feed and the file).',
                       required=False, default=[], role='corpus'),
            InputField('trades', type='dict', description='Replace the trade keyword map: {"roofing": ["roofing", "roofer"], ...}.',
                       required=False, default={}),
            InputField('suffixes', type='list', description='Replace the suffix words (default: group, partners, holdings, alliance, brands, collective, companies, centers, clinics, hospitals).',
                       required=False, default=[], role='config'),
            InputField('rdap_records', type='list', description='Registration facts you already have: [{domain, registered, registrar}].',
                       required=False, default=[], role='corpus',
                       item_schema={'domain': 'str', 'registered?': 'str', 'registrar?': 'str', 'source_url?': 'str'}),
            InputField('site_checks', type='list', description='Site checks you already have: [{domain, status, final_url, parked}].',
                       required=False, default=[], role='corpus',
                       item_schema={'domain': 'str', 'status?': 'int', 'final_url?': 'str', 'parked?': 'bool', 'source_url?': 'str'}),
            InputField('form_d_filings', type='list', description='SEC Form D filings you already found: [{entity, filed, domain, amount, url, matched_on}].',
                       required=False, default=[], role='corpus',
                       item_schema={'entity': 'str', 'filed': 'str', 'domain?': 'str', 'amount?': 'number', 'url?': 'str', 'matched_on?': 'str'}),
            InputField('pe_signals', type='list', description='Private-equity or investment-banking background signals you found yourself: [{domain, note, source_url}]. Counted only when supplied here.',
                       required=False, default=[], role='corpus',
                       item_schema={'domain': 'str', 'note': 'str', 'source_url?': 'str'}),
            InputField('check_limit', type='int', description='Most flagged names to look up live per run, the most platform-shaped first (0 = no live lookups).',
                       required=False, default=25),
            InputField('min_score', type='int', description='Only publish signals at or above this score (1-10).',
                       required=False, default=1),
            InputField('filing_first', description="Filing-first search: look for recent Form D filings by trade and platform words, not only for names from the domain feed. 'auto' runs it on live-feed runs when GETEM_CONTACT is set; 'on' always (online); 'off' never.",
                       required=False, default='auto', choices=('auto', 'on', 'off')),
            InputField('filing_days', type='int', description='Filing-first search window: Form D filings from this many days up to the feed date.',
                       required=False, default=30),
        ),
        steps=(
            Step(
                'feed',
                kind='gather',
                description="Load the day's newly registered domain names (live feed, local file, or your list).",
                source_hint='the WhoisDS free daily newly-registered-domain list, or a local copy passed as nrd_file'),
            Step(
                'candidates',
                kind='analyze',
                description='Keep .com names with a trade word followed by a suffix word (or a generic platform phrase), mark each platform- or shop-shaped, and explain every near miss.'),
            Step(
                'evidence',
                kind='gather',
                description='For each flagged name: RDAP registration, site status, certificates and Form D filings (yours, or looked up).',
                source_hint='RDAP (rdap.verisign.com), SEC EDGAR full-text search (needs GETEM_CONTACT), Cert Spotter'),
            Step(
                'filings',
                kind='gather',
                description='Filing-first: recent Form D filings by filers whose name pairs a trade with a platform word, filtered and scored in code.',
                source_hint='SEC EDGAR full-text search for Form D (needs GETEM_CONTACT)'),
            Step(
                'radar',
                kind='analyze',
                description='Score each flagged name 1-10 in code, with the reasons, and publish the signals.'),
            Step(
                'shortlist',
                kind='analyze',
                description='A compact table of the scored names for reading and for the summary.'),
            Step(
                'summary',
                kind='llm',
                description='Optional plain-language summary of the scored table. It cannot change a score.',
                requires=('shortlist',),
                max_tokens=700,
                prompt=('Summarise this Roll-Up Radar run for a busy reader in plain language.\n'
                        '\n'
                        'Feed date: {{shortlist.feed_date}}\n'
                        'Names scanned: {{shortlist.scanned}}; flagged: {{shortlist.flagged}}\n'
                        'Scored table (computed in code): {{shortlist.rows}}\n'
                        'Trades seen today: {{shortlist.trade_counts}}\n'
                        '\n'
                        'Rules:\n'
                        '- The scores and reasons were computed in code. Do not change, re-rank or re-score anything; '
                        'repeat each score exactly as given.\n'
                        '- Say what was checked and what was "not checked" for each name. Do not fill gaps or guess.\n'
                        '- Do not name or guess the people behind a domain. Registrant identity is redacted and stays that way.\n'
                        '- No investment, trading or acquisition advice. A new domain name is a weak hint, not a deal.\n'
                        '- If nothing was flagged, say so in one sentence.\n'
                        '- End with two or three things the reader could verify by hand in public records '
                        '(read the Form D, look at the site, check state business filings).\n'
                        '- Do not draft a message to anyone. Never contact anyone yourself.')),
        ),
        verdict='Useful with caveats',
        verdict_why='The data sources are free and the signal is real, but it is thin: most days flag very few names and most of them are ordinary shops.',
        readability=3,
        research=('Checked with free sources on Dec 18, 2026. The WhoisDS free daily list for Dec 17 held 70,000 new '
                  'domains (14,977 .com); a simple trade + suffix filter left two candidates, so volume is low. RDAP at '
                  'rdap.verisign.com returns the registration date and the registrar, not the registrant, which is '
                  "redacted. SEC EDGAR full-text search found 'GGG I LLC', a Form D filed 2024-03-06, which fits the "
                  "reel's Guild Garage Group example (launched 2024, about 30 acquisitions, Oak Hill agreed to buy it "
                  'for $800M+ in 2026, as reported in the reel). The SEC answered 403 when the User-Agent held the '
                  "words 'contact' or 'github'. Domain registrations have revealed deals before (the reel shows an "
                  'article on Amazon registering NLX names ahead of an announcement).'),
        critique=('The pipeline is sound and cheap, and the reel ends its own prompt with "Never contact anyone '
                  'yourself." The weak points: a name is not a deal, most trade + "group" names are single shops or '
                  'marketers, serious buyers can register through a lawyer or a brand-protection registrar or skip the '
                  'obvious name, and initials collide in SEC searches. The "email a bunch of shops asking how many '
                  'people tried to buy you" step is cold outreach under a pretext and is left out. Treat the score as '
                  'a reading list for manual checks, not as a prediction.'),
        caveats=(
            'A newly registered name is a weak hint. Most flagged names are ordinary local businesses, not private-equity roll-ups.',
            'Low volume: the test day gave one or two candidates out of about 15,000 new .com names. Trends need weeks of history.',
            'Registrant identity is redacted in RDAP. getem reads only the registration date and the registrar.',
            'Form D matching by initials is loose (three-letter names collide); always open the filing. Many funds never file a Form D under the brand name.',
            'Private-equity or banking background counts only when you supply it as evidence; getem never looks people up.',
            'The filter splits names with a keyword list, so it misses trades that are not on the list and names with no suffix word.',
            'The free WhoisDS list covers only the last few days. The live sources were checked by hand on Dec 18, 2026; their formats and terms can change.',
        ),
        risk_level='high',
        warnings=(
            'Not financial or investment advice. Treat the score as a reading list for manual research.',
            'Never contact anyone yourself: this method does not email, call or message shops, owners or funds.',
            'Do not try to identify or unmask the people behind a domain.',
        ),
        compliance=(
            ComplianceRule(
                'not-financial-advice',
                check='notice',
                description='Research aid only, not financial or investment advice.',
                blocking=False),
            ComplianceRule(
                'ack-not-advice',
                check='attestation',
                description='You must acknowledge this is not investment or trading advice.',
                params={'field': 'acknowledge_not_advice'}),
        ),
        excluded_features=(
            'Contacting anyone automatically (email, phone, forms, social messages)',
            "Cold pretext emails to trade shops such as 'how many people have recently tried to buy you'",
            'Unmasking or guessing redacted domain registrants, or building profiles of named people',
            'Buy or sell recommendations',
            'Scraping LinkedIn or any site behind a sign-in',
            'Automated trading or deal-making on a signal',
        ),
        sources=(
            Source('Roll-Up Radar reel (Angus Sewell, Dec 17, 2026)', 'https://www.instagram.com/reel/DhDdkdWy6JH/', 'instagram.com'),
            Source('WhoisDS newly registered domains (free daily lists)', 'https://www.whoisds.com/newly-registered-domains', 'whoisds.com'),
            Source('SEC EDGAR full-text search', 'https://www.sec.gov/edgar/search/', 'sec.gov'),
            Source('SEC: accessing EDGAR data (fair access, User-Agent)', 'https://www.sec.gov/os/accessing-edgar-data', 'sec.gov'),
            Source('ICANN: Registration Data Access Protocol (RDAP)', 'https://www.icann.org/rdap', 'icann.org'),
            Source('Cert Spotter certificate transparency API', 'https://sslmate.com/help/reference/ct_search_api_v1', 'sslmate.com'),
        ),
        video_url='https://www.instagram.com/reel/DhDdkdWy6JH/',
        video_date='Dec 17, 2026',
        tags=('investing', 'osint', 'research', 'finance', 'signals', 'radar', 'domains'),
        sota=('Newly-registered-domain feeds are a standard security and brand-monitoring input, and domain watchers '
              'have caught deals from registrations before. The free pieces all exist: WhoisDS daily lists, registry '
              'RDAP, certificate-transparency logs (often faster than zone files for names that get a site), and SEC '
              'EDGAR full-text search for Form D. What is usually missing is the boring part this method does in '
              'code: a strict, explainable filter, a score whose reasons add up, a running history by trade and ISO '
              'week, and outcome tracking so the false-alarm rate is known. Go beyond: add state business-registry '
              'lookups and Form D related-entity matching, and record confirmed and false outcomes to tune the points.'),
    )

    # -- helpers ---------------------------------------------------------------------------
    def watch_input(self, offline: bool) -> dict[str, Any] | None:
        """A scheduled run follows the live feed: no pinned day, no stand-in file. Offline,
        the bundled sample is used (None = the example) and the run says it is a sample."""
        if offline:
            return None
        from ..service import example_input
        data = dict(example_input(self.slug)["data"] or {})
        data.pop("feed_date", None)
        data.pop("nrd_file", None)
        data["source"] = "feed"
        return data

    def _offline(self) -> bool:
        return bool(getattr(getattr(self, "run_options", None), "offline", False))

    # -- step 1: the day's names -------------------------------------------------------------
    def gather_feed(self, ctx: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {"status": "missing", "source": None, "source_url": None, "feed_date": None,
                               "retrieved_at": None, "total": 0, "note": ""}
        ctx[_FEED_KEY] = []
        asked = ctx.get("feed_date")
        day = R.parse_day(asked)
        if asked and day is None:
            out["note"] = f"feed_date must be YYYY-MM-DD, got '{str(asked)[:40]}'. No names were loaded."
            return out
        notes: list[str] = []

        def done(names: list[str], source: str, url: str | None, when: str, feed_day: str, note: str,
                 status: str = "ok") -> dict[str, Any]:
            ctx[_FEED_KEY] = names
            out.update(status=status, source=source, source_url=url, feed_date=feed_day, retrieved_at=when,
                       total=len(names), note=" ".join(notes + [note]).strip())
            return out

        supplied = [str(d) for d in ctx.get("domains") or [] if isinstance(d, str) and R.clean_domain(d)]
        if supplied:
            today = datetime.now(timezone.utc).date().isoformat()
            return done(supplied, "input", None, _now(), day.isoformat() if day else today,
                        "Names came from the 'domains' input." + ("" if day else " No feed_date given, so today's date is used."))

        source, nrd_file, offline = ctx.get("source") or "auto", ctx.get("nrd_file"), self._offline()
        live_failed = False
        if source in ("auto", "feed"):
            if offline:
                notes.append("Live feed skipped (offline).")
            else:
                from ..connectors import rollup
                try:
                    rec = rollup.nrd_feed(date=day.isoformat() if day else None)[0]
                    out.update(cached=bool(rec.get("cached")), archived=rec.get("archived") is not False)
                    if rec.get("archived") is False:
                        notes.append(f"RAW LIST NOT ARCHIVED ({str(rec.get('archive_error'))[:160]}): "
                                     "this day cannot be replayed later.")
                    try:
                        from .. import radar_ops
                        radar_ops.keep_near_misses(rec["feed_date"], rec["domains"], ctx.get("trades"), ctx.get("suffixes"))
                    except Exception as e:  # the scan still runs; the missing file is said out loud
                        out["archived"] = False
                        notes.append(f"NEAR MISSES NOT ARCHIVED ({type(e).__name__}: {str(e)[:160]}).")
                    return done(rec["domains"], "nrd_feed", rec["source_url"], rec["retrieved_at"], rec["feed_date"],
                                "Live WhoisDS list" + (" (from the kept archive, no download)." if rec.get("cached") else "."),
                                status="ok" if out["archived"] else "degraded")
                except Exception as e:  # network or feed trouble: fall back, never crash
                    live_failed = True
                    notes.append(f"LIVE FEED FAILED ({type(e).__name__}: {str(e)[:160]}).")
        if source in ("auto", "file"):
            if not nrd_file:
                notes.append("No nrd_file was given.")
            else:
                path, where = resolve_nrd_file(str(nrd_file))
                if path is None:
                    notes.append(f"nrd_file '{nrd_file}' was not found (looked in the current folder, the getem folder and the bundled data).")
                else:
                    try:
                        if path.stat().st_size > MAX_FILE_BYTES:
                            raise OSError("file is too large")
                        from ..connectors import ConnectorUnavailable
                        from ..connectors.rollup import read_domain_file
                        try:
                            names = read_domain_file(path)   # plain text, .gz or .zip; size-capped
                        except ConnectorUnavailable as e:
                            raise OSError(str(e)) from e
                        m = re.search(r"\d{4}-\d{2}-\d{2}", path.name)
                        file_day = R.parse_day(m.group(0)) if m else None
                        feed_day = day or file_day or datetime.now(timezone.utc).date()
                        if names and ctx.get("replay"):
                            # an old or kept list scanned again: dated as its own day and labelled
                            out["replay"] = True
                            return done(names, "replay", str(nrd_file), _now(), feed_day.isoformat(),
                                        f"REPLAY of the list dated {feed_day.isoformat()} ({path.name}): dates on "
                                        "signals and weekly counts use that day. This is not a live capture.")
                        if names and live_failed:
                            # never pass a stand-in list off as today's feed
                            return done(names, "fixture", str(nrd_file), _now(), feed_day.isoformat(),
                                        f"Used the local list dated {feed_day.isoformat()} ({where}) instead. "
                                        "These are not the live feed's names.", status="degraded")
                        if names:
                            return done(names, "fixture", str(nrd_file), _now(), feed_day.isoformat(),
                                        f"Local list ({where}).")
                        notes.append(f"nrd_file '{nrd_file}' holds no domain names.")
                    except OSError as e:
                        notes.append(f"nrd_file '{nrd_file}' could not be read ({e}).")
        out["feed_date"] = day.isoformat() if day else None
        out["note"] = " ".join(notes + ["No names were loaded: pass nrd_file or domains, or run online."])
        return out

    # -- step 2: filter ------------------------------------------------------------------------
    def analyze_candidates(self, ctx: dict[str, Any]) -> dict[str, Any]:
        feed = ctx.get("feed") or {}
        res = R.filter_domains(ctx.get(_FEED_KEY) or [], ctx.get("trades"), ctx.get("suffixes"))
        ctx[_NEAR_KEY] = res["near_misses"]
        rows = [{"domain": c["domain"], "trade": c["trade"], "keyword": c["keyword"], "suffix": c["suffix"],
                 "name": c["name"], "initials": c["initials"], "why_flagged": c["reason"], "words": c["words"],
                 "shape": c["shape"], "shape_points": c["shape_points"], "shape_detail": c["shape_detail"]}
                for c in res["flagged"]]
        return {"feed_status": feed.get("status", "missing"), "feed_date": feed.get("feed_date"),
                "scanned": res["scanned"], "com_scanned": res["com_scanned"], "flagged": len(rows), "rows": rows,
                "near_miss_total": res["near_miss_total"],
                "near_miss_counts": res["near_miss_counts"], "suffixes": res["suffixes"],
                "trade_keywords": res["trade_keywords"], "filter_version": R.FILTER_VERSION}

    # -- step 3: evidence ------------------------------------------------------------------------
    def gather_evidence(self, ctx: dict[str, Any]) -> dict[str, Any]:
        cands = (ctx.get("candidates") or {}).get("rows") or []
        feed_day = R.parse_day((ctx.get("feed") or {}).get("feed_date"))
        offline = self._offline()
        try:
            limit = max(0, int(ctx.get("check_limit") if ctx.get("check_limit") is not None else 25))
        except (TypeError, ValueError):
            limit = 0
        rdap_in, site_in, pe_in = _by_domain(ctx.get("rdap_records")), _by_domain(ctx.get("site_checks")), _by_domain(ctx.get("pe_signals"))
        filings_in = [f for f in ctx.get("form_d_filings") or [] if isinstance(f, dict)]
        broken: dict[str, str] = {}   # connector -> why it is switched off for the rest of this run
        fails: dict[str, int] = {}
        down: dict[str, str] = {}     # connector -> first reason it could not answer in this run
        lookups = 0

        def live(name: str, n: int, **params: Any) -> tuple[list[dict[str, Any]] | None, str]:
            """Call one connector for one name. Returns (records or None, note)."""
            nonlocal lookups
            if offline:
                return None, "not checked (offline)"
            if limit == 0:
                return None, "not checked (check_limit is 0)"
            if n >= limit:
                return None, f"not checked (over check_limit of {limit})"
            if name in broken:
                return None, broken[name]
            from ..connectors import ConnectorUnavailable, run_connector
            try:
                lookups += 1
                data, _src = run_connector(name, params, {})
                fails[name] = 0
                return data, ""
            except ConnectorUnavailable as e:
                broken[name] = f"not checked ({name} unavailable: {str(e)[:200]})"
                down.setdefault(name, f"unavailable: {str(e)[:160]}")
            except Exception as e:  # network or API failure: missing evidence, not a crash
                fails[name] = fails.get(name, 0) + 1
                note = f"not checked ({name} failed: {type(e).__name__}: {str(e)[:160]})"
                down.setdefault(name, f"failed: {type(e).__name__}: {str(e)[:120]}")
                if fails[name] >= 2:
                    broken[name] = f"not checked ({name} failed twice earlier in this run)"
                return None, note
            return None, broken[name]

        # the live look-ups go to the most platform-shaped names first (feed order within a
        # tie), so check_limit cuts off the weakest names and not whichever came last in the feed
        order = sorted(range(len(cands)), key=lambda i: -(cands[i].get("shape_points") or 0))
        rank = {i: n for n, i in enumerate(order)}
        records = []
        for i, c in enumerate(cands):
            n, d = rank[i], c["domain"]
            rec: dict[str, Any] = {"domain": d, "rdap": None, "rdap_note": "", "site": None, "site_note": "",
                                   "cert": None, "cert_note": "", "form_d": [], "form_d_note": "", "form_d_later": [],
                                   "pe_signals": []}
            # registration
            if d in rdap_in:
                r = rdap_in[d][0]
                rec["rdap"] = {"domain": d, "found": True, "registered": (str(r["registered"])[:10] if r.get("registered") else None),
                               "registrar": r.get("registrar") or None, "source": "input",
                               "source_url": r.get("source_url") or None, "retrieved_at": _now()}
            else:
                data, note = live("rdap_lookup", n, domain=d)
                rec["rdap"], rec["rdap_note"] = (data[0] if data else None), note or ("" if data else "not checked (no RDAP answer)")
            # site
            if d in site_in:
                s = site_in[d][0]
                rec["site"] = {"domain": d, "status": s.get("status") if isinstance(s.get("status"), int) else None,
                               "final_url": s.get("final_url") or None,
                               "parked": s.get("parked") if isinstance(s.get("parked"), bool) else None,
                               "source": "input", "source_url": s.get("source_url") or None, "retrieved_at": _now()}
            else:
                data, note = live("site_status", n, domain=d)
                rec["site"], rec["site_note"] = (data[0] if data else None), note or ("" if data else "not checked (no answer)")
            # certificates (live only; optional)
            data, note = live("cert_transparency", n, domain=d)
            rec["cert"], rec["cert_note"] = (data[0] if data else None), note or ("" if data else "not checked (no answer)")
            # Form D: supplied first, else EDGAR. Matching is strict and says why (R.explain_match).
            # Only filings dated on or before the feed date count for this day; later ones are
            # kept apart in form_d_later with the day gap, so a replay is not contaminated.
            mine = []
            for f in filings_in:
                dom = str(f.get("domain") or "").strip().lower()
                if dom and dom != d:
                    continue
                m = R.explain_match(f.get("entity"), c)
                if dom == d:   # the user tied this filing to this name: believed, and labelled as theirs
                    how = f.get("matched_on") if f.get("matched_on") in ("name", "initials") else "name"
                    if m["matched_on"] != how:
                        m = {"matched_on": how, "match_kind": "full_name" if how == "name" else "initials",
                             "match_confidence": "supplied", "needs_corroboration": how == "initials",
                             "match_reason": "you supplied this filing for this domain; getem did not match it itself"}
                if m["matched_on"]:
                    mine.append({"entity": str(f.get("entity"))[:200], "filed": str(f.get("filed"))[:10],
                                 "amount": f.get("amount") if isinstance(f.get("amount"), (int, float)) and not isinstance(f.get("amount"), bool) else None,
                                 **m, "form": "D", "source": "input",
                                 "source_url": f.get("url") or None, "retrieved_at": _now()})
            if mine:
                rec["form_d"], rec["form_d_later"] = R.split_as_of(mine, feed_day)
                if not rec["form_d"]:
                    rec["form_d_note"] = (f"no Form D on or before {feed_day}: the {len(rec['form_d_later'])} supplied "
                                          "filing(s) were filed later and are listed apart")
            else:
                queries = R.form_d_queries(c)
                until = max(feed_day, datetime.now(timezone.utc).date()) if feed_day else None
                data, note = live("edgar_form_d", n, queries=queries,
                                  since=(feed_day - timedelta(days=R.FORM_D_WINDOW_DAYS)).isoformat() if feed_day else None,
                                  until=until.isoformat() if until else None)
                hits, rejected = [], []
                for h in data or []:
                    m = R.explain_match(h.get("entity"), c)
                    if m["matched_on"]:
                        hits.append({**h, **m})
                    else:
                        rejected.append({"entity": h.get("entity"), "filed": h.get("filed"), "why_not": m["match_reason"]})
                strong = [h for h in hits if h["match_kind"] == "full_name"]
                for h in hits:   # an initials match is corroborated only by a fact in the public record
                    if h["match_kind"] == "initials":
                        same = next((x for x in strong if x.get("location") and x.get("location") == h.get("location")), None)
                        h["match_corroboration"] = ([f"same city ({h['location']}) as the full-name filer '{same['entity']}'"]
                                                    if same else [])
                rec["form_d"], rec["form_d_later"] = R.split_as_of(hits, feed_day)
                rec["form_d_rejected"] = rejected[:10]
                later = (f"; {len(rec['form_d_later'])} matching filing(s) were filed after {feed_day} and are listed apart"
                         if rec["form_d_later"] else "")
                rec["form_d_note"] = note or ((f"no Form D in the 12 months to {feed_day or 'today'} matched "
                                               + " or ".join(queries) + later) if data is not None and not rec["form_d"]
                                              else "" if data is not None else "not checked")
            # PE / IB signals: only what the user supplied
            rec["pe_signals"] = [{"note": EMAIL_RE.sub("<email>", str(p.get("note") or ""))[:300],
                                  "source": "input", "source_url": p.get("source_url") or None, "retrieved_at": _now()}
                                 for p in pe_in.get(d, [])]
            records.append(rec)
        out: dict[str, Any] = {"status": "ok", "note": "", "names": len(records), "live_lookups": lookups,
                               "offline": offline, "check_limit": limit,
                               "switched_off": dict(sorted(broken.items())),
                               "sources_down": dict(sorted(down.items())), "records": records}
        # Certificates are an optional extra; any other source that could not answer means the
        # scores below rest on less evidence than asked for, and the run must say so.
        required_down = {k: v for k, v in down.items() if k not in OPTIONAL_SOURCES}
        if required_down:
            out["status"] = "degraded"
            out["note"] = ("SOURCES DOWN, scores rest on less evidence: "
                           + "; ".join(f"{k} ({v})" for k, v in sorted(required_down.items())))
        return out

    @staticmethod
    def _form_d_fields(filings: list[dict[str, Any]], later: list[dict[str, Any]]) -> dict[str, Any]:
        """Form D fields of a domain signal, present only when a filing matched (absent means
        none known). form_d_filed_on (shared contract) is the earliest matched filing, a
        full-name match before an initials match. form_d_match says whether that filing was
        on record by the feed date ('as_of') or only 'filed_later' (never scored for the day),
        how it matched, and lists the later filings with their day gap."""
        def first(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
            rows = [f for f in rows if R.parse_day(f.get("filed"))]
            return sorted(rows, key=lambda f: (f.get("matched_on") != "name", str(f.get("filed"))))[0] if rows else None
        hit, timing = first(filings), "as_of"
        if hit is None:
            hit, timing = first(later), "filed_later"
        if hit is None:
            return {}
        return {"form_d_filed_on": str(hit["filed"])[:10],
                "form_d_match": {"timing": timing, "entity": hit.get("entity"),
                                 "match_kind": hit.get("match_kind") or ("full_name" if hit.get("matched_on") == "name" else "initials"),
                                 "match_confidence": hit.get("match_confidence"),
                                 "needs_corroboration": bool(hit.get("needs_corroboration")),
                                 "corroboration": list(hit.get("match_corroboration") or []),
                                 "filed_later": [{"entity": f.get("entity"), "filed": f.get("filed"),
                                                  "days_after": f.get("days_after"), "match_kind": f.get("match_kind")}
                                                 for f in later[:5]]}}

    # -- step 3b: filing-first ---------------------------------------------------------------------
    def gather_filings(self, ctx: dict[str, Any]) -> dict[str, Any]:
        """Search recent Form D filings by trade and platform words, filter the filers in
        code, and publish the ones that read like a roll-up operating company as signals
        of kind 'filing'. Only filings dated on or before the feed date become signals."""
        from .. import formd as F
        from ..core.env import getenv
        feed = ctx.get("feed") or {}
        feed_day = R.parse_day(feed.get("feed_date"))
        mode = str(ctx.get("filing_first") or "auto")
        try:
            days = max(1, min(365, int(ctx.get("filing_days") or F.FILING_WINDOW_DAYS)))
        except (TypeError, ValueError):
            days = F.FILING_WINDOW_DAYS
        out: dict[str, Any] = {"status": "ok", "ran": False, "mode": mode, "note": "", "since": None, "until": None,
                               "queries": 0, "queries_planned": 0, "trades_not_searched": [], "filings_found": 0, "rows": [], "signals": [], "excluded": [], "filed_later": [],
                               "ignored_counts": {}, "search_log": [], "sources_down": {}}

        def skip(why: str) -> dict[str, Any]:
            out["note"] = f"Filing-first search not run: {why}"
            return out

        if mode == "off":
            return skip("filing_first is 'off'.")
        if self._offline():
            return skip("offline.")
        if mode == "auto" and feed.get("source") != "nrd_feed":
            return skip("'auto' runs it only with the live feed; set filing_first to 'on' to run it for this input.")
        if mode == "auto" and not getenv("GETEM_CONTACT"):
            return skip('GETEM_CONTACT is not set (the SEC asks for a name and email). '
                        'Set it, or set filing_first to "on" to have this reported as a missing source.')
        until = feed_day or datetime.now(timezone.utc).date()
        since = until - timedelta(days=days)
        from ..connectors import run_connector
        from ..connectors.rollup import EDGAR_SEARCH_MAX_QUERIES
        plan, not_run = F.queries_for_day(F.filing_queries(ctx.get("trades"), ctx.get("suffixes")), until,
                                          EDGAR_SEARCH_MAX_QUERIES)
        out.update(ran=True, since=since.isoformat(), until=until.isoformat(), queries=len(plan),
                   queries_planned=len(plan) + len(not_run), trades_not_searched=[q["trade"] for q in not_run])

        def down(name: str, e: Exception) -> None:
            out["sources_down"].setdefault(name, f"{type(e).__name__}: {str(e)[:200]}")

        def live(name: str, **params: Any) -> list[dict[str, Any]]:
            return run_connector(name, params, {})[0]

        try:
            data = live("edgar_form_d_search", queries=[q["query"] for q in plan],
                        since=since.isoformat(), until=until.isoformat())
            found = data[0] if data else {"filings": [], "queries": []}
        except Exception as e:  # not configured, or the SEC could not be reached: say so, do not crash
            down("edgar_form_d_search", e)
            out.update(status="degraded", note=f"SOURCE DOWN, filing-first search found nothing it can vouch for: "
                                               f"edgar_form_d_search ({out['sources_down']['edgar_form_d_search']})")
            return out
        out["search_log"] = [{"query": str(q.get("query"))[:60] + ("..." if len(str(q.get("query"))) > 60 else ""),
                              "total": q.get("total"), "returned": q.get("returned"), "error": q.get("error")}
                             for q in found.get("queries") or []]
        out["filings_found"] = len(found.get("filings") or [])
        res = F.screen_filings(found.get("filings") or [], ctx.get("trades"), ctx.get("suffixes"), until)
        out.update(excluded=res["excluded"][:40], filed_later=res["filed_later"][:40], ignored_counts=res["ignored_counts"])
        kept = sorted(res["kept"], key=lambda r: (str(r.get("first_filed")), str(r.get("entity"))))[:F.FILING_SIGNAL_LIMIT]
        # the filing's own XML: amount, state, industry group, related persons as filed
        urls = [r["source_url"] for r in kept if str(r.get("source_url") or "").endswith(".xml")][:F.FILING_DETAIL_LIMIT]
        details: dict[str, dict[str, Any]] = {}
        if urls:
            try:
                data = live("edgar_form_d_details", urls=urls)
                details = {d.get("source_url"): d for d in data or []}
            except Exception as e:
                down("edgar_form_d_details", e)
        rows = []
        for r in kept:
            why = F.apply_details(r, details.get(r.get("source_url")))
            if why:
                out["excluded"].append({"entity": r.get("entity"), "filed": r.get("filed"), "form": r.get("form"),
                                        "trade": r.get("trade"), "source_url": r.get("source_url"), "why_excluded": why})
            else:
                rows.append(r)
        # best effort, offline: is the same name in the feed days kept on disk?
        domains, arch = F.find_domains({F.filing_key(r): r["words"] for r in rows}, until)
        for r in rows:
            r["domain_match"] = domains.get(F.filing_key(r))
            r["domain_checked"] = not arch["note"]   # False: no kept feed days could be searched
            r["domain_note"] = (arch["note"] or f"no matching new .com in the {arch['days_searched']} kept feed day(s) "
                                                f"({arch['first_day']} to {arch['last_day']})")
        out["domain_search"] = arch
        out["signals"] = sorted((F.filing_signal(r, until.isoformat()) for r in rows), key=lambda s: (-s["score"], s["key"]))
        # compact table for the report (the signals themselves carry the full evidence)
        out["rows"] = [{"entity": g["entity"], "trade": g["trade"], "filed": g["filed"],
                        "amount": R._money(g["amount"]) if g["amount"] is not None else None, "state": g["state"],
                        "domain": g["domain"], "score": g["score"],
                        "why": "; ".join(f"{x['factor']} {x['points']:+d}" for x in g["reasons"] if x["points"])}
                       for g in out["signals"]]
        failed = [q for q in found.get("queries") or [] if q.get("error")]
        cut = [q for q in found.get("queries") or [] if isinstance(q.get("total"), int) and q["total"] > (q.get("returned") or 0)]
        unread = [u for u in urls if not (details.get(u) or {}).get("found")]
        notes = []
        if failed:
            out["sources_down"].setdefault("edgar_form_d_search", f"{len(failed)} of {len(found.get('queries') or [])} queries failed: {failed[0]['error']}")
        if unread and "edgar_form_d_details" not in out["sources_down"]:
            out["sources_down"]["edgar_form_d_details"] = f"{len(unread)} of {len(urls)} filings' XML could not be read"
        if out["sources_down"]:
            out["status"] = "degraded"
            notes.append("SOURCES DOWN, the filing list is incomplete: "
                         + "; ".join(f"{k} ({v})" for k, v in sorted(out["sources_down"].items())))
        if cut:
            notes.append(f"{len(cut)} query(ies) matched more filings than one page returns; only the first page was read.")
        if not_run:
            notes.append(f"{len(not_run)} of {out['queries_planned']} trade queries not run in this run (at most "
                         f"{EDGAR_SEARCH_MAX_QUERIES} SEC searches a run; the trades rotate day by day, so the next run "
                         f"covers them): {', '.join(out['trades_not_searched'])}.")
        notes.append(f"Searched Form D filings from {since} to {until} with {len(plan)} queries: {out['filings_found']} found, "
                     f"{len(out['signals'])} kept, {len(out['excluded'])} excluded with a reason, "
                     f"{sum(res['ignored_counts'].values())} without a trade and platform word in the name.")
        out["note"] = " ".join(notes)
        return out

    # -- step 4: score and publish -----------------------------------------------------------------
    def analyze_radar(self, ctx: dict[str, Any]) -> dict[str, Any]:
        feed, cand = ctx.get("feed") or {}, ctx.get("candidates") or {}
        feed_date = feed.get("feed_date")
        by_domain = {r["domain"]: r for r in (ctx.get("evidence") or {}).get("records") or []}
        try:
            floor = max(1, min(10, int(ctx.get("min_score") or 1)))
        except (TypeError, ValueError):
            floor = 1
        signals, below = [], 0
        for c in cand.get("rows") or []:
            enr = by_domain.get(c["domain"], {})
            score, reasons = R.score_candidate({**c, "reason": c.get("why_flagged")}, enr, feed_date)
            if score < floor:
                below += 1
                continue
            rdap, site, filings = enr.get("rdap"), enr.get("site"), enr.get("form_d") or []
            evidence = [{"source": feed.get("source") or "input", "source_url": feed.get("source_url"),
                         "retrieved_at": feed.get("retrieved_at") or _now(), "fact": "newly_registered",
                         "data": {"domain": c["domain"], "feed_date": feed_date, "keyword": c["keyword"],
                                  "suffix": c["suffix"], "name": c["name"]}}]
            if rdap:
                evidence.append({"source": rdap.get("source"), "source_url": rdap.get("source_url"),
                                 "retrieved_at": rdap.get("retrieved_at"), "fact": "registration",
                                 "data": {k: rdap.get(k) for k in ("found", "registered", "registrar", "registrar_iana_id", "expires")}})
            if site:
                evidence.append({"source": site.get("source"), "source_url": site.get("source_url"),
                                 "retrieved_at": site.get("retrieved_at"), "fact": "site_status",
                                 "data": {k: site.get(k) for k in ("status", "final_url", "parked", "redirected_to", "error")}})
            if enr.get("cert"):
                cert = enr["cert"]
                evidence.append({"source": cert.get("source"), "source_url": cert.get("source_url"),
                                 "retrieved_at": cert.get("retrieved_at"), "fact": "certificates",
                                 "data": {k: cert.get(k) for k in ("certificates", "first_issued", "latest_issued")}})
            for f in filings[:5]:
                evidence.append({"source": f.get("source"), "source_url": f.get("source_url"),
                                 "retrieved_at": f.get("retrieved_at"), "fact": "form_d",
                                 "data": {k: f.get(k) for k in ("entity", "form", "filed", "amount", "amount_sold", "matched_on", "query")}
                                 | {k: f[k] for k in ("match_kind", "match_confidence", "match_reason", "needs_corroboration",
                                                      "match_corroboration", "cik", "accession", "location") if f.get(k) is not None}})
            later = enr.get("form_d_later") or []
            for f in later[:5]:   # filed after the feed date: reported, never scored for this day
                evidence.append({"source": f.get("source"), "source_url": f.get("source_url"),
                                 "retrieved_at": f.get("retrieved_at"), "fact": "form_d_filed_later",
                                 "data": {k: f.get(k) for k in ("entity", "form", "filed", "amount", "days_after", "matched_on",
                                                                "match_kind", "match_confidence", "match_reason",
                                                                "cik", "accession")}})
            for p in enr.get("pe_signals") or []:
                evidence.append({"source": "input", "source_url": p.get("source_url"), "retrieved_at": p.get("retrieved_at"),
                                 "fact": "pe_ib_signal", "data": {"note": p.get("note")}})
            site_txt = ("not checked" if not site else "parked" if site.get("parked")
                        else f"live ({site['status']})" if isinstance(site.get("status"), int) and 200 <= site["status"] < 400
                        else f"HTTP {site['status']}" if isinstance(site.get("status"), int) else "no response")
            best = sorted(filings, key=lambda f: str(f.get("filed")), reverse=True)[0] if filings else None
            signals.append({
                "key": c["domain"], "trade": c["trade"], "score": score,
                "kind": "domain", "first_seen": feed_date, "last_seen": feed_date,
                # shared contract: provenance of the number, null when unknown
                "origin": "domain", "registered_on": R.parse_day(rdap.get("registered")).isoformat()
                if rdap and R.parse_day(rdap.get("registered")) else None,
                # display text for the shortlist (nested, so the report table stays at ten columns)
                "checks": {
                    "name_shape": c.get("shape") or "neutral",
                    "registered": (rdap.get("registered") or "not stated") if rdap else "not checked",
                    "site": site_txt,
                    "form_d": (f"{best.get('filed')} {best.get('entity')}" if best else
                               "none found" if str(enr.get("form_d_note") or "").startswith("no Form D") else "not checked"),
                    "pe_signals": len(enr.get("pe_signals") or []),
                },
                "coverage": R.evidence_coverage(reasons),   # how much was checked; never part of the score
                **self._form_d_fields(filings, later),
                # after form_d_filed_on, so the report's ten-column signals table shows the dates first
                "score_version": R.SCORE_VERSION, "filter_version": R.FILTER_VERSION,
                "reasons": reasons, "evidence": evidence,
            })
        # same score: the name with more checked evidence first
        signals.sort(key=lambda s: (-s["score"], -s["coverage"]["checked"], s["key"]))
        trade_counts: dict[str, int] = {}
        for s in signals:
            trade_counts[s["trade"]] = trade_counts.get(s["trade"], 0) + 1
        return {"signals": signals, "feed_date": feed_date, "feed_status": feed.get("status", "missing"),
                "feed_note": feed.get("note") or "", "scanned": cand.get("scanned", 0),
                "com_scanned": cand.get("com_scanned", 0), "flagged": len(signals), "below_min_score": below,
                "trade_counts": dict(sorted(trade_counts.items())),
                "near_misses": ctx.get(_NEAR_KEY) or [], "near_miss_total": cand.get("near_miss_total", 0),
                "near_miss_counts": cand.get("near_miss_counts") or {},
                "score_rule": (f"score = clamp(sum of points, 1, 10); base {R.BASE_POINTS} for a trade + suffix match, "
                               f"name shape +/-{R.SHAPE_CAP}, not checked = 0, checked and negative = points off "
                               f"(no Form D costs points only for a name older than {R.RECENT_DAYS} days); "
                               f"top band {R.TOP_BAND}-10"),
                "score_version": R.SCORE_VERSION, "filter_version": R.FILTER_VERSION}

    # -- step 5: compact table -----------------------------------------------------------------------
    def analyze_shortlist(self, ctx: dict[str, Any]) -> dict[str, Any]:
        radar = ctx.get("radar") or {}
        if radar.get("feed_status") not in ("ok", "degraded"):
            return {}   # no feed: the summary step is skipped instead of letting a model guess
        rows = [{"domain": s["key"], "trade": s["trade"], "score": s["score"],
                 "sources_checked": f"{s['coverage']['checked']} of {s['coverage']['of']}",
                 "shape": (s.get("checks") or {}).get("name_shape"),
                 "registered": (s.get("checks") or {}).get("registered"),
                 "site": (s.get("checks") or {}).get("site"), "form_d": (s.get("checks") or {}).get("form_d"),
                 "why": "; ".join(f"{r['factor']} {r['points']:+d}: {r['detail']}" for r in s["reasons"])}
                for s in radar.get("signals") or []]
        return {"feed_date": radar.get("feed_date"), "scanned": radar.get("scanned", 0), "flagged": len(rows),
                "rows": rows, "trade_counts": radar.get("trade_counts") or {}}
