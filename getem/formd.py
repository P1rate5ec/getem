"""SEC Form D work for the Roll-Up Radar that is not tied to one day's domain feed.

filing-first   search recent Form D filings by trade and platform words, keep the filers
               whose name reads like a roll-up operating company, and publish them as
               signals with origin 'filing' (find_filings and its helpers)
re-check       walk stored pending signals and look for a Form D filed since each was
               first seen, so the true lead time (name registered, then Form D, then the
               announcement) is recorded (recheck_signals)

Everything here is plain code: no LLM, no guessing. Missing data stays missing. People
named in a filing are copied exactly as the public filing lists them (name and role) and
nothing more: no look-ups, no contact details, no addresses.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from .methods import _rollup as R

SLUG = "pe-rollup-radar"
FILING_SCORE_VERSION = "filing-1"
FILING_FILTER_VERSION = "filing-2"

# Words that make a trade name read like a platform. The domain filter's suffix words,
# plus one that shows up in filer names but rarely in domain names.
FILING_PLATFORM_EXTRA: tuple[str, ...] = ("companies",)
FILING_WINDOW_DAYS = 30
FILING_DETAIL_LIMIT = 15           # most filings whose own XML is read per run
FILING_SIGNAL_LIMIT = 50
FILING_ARCHIVE_DAYS = 45           # how far back the kept feed days are searched for the matching domain

# name word -> why a filer with that word is not a roll-up operating company
EXCLUDE_WORDS: dict[str, str] = {
    **{w: "fund or investment vehicle" for w in (
        "fund", "funds", "feeder", "master", "offshore", "onshore", "parallel", "spv", "coinvest",
        "coinvestment", "investors", "investor", "aggregator", "blocker", "syndicate", "syndication",
        "capital", "ventures", "venture", "credit", "income", "opportunity", "opportunities", "lending",
        "debt", "mezzanine", "secondaries", "advisors", "advisers", "series", "portfolio", "access")},
    **{w: "real estate vehicle" for w in (
        "reit", "realty", "estate", "properties", "property", "apartments", "multifamily", "land",
        "development", "developments", "dst", "storage", "hospitality", "hotel", "hotels")},
    **{w: "crypto or token issuer" for w in (
        "crypto", "bitcoin", "blockchain", "token", "tokens", "coin", "dao", "defi", "nft", "mining")},
    **{w: "energy or minerals program" for w in ("oil", "gas", "royalty", "royalties", "minerals", "drilling")},
    **{w: "trust or nonprofit" for w in ("trust", "foundation", "church", "ministries")},
}
# Two-word markers, checked on adjacent words.
EXCLUDE_PAIRS: dict[tuple[str, str], str] = {
    ("co", "invest"): "fund or investment vehicle", ("co", "investment"): "fund or investment vehicle",
    ("real", "estate"): "real estate vehicle", ("opportunity", "zone"): "real estate vehicle",
    ("special", "purpose"): "fund or investment vehicle", ("a", "series"): "fund or investment vehicle",
}
# Fund-sounding words that private-equity sponsors also put on one platform's own holding and
# co-investment vehicles ('Apex Roofing Group Investors, LP', '... Aggregator, LLC'). After a
# complete brand (trade word, then platform word) they do not exclude a filer; anywhere else,
# or next to any other excluded word ('fund', 'master', 'reit' ...), the name is still left out.
PLATFORM_VEHICLE_WORDS: frozenset[str] = frozenset((
    "investors", "investor", "aggregator", "blocker", "coinvest", "coinvestment", "series"))
PLATFORM_VEHICLE_PAIRS: frozenset[tuple[str, str]] = frozenset((("co", "invest"), ("co", "investment")))
# Industry boxes such a vehicle normally ticks, so they do not rule it out.
PLATFORM_VEHICLE_INDUSTRIES: tuple[str, ...] = ("pooled investment fund", "investing")
# Form D industry groups (the filer's own tick box) that are not operating companies.
EXCLUDE_INDUSTRIES: tuple[str, ...] = ("pooled investment fund", "reits and finance", "other real estate",
                                       "investing", "commercial banking", "investment banking", "insurance",
                                       "oil and gas", "coal mining", "other banking and financial services")
FILING_POINTS: dict[str, int] = {
    "base": 4,                    # a Form D by a filer whose name pairs a trade with a platform word
    "offering_large": 1,          # the offering is R.FORM_D_LARGE_USD or more
    "new_entity": 1,              # the filer was formed in the filing year or the year before
    "domain_found": 2,            # the same name was registered as a .com in the kept feed days
    "amendment_only": -1,         # only an amendment (D/A) was seen in the window: an older raise
}
RECHECK_SETTING = "recheck:" + SLUG
RECHECK_LIMIT = 25
RECHECK_MAX = 200


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _num(v: Any) -> int | float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


# -- filing-first: queries ---------------------------------------------------------------

def platform_words(suffixes: Any = None) -> tuple[str, ...]:
    """The domain filter's suffix words (or the run's own), plus FILING_PLATFORM_EXTRA."""
    return tuple(dict.fromkeys(R.suffix_words(suffixes) + FILING_PLATFORM_EXTRA))


def filing_queries(trades: Any = None, suffixes: Any = None) -> list[dict[str, Any]]:
    """One EDGAR full-text query per trade: every keyword of the trade paired with every
    platform word as an exact phrase, joined with OR. Returns [{trade, query, phrases}],
    in trade order, so the search is the same every run."""
    src = trades if isinstance(trades, dict) and trades else R.DEFAULT_TRADES
    plat = platform_words(suffixes)
    out = []
    for label, kws in src.items():
        kws = kws if isinstance(kws, (list, tuple)) else [kws]
        words = list(dict.fromkeys(" ".join(str(k or "").lower().split()) for k in kws))
        words = [k for k in words if len(R._flat(k)) >= 3 and '"' not in k]
        phrases = [f'"{k} {p}"' for k in words for p in plat]
        if phrases:
            out.append({"trade": str(label).strip().lower(), "query": " OR ".join(phrases), "phrases": len(phrases)})
    return out


def queries_for_day(plan: list[dict[str, Any]], day: date | None, cap: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(run, skipped): at most 'cap' queries per run, so the SEC is asked a bounded, polite
    number of times. When there are more trades than that, the queries run are a window
    that rotates with the as-of day (deterministic: a replay of a day asks the same
    queries), and two consecutive days together cover every trade, well inside the
    30-day search window. The skipped ones are returned so the run can say which."""
    cap = max(1, int(cap))
    if len(plan) <= cap:
        return list(plan), []
    start = ((day.toordinal() if day else 0) * cap) % len(plan)
    order = plan[start:] + plan[:start]
    run = {id(q) for q in order[:cap]}
    return [q for q in plan if id(q) in run], [q for q in plan if id(q) not in run]


# -- filing-first: the name filter -----------------------------------------------------------

def _find_trade(toks: list[str], keywords: list[tuple[str, str]]) -> tuple[int, int, str, str] | None:
    """The first trade keyword found as whole words: (start, end, keyword, trade label).
    Keywords come longest first, so 'garage door' wins over 'garage'."""
    for kw, label in keywords:
        for i in range(len(toks)):
            acc = ""
            for j in range(i, min(len(toks), i + 4)):
                acc += toks[j]
                if acc == kw or acc == kw + "s":
                    return i, j + 1, " ".join(toks[i:j + 1]), label
                if len(acc) > len(kw) + 1:
                    break
    return None


def classify_filer(entity: Any, trades: Any = None, suffixes: Any = None) -> dict[str, Any]:
    """Does this Form D filer's name read like a roll-up operating company?

    status 'kept': a trade keyword, as whole words, followed later in the name by a
    platform word, and none of the excluded words. A sponsor's vehicle for one platform
    ('Apex Roofing Group Investors, LP') is kept too, with its word in 'vehicle'. 'excluded': it has the trade and the
    platform word but also a word that marks a fund, a real estate vehicle, a crypto
    issuer and so on (reason says which). 'ignored': no trade or no platform word (reason
    says which). Legal forms and series numbers (LLC, LP, Inc, I, II) are ignored."""
    toks = R.entity_tokens(entity)
    out: dict[str, Any] = {"entity": str(entity or "")[:200], "status": "ignored", "reason_code": None,
                           "reason": "", "trade": None, "keyword": None, "platform_word": None,
                           "name": None, "words": [], "initials": None, "vehicle": None}
    if not toks:
        out.update(reason_code="no_name", reason="the filing has no filer name")
        return out
    hit = _find_trade(toks, R.trade_keywords(trades))
    plat = platform_words(suffixes)
    if hit is None:
        out.update(reason_code="no_trade", reason="no trade keyword in the filer's name")
        return out
    start, end, kw, label = hit
    out.update(trade=label, keyword=kw)
    after = [(i, t) for i, t in enumerate(toks) if i >= end and (t in plat or (t.endswith("s") and t[:-1] in plat))]
    if not after:
        before = next((t for t in toks[:start] if t in plat), None)
        out.update(reason_code="no_platform_word",
                   reason=(f"'{before}' comes before the trade word '{kw}', which reads like one shop, not a group"
                           if before else f"trade word '{kw}' but none of {'/'.join(plat)} after it"))
        return out
    pi, pword = after[0]
    out["platform_word"] = pword
    # words after the whole brand that name the platform's own vehicle are not a reason to exclude
    vehicle = next((t for t in toks[pi + 1:] if t in PLATFORM_VEHICLE_WORDS), None) or next(
        (" ".join(p) for p in zip(toks[pi + 1:], toks[pi + 2:]) if p in PLATFORM_VEHICLE_PAIRS), None)
    bad = next((t for i, t in enumerate(toks) if t in EXCLUDE_WORDS
                and not (i > pi and t in PLATFORM_VEHICLE_WORDS)), None)
    why = EXCLUDE_WORDS[bad] if bad else None
    if why is None:
        pair = next(((a, b) for i, (a, b) in enumerate(zip(toks, toks[1:])) if (a, b) in EXCLUDE_PAIRS
                     and not (i > pi and (a, b) in PLATFORM_VEHICLE_PAIRS)), None)
        if pair:
            why, bad = EXCLUDE_PAIRS[pair], " ".join(pair)
    if why is None and any(w in "".join(toks) for w in R.SPAM_WORDS):
        why, bad = "spam word", next(w for w in R.SPAM_WORDS if w in "".join(toks))
    if why:
        out.update(status="excluded", reason_code="excluded_word",
                   reason=f"{why}: the name has '{bad}'")
        return out
    # the brand: everything up to and including the platform word, without a leading "the"
    brand = toks[1 if toks[0] == "the" and pi > 0 else 0:pi + 1]
    out.update(status="kept", reason_code=None, words=brand, vehicle=vehicle,
               name=" ".join("HVAC" if w == "hvac" else w.upper() if len(w) <= 2 and w.isalpha() and w not in ("of", "in", "at", "to")
                             else w.capitalize() for w in brand),
               initials="".join(w[0] for w in brand if w[0].isalpha()).upper(),
               reason=f"trade word '{kw}' ({label}) followed by '{pword}' in the filer's name"
                      + (f"; '{vehicle}' marks a sponsor's vehicle for this one platform" if vehicle else ""))
    return out


def industry_exclusion(industry: Any, vehicle: Any = None) -> str | None:
    """Why the filer's own industry tick box rules it out, or None. A platform's own vehicle
    (classify_filer's 'vehicle') may tick a fund box: that is what such a vehicle is."""
    ind = " ".join(str(industry or "").lower().split())
    if vehicle and ind in PLATFORM_VEHICLE_INDUSTRIES:
        return None
    return f"the filing's industry group is '{industry}'" if ind and ind in EXCLUDE_INDUSTRIES else None


# -- filing-first: the matching domain ---------------------------------------------------------

def domain_candidates(words: list[str]) -> list[str]:
    """.com names a filer with this brand would most plainly register."""
    flat = "".join(R._flat(w) for w in words)
    return [flat + ".com", "-".join(R._flat(w) for w in words) + ".com"] if flat else []


def find_domains(wanted: dict[str, list[str]], as_of: date | None = None, days: int = FILING_ARCHIVE_DAYS,
                 archive: Any = None) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Look for each brand's plain .com in the feed days kept on disk (best effort,
    offline: only files already there are read). 'wanted' is {key: brand words}.
    Returns ({key: {domain, feed_date}}, {days_searched, first_day, last_day, note}).
    With an as-of day only feed days on or before it are read, so a replay stays honest."""
    from .connectors.rollup import feed_archive_dir, parse_nrd_text
    root = archive if archive is not None else feed_archive_dir()
    info: dict[str, Any] = {"days_searched": 0, "first_day": None, "last_day": None, "note": ""}
    names: dict[str, str] = {}
    for key, words in wanted.items():
        for d in domain_candidates(words):
            names.setdefault(d, key)
    found: dict[str, dict[str, Any]] = {}
    try:
        files = sorted(p for p in root.glob("*.txt") if R.parse_day(p.stem))
    except OSError:
        files = []
    end = as_of or _today()
    files = [p for p in files if end - timedelta(days=max(1, int(days))) <= R.parse_day(p.stem) <= end]
    if not files:
        info["note"] = "no kept feed days to search (the daily radar keeps each day it downloads)"
        return found, info
    info.update(days_searched=len(files), first_day=files[0].stem, last_day=files[-1].stem)
    if not names:
        return found, info
    for p in files:                       # oldest first, so the first sighting wins
        try:
            day_names = set(parse_nrd_text(p.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
        for d in names.keys() & day_names:
            found.setdefault(names[d], {"domain": d, "feed_date": p.stem})
    return found, info


# -- filing-first: score and signal ---------------------------------------------------------------

def score_filing(row: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
    """score = clamp(sum of points, 1, 10). Every factor is listed, also the ones that are
    unknown (0 points), so the reasons add up to the number (before the clamp)."""
    P = FILING_POINTS
    reasons = [R._reason("form_d_filer_name", P["base"], f"base: Form D filed {row.get('filed') or 'on an unknown date'} "
                                                         f"by '{row.get('entity')}': {row.get('reason')}", True)]
    amt = _num(row.get("amount"))
    if amt is None:
        reasons.append(R._reason("form_d_amount", 0, row.get("detail_note") or "amount not stated", False))
    elif amt >= R.FORM_D_LARGE_USD:
        reasons.append(R._reason("form_d_amount", P["offering_large"],
                                 f"offering of {R._money(amt)} is {R._money(R.FORM_D_LARGE_USD)} or more", True))
    else:
        reasons.append(R._reason("form_d_amount", 0, f"offering of {R._money(amt)} is under {R._money(R.FORM_D_LARGE_USD)}", True))
    year, filed = row.get("year_of_inc"), R.parse_day(row.get("filed"))
    if not isinstance(year, int) or filed is None:
        reasons.append(R._reason("entity_age", 0, "year of incorporation not known", False))
    elif filed.year - year <= 1:
        reasons.append(R._reason("entity_age", P["new_entity"], f"the filer was formed in {year}, the filing year or the year before", True))
    else:
        reasons.append(R._reason("entity_age", 0, f"the filer was formed in {year}", True))
    if row.get("forms") and all(f == "D/A" for f in row["forms"]):
        reasons.append(R._reason("filing_type", P["amendment_only"],
                                 "only an amendment (D/A) was filed in the window: the raise itself is older", True))
    else:
        reasons.append(R._reason("filing_type", 0, "a new Form D notice", True))
    dom = row.get("domain_match")
    if dom:
        reasons.append(R._reason("domain", P["domain_found"],
                                 f"{dom['domain']} was newly registered in the feed of {dom['feed_date']}", True))
    else:
        reasons.append(R._reason("domain", 0, row.get("domain_note") or "no matching new domain found",
                                 row.get("domain_checked") is True))   # False when no feed days were kept to search
    return max(1, min(10, sum(r["points"] for r in reasons))), reasons


def filing_key(row: dict[str, Any]) -> str | None:
    """Stable key for a filer: its SEC CIK (so a later amendment updates the same signal),
    or the accession number when the search gave no CIK."""
    cik = str(row.get("cik") or "").strip()
    if cik.isdigit():
        return "cik:" + cik.zfill(10)
    acc = str(row.get("accession") or "").strip()
    return "accession:" + acc if acc else None


def filing_signal(row: dict[str, Any], as_of: str | None) -> dict[str, Any]:
    """One filer -> a signal (docs/CONTRACTS.md shape) with origin 'filing'."""
    score, reasons = score_filing(row)
    dom = row.get("domain_match")
    evidence = [{"source": "edgar_form_d", "source_url": f.get("source_url"), "retrieved_at": f.get("retrieved_at") or _now(),
                 "fact": "form_d",
                 "data": {"entity": f.get("entity"), "form": f.get("form"), "filed": f.get("filed"),
                          "cik": f.get("cik"), "accession": f.get("accession"), "location": f.get("location"),
                          "inc_state": f.get("inc_state"), "query": f.get("query"), "found_by": "filing_first",
                          **({k: row.get(k) for k in ("amount", "amount_sold", "state", "jurisdiction", "entity_type",
                                                      "year_of_inc", "industry_group", "is_amendment",
                                                      "date_of_first_sale", "related_persons")}
                             if f.get("accession") == row.get("accession") and row.get("details_read") else {})}}
                for f in row.get("filings") or []]
    if dom:
        evidence.append({"source": "nrd_feed_archive", "source_url": None, "retrieved_at": _now(), "fact": "newly_registered",
                         "data": {"domain": dom["domain"], "feed_date": dom["feed_date"], "matched": "the filer's brand as a plain .com"}})
    first = row.get("first_filed") or row.get("filed") or as_of
    return {"key": filing_key(row), "entity": row.get("entity"), "trade": row.get("trade"), "score": score,
            "filed": row.get("filed"), "amount": _num(row.get("amount")), "state": row.get("state") or row.get("location"),
            "domain": dom["domain"] if dom else None, "kind": "filing", "origin": "filing",
            "first_seen": first, "last_seen": max(str(as_of or first), str(first)),
            "form_d_filed_on": row.get("first_filed") or row.get("filed"), "registered_on": None,
            "score_version": FILING_SCORE_VERSION, "filter_version": FILING_FILTER_VERSION,
            "related_persons": list(row.get("related_persons") or []),
            "reasons": reasons, "evidence": evidence}


def screen_filings(filings: list[dict[str, Any]], trades: Any = None, suffixes: Any = None,
                   as_of: date | None = None) -> dict[str, Any]:
    """Filter raw search hits in code. Returns {kept: one row per filer (earliest filing
    first), excluded: [...with reasons], ignored_counts, filed_later}. With an as-of day,
    filings dated after it are set aside in 'filed_later' and never become signals."""
    by_key: dict[str, dict[str, Any]] = {}
    excluded: list[dict[str, Any]] = []
    ignored: dict[str, int] = {}
    later: list[dict[str, Any]] = []
    for f in sorted((f for f in filings if isinstance(f, dict)), key=lambda f: (str(f.get("filed")), str(f.get("accession")))):
        c = classify_filer(f.get("entity"), trades, suffixes)
        if c["status"] == "ignored":
            ignored[c["reason_code"]] = ignored.get(c["reason_code"], 0) + 1
            continue
        slim = {"entity": c["entity"], "filed": f.get("filed"), "form": f.get("form"), "trade": c["trade"],
                "source_url": f.get("source_url")}
        if c["status"] == "excluded":
            excluded.append({**slim, "why_excluded": c["reason"]})
            continue
        filed = R.parse_day(f.get("filed"))
        if as_of is not None and (filed is None or filed > as_of):
            later.append({**slim, "days_after": (filed - as_of).days if filed else None})
            continue
        key = filing_key(f)
        if not key:
            ignored["no_identifier"] = ignored.get("no_identifier", 0) + 1
            continue
        row = by_key.get(key)
        if row is None:
            by_key[key] = {**f, **{k: c[k] for k in ("trade", "keyword", "platform_word", "name", "words", "initials", "vehicle", "reason")},
                           "first_filed": f.get("filed"), "forms": [f.get("form")], "filings": [f]}
        else:  # a later filing by the same filer: keep the earliest as the anchor, remember the latest
            row["forms"].append(f.get("form"))
            row["filings"].append(f)
            row.update(filed=f.get("filed"), accession=f.get("accession"), source_url=f.get("source_url"), form=f.get("form"))
    return {"kept": list(by_key.values()), "excluded": excluded, "ignored_counts": dict(sorted(ignored.items())),
            "filed_later": later}


def apply_details(row: dict[str, Any], detail: dict[str, Any] | None) -> str | None:
    """Copy a filing's own XML fields onto its row. Returns an exclusion reason when the
    filing's industry group says it is not an operating company, else None."""
    if not detail or not detail.get("found"):
        row["detail_note"] = "amount not checked (the filing's own XML could not be read)" if detail else "amount not checked"
        return None
    for k in ("amount", "amount_sold", "state", "jurisdiction", "entity_type", "year_of_inc", "industry_group",
              "fund_type", "is_amendment", "date_of_first_sale", "related_persons"):
        row[k] = detail.get(k)
    row["details_read"] = True
    return industry_exclusion(detail.get("industry_group"), row.get("vehicle"))


# -- re-check stored signals for a Form D filed later ---------------------------------------------

def signal_candidate(sig: dict[str, Any]) -> dict[str, Any] | None:
    """Rebuild the name, words and initials of a stored domain signal, for matching."""
    c = R.classify(str(sig.get("key") or ""))
    if c.get("status") == "flagged":
        return c
    name = next((str((e.get("data") or {}).get("name") or "") for e in sig.get("evidence") or []
                 if isinstance(e, dict) and e.get("fact") == "newly_registered"), "")
    words = [R._flat(w) for w in name.split() if R._flat(w)]
    if len(words) < 2:
        return None
    return {"domain": sig.get("key"), "name": name, "words": words,
            "initials": "".join(w[0] for w in words if w[0].isalpha()).upper()}


def _form_d_evidence(sig: dict[str, Any]) -> list[dict[str, Any]]:
    return [e for e in sig.get("evidence") or [] if isinstance(e, dict) and e.get("fact") in ("form_d", "form_d_filed_later")
            and isinstance(e.get("data"), dict)]


def earliest_form_d(sig: dict[str, Any]) -> tuple[str | None, str | None]:
    """(date, match kind) of the earliest matched Form D on a signal. A full-name match is
    preferred over an initials match of any date, because initials collide."""
    rows = [(0 if (e["data"].get("match_kind") or e["data"].get("matched_on")) in ("full_name", "name", "supplied") else 1,
             str(e["data"].get("filed") or "")[:10], e["data"].get("match_kind") or e["data"].get("matched_on"))
            for e in _form_d_evidence(sig) if R.parse_day(e["data"].get("filed"))]
    if not rows:
        return None, None
    _, day, kind = sorted(rows)[0]
    return day, kind


def merge_recheck(sig: dict[str, Any], hits: list[dict[str, Any]], checked_on: str) -> dict[str, Any] | None:
    """Add newly found Form D filings to a stored signal. Returns the updated signal dict
    for Store.upsert_signals, or None when there is nothing new.

    The score can only stay or go up: the 'form_d' reason is replaced only by one worth
    more points, and every other reason is kept as stored, so the reasons still add up."""
    def idents(entity: Any, filed: Any, accession: Any, url: Any) -> set[str]:
        return {x for x in (str(accession or ""), str(url or ""),
                            f"{' '.join(R.entity_tokens(entity))}|{str(filed or '')[:10]}" if entity and filed else "") if x}
    known: set[str] = set()
    for e in _form_d_evidence(sig):
        known |= idents(e["data"].get("entity"), e["data"].get("filed"), e["data"].get("accession"), e.get("source_url"))
    first_seen = R.parse_day(sig.get("first_seen"))
    fresh = []
    for h in hits:
        mine = idents(h.get("entity"), h.get("filed"), h.get("accession"), h.get("source_url"))
        if not mine or mine & known:
            continue
        known |= mine
        filed = R.parse_day(h.get("filed"))
        gap = (filed - first_seen).days if filed and first_seen else None
        fresh.append({**h, "days_after_first_seen": gap,
                      "timing": "filed_later" if gap is not None and gap > 0 else "on_or_before_first_seen"})
    if not fresh:
        return None
    evidence = list(sig.get("evidence") or [])
    for h in fresh:
        evidence.append({"source": "edgar_form_d", "source_url": h.get("source_url"),
                         "retrieved_at": h.get("retrieved_at") or _now(), "fact": "form_d",
                         "data": {**{k: h.get(k) for k in ("entity", "form", "filed", "amount", "amount_sold", "cik",
                                                           "accession", "location", "matched_on", "match_kind",
                                                           "match_confidence", "match_reason", "needs_corroboration",
                                                           "query", "days_after_first_seen", "timing")},
                                  "found_by": "recheck", "found_on": checked_on}})
    reasons = [dict(r) for r in sig.get("reasons") or [] if isinstance(r, dict)]
    best = sorted(fresh, key=lambda h: (h.get("matched_on") != "name", -(_num(h.get("amount")) or 0), str(h.get("filed"))))[0]
    kind = "form_d_name" if best.get("matched_on") == "name" else "form_d_initials"
    pts = int(R.POINTS.get(kind, 0))
    old = next((r for r in reasons if r.get("factor") == "form_d"), None)
    old_pts = old.get("points", 0) if old else 0
    gap = best.get("days_after_first_seen")
    when = (f"{gap} day(s) after the name was first seen" if isinstance(gap, int) and gap > 0
            else "on or before the day the name was first seen")
    how = ("by full name" if kind == "form_d_name"
           else "by initials only (weak: initials collide, read the filing and look for a corroborating fact)")
    if isinstance(old_pts, (int, float)) and pts > old_pts:
        new = [R._reason("form_d", pts, f"Form D filed {best.get('filed')} by '{best.get('entity')}', {when}, matched {how}; "
                                        f"{R._money(_num(best.get('amount')))} (found by the re-check of {checked_on})", True)]
        amt = _num(best.get("amount"))
        old_amt = next((r for r in reasons if r.get("factor") == "form_d_amount"), None)
        large = amt is not None and amt >= R.FORM_D_LARGE_USD
        if large or not (old_amt and old_amt.get("points", 0) > 0):
            new.append(R._reason("form_d_amount", int(R.POINTS.get("form_d_large", 0)) if large else 0,
                                 f"offering of {R._money(amt)} is {R._money(R.FORM_D_LARGE_USD)} or more" if large
                                 else ("amount not stated" if amt is None else f"offering under {R._money(R.FORM_D_LARGE_USD)}"),
                                 amt is not None))
            reasons = [r for r in reasons if r.get("factor") != "form_d_amount"]
        at = next((i for i, r in enumerate(reasons) if r.get("factor") == "form_d"), len(reasons))
        reasons = [r for r in reasons if r.get("factor") != "form_d"]
        reasons[at:at] = new
    total = sum(r.get("points", 0) for r in reasons if isinstance(r.get("points"), (int, float)))
    score = max(1, min(10, int(round(total))))
    if score < int(sig.get("score") or 1):      # never downgrade: keep the stored score and its reasons
        score, reasons = int(sig["score"]), [dict(r) for r in sig.get("reasons") or []]
    out = {"kind": sig.get("kind") or "domain", "key": sig.get("key"), "trade": sig.get("trade"), "score": score,
           "first_seen": sig.get("first_seen"), "last_seen": sig.get("last_seen"),
           "reasons": reasons, "evidence": evidence}
    for k in ("score_version", "filter_version", "registered_on", "origin"):
        if sig.get(k) is not None:
            out[k] = sig[k]
    out["form_d_filed_on"], out["form_d_match_kind"] = earliest_form_d(out)
    out["_new_filings"] = fresh
    return out


def _edgar_search(queries: list[str], since: str, until: str) -> list[dict[str, Any]]:
    from .connectors import run_connector
    data, _ = run_connector("edgar_form_d", {"queries": queries, "since": since, "until": until,
                                             "limit": 20, "fetch_amounts": False}, {})
    return data


def _edgar_details(urls: list[str]) -> list[dict[str, Any]]:
    from .connectors import run_connector
    data, _ = run_connector("edgar_form_d_details", {"urls": urls}, {})
    return data


def recheck_signals(store: Any, method: str = SLUG, *, limit: int = RECHECK_LIMIT, today: date | None = None,
                    offline: bool = False, search: Callable[[list[str], str, str], list[dict[str, Any]]] | None = None,
                    details: Callable[[list[str]], list[dict[str, Any]]] | None = None) -> dict[str, Any]:
    """Look for Form D filings made since each stored pending signal was first seen.

    Bounded: at most 'limit' signals per call (never more than RECHECK_MAX), the ones not
    checked for the longest first. Resumable: the day each signal was last checked is
    saved after every signal, so a run that stops half way carries on where it stopped, and
    a second run on the same day does nothing. Polite: every SEC call goes through the
    paced, cached connector. Honest: when the SEC cannot be reached the signals it could
    not check are left unchecked and 'sources_down' says why.

    Returns {status: 'ok' | 'partial', pending, due, checked, updated: [...], unchanged,
    not_checked, remaining, sources_down, note}."""
    from .connectors import ConnectorUnavailable
    day = today or _today()
    search = search or _edgar_search
    details = details or _edgar_details
    cap = max(1, min(RECHECK_MAX, int(limit)))
    state = store.get_setting(RECHECK_SETTING, {}) or {}
    state = state if isinstance(state, dict) else {}
    pending = [s for s in store.search_signals(method, outcome="pending", limit=100000) if s.get("kind") == "domain"]
    alive = {s["signal_id"] for s in pending}
    state = {k: v for k, v in state.items() if k in alive}      # forget signals that are no longer pending
    due = [s for s in pending if str((state.get(s["signal_id"]) or {}).get("checked_through") or "") < day.isoformat()]
    due.sort(key=lambda s: (str((state.get(s["signal_id"]) or {}).get("checked_through") or ""), s["first_seen"], s["key"]))
    out: dict[str, Any] = {"status": "ok", "method": method, "as_of": day.isoformat(), "pending": len(pending),
                           "due": len(due), "checked": 0, "updated": [], "unchanged": 0, "not_checked": 0,
                           "skipped": [], "remaining": 0, "sources_down": {}, "note": ""}
    if offline:
        out.update(status="partial", not_checked=len(due), remaining=len(due),
                   sources_down={"edgar_form_d": "not checked (offline)"},
                   note="Offline: no signal was re-checked.")
        return out
    fails = 0
    for n, sig in enumerate(due):
        if n >= cap:
            break
        sid = sig["signal_id"]
        cand = signal_candidate(sig)
        first = R.parse_day(sig.get("first_seen"))
        queries = R.form_d_queries(cand) if cand else []
        if not cand or not first or not queries:
            out["skipped"].append({"signal_id": sid, "key": sig["key"], "why": "no name to search for"})
            state[sid] = {"checked_through": day.isoformat(), "checked_at": _now()}
            store.set_setting(RECHECK_SETTING, state)
            continue
        prev = R.parse_day((state.get(sid) or {}).get("checked_through"))
        if (state.get(sid) or {}).get("found") and not any(e["data"].get("found_by") == "recheck" for e in _form_d_evidence(sig)):
            prev = None   # a later radar run replaced the evidence this job had added: look again from the start
        # First visit: also cover the 12 months before the sighting, in case the daily run
        # could not check then. Later visits: from the last check, with a week of overlap
        # for filings that reach the index late.
        since = (prev - timedelta(days=7)) if prev else first - timedelta(days=R.FORM_D_WINDOW_DAYS)
        try:
            found = search(queries, since.isoformat(), day.isoformat())
        except ConnectorUnavailable as e:        # not configured (GETEM_CONTACT) or switched off: stop
            out["sources_down"]["edgar_form_d"] = f"unavailable: {str(e)[:200]}"
            break
        except Exception as e:                   # network or SEC trouble: missing evidence, not a crash
            fails += 1
            out["sources_down"].setdefault("edgar_form_d", f"failed: {type(e).__name__}: {str(e)[:160]}")
            if fails >= 2:
                break
            continue
        fails = 0
        out["checked"] += 1
        hits = []
        for h in found or []:
            m = R.explain_match(h.get("entity"), cand)
            if m["matched_on"]:
                hits.append({**h, **m})
        merged = merge_recheck(sig, hits, day.isoformat()) if hits else None
        if merged:
            fresh = merged.pop("_new_filings")
            urls = [h["source_url"] for h in fresh if str(h.get("source_url") or "").endswith(".xml")][:3]
            if urls:                             # amounts for the new filings only; a failure leaves them unknown
                try:
                    got = {d.get("source_url"): d for d in details(urls) or [] if d.get("found")}
                except Exception as e:
                    got = {}
                    out["sources_down"].setdefault("edgar_form_d_details", f"failed: {type(e).__name__}: {str(e)[:160]}")
                if got:
                    hits = [{**h, **{k: got[h["source_url"]].get(k) for k in ("amount", "amount_sold")}}
                            if h.get("source_url") in got else h for h in hits]
                    merged = merge_recheck(sig, hits, day.isoformat())
                    fresh = merged.pop("_new_filings")
            store.upsert_signals(method, [merged])
            out["updated"].append({
                "signal_id": sid, "key": sig["key"], "first_seen": sig["first_seen"],
                "score_before": sig["score"], "score_after": merged["score"],
                "form_d_filed_on": merged["form_d_filed_on"], "match_kind": merged["form_d_match_kind"],
                "filings": [{"entity": h.get("entity"), "filed": h.get("filed"), "match_kind": h.get("match_kind"),
                             "days_after_first_seen": h.get("days_after_first_seen"), "amount": _num(h.get("amount")),
                             "source_url": h.get("source_url")} for h in fresh]})
        else:
            out["unchanged"] += 1
        state[sid] = {"checked_through": day.isoformat(), "checked_at": _now(),
                      "found": sum(e["data"].get("found_by") == "recheck" for e in _form_d_evidence(merged or sig))}
        store.set_setting(RECHECK_SETTING, state)
    done = out["checked"] + len(out["skipped"])
    out["remaining"] = len(due) - done
    if out["sources_down"]:
        out["status"] = "partial"
        out["not_checked"] = out["remaining"]
        out["note"] = ("SOURCES DOWN, not every signal was re-checked: "
                       + "; ".join(f"{k} ({v})" for k, v in sorted(out["sources_down"].items())))
    elif out["remaining"]:
        out["note"] = f"{out['remaining']} more signal(s) are due; they are next in line (limit was {cap})."
    return out
