"""Roll-Up Radar logic: the name filter and the 1-10 score. Pure code, no network, no LLM.

The filter keeps .com names that pair a local trade keyword with one of the suffix words
(group, partners, holdings, alliance, brands), drops spam patterns, and explains every
near miss. The score is base + adjustments, clamped to 1..10, and the reasons list
always adds up to the number (docs/CONTRACTS.md section 3).
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

DEFAULT_SUFFIXES: tuple[str, ...] = ("group", "partners", "holdings", "alliance", "brands")

# canonical trade label -> keywords looked for inside the name (spaces and hyphens ignored)
DEFAULT_TRADES: dict[str, tuple[str, ...]] = {
    "roofing": ("roofing", "roofer", "roof"),
    "garage door": ("garage door", "overhead door", "garage"),
    "hvac": ("hvac", "heating", "cooling", "air conditioning"),
    "plumbing": ("plumbing", "plumber"),
    "pest control": ("pest control", "exterminator", "termite", "pest"),
    "landscaping": ("landscaping", "landscape", "lawn care", "lawn"),
    "fencing": ("fencing", "fence"),
    "pool": ("pool",),
    "auto glass": ("auto glass", "windshield"),
    "dental": ("dental", "dentist", "orthodontic"),
    "veterinary": ("veterinary", "animal hospital", "vet"),
    "electrical": ("electrician", "electrical", "electric"),
    "windows": ("window",),
    "doors": ("door",),
    "glass": ("glass",),
    "waterproofing": ("waterproofing",),
    "paving": ("paving", "asphalt"),
    "tree care": ("tree service", "tree care", "arborist"),
    "painting": ("painting", "painter"),
    "flooring": ("flooring",),
    "restoration": ("restoration",),
    "septic": ("septic",),
    "car wash": ("car wash",),
    "collision repair": ("collision", "auto body"),
    "insulation": ("insulation",),
    "concrete": ("concrete",),
    "solar": ("solar",),
    "locksmith": ("locksmith",),
    "towing": ("towing",),
    "cleaning": ("janitorial", "cleaning"),
}

# A keyword found only inside one of these longer words is not a trade hit.
NOT_INSIDE: dict[str, tuple[str, ...]] = {
    "vet": ("velvet", "corvette", "vette", "veteran", "vetted", "vetting", "covet", "rivet", "civet",
            "duvet", "privet", "helvet", "olivet", "svet"),
    "door": ("outdoor", "indoor", "doordash", "doorstep", "doorbell", "doorway"),
    "pool": ("liverpool", "blackpool", "hartlepool", "whirlpool", "carpool", "spool", "pooling",
             "poole", "cesspool"),
    "pest": ("budapest", "tempest", "pester", "pesto", "deepest", "cheapest", "steepest", "ropest"),
    "dental": ("accidental", "incidental", "coincidental", "transcendental", "occidental"),
    "roofing": ("proofing",),
    "roofer": ("proofer",),
    "roof": ("proof",),
    "fence": ("offence", "defence"),
    "fencing": ("offencing",),
    "glass": ("glasses", "eyeglass", "sunglass", "hourglass", "fiberglass", "fibreglass", "douglass"),
    "window": ("windows10", "windows11", "windowsphone", "windowsserver"),
    "electric": ("electricvehicle", "electriccar", "electricbike", "electricscooter", "electricguitar"),
    "lawn": ("lawndale",),
    "solar": ("solaris", "solarium"),
    "painter": ("painterly",),
    "cooling": ("schooling",),
    "heating": ("cheating", "sheathing"),
    "garage": ("garageband", "garagesale"),
    "concrete": ("concretely",),
    "collision": ("collisions",),
}

# Short keywords (four letters or fewer) must sit at a word edge, or be followed by a
# suffix word or one of these, so "vet" in a random string is not a trade hit.
TRADE_FOLLOWERS: tuple[str, ...] = (
    "services", "service", "care", "repair", "supply", "pros", "clinic", "clinics", "hospital",
    "solutions", "company", "works", "builders", "contractors", "experts", "masters", "control",
    "specialists", "systems", "installers", "medical", "management", "maintenance")

# Finance words that often sit in fund names. They are NOT suffix words: a name with a trade
# and only one of these is a near miss, and the reason says so.
FINANCE_WORDS: tuple[str, ...] = ("capital", "equity", "ventures", "investments", "acquisitions",
                                  "acquisition", "invest", "fund")

TRAILING_FILLERS: tuple[str, ...] = ("llc", "inc", "co", "corp", "usa", "us", "hq")
SPAM_WORDS: tuple[str, ...] = ("casino", "porn", "xxx", "viagra", "escort", "jackpot", "poker", "slots",
                               "togel", "judi", "bitcoin", "crypto", "forex", "coupon", "payday")

# Registrars used mostly by corporate legal and brand teams (not retail registrars).
CORPORATE_REGISTRARS: tuple[str, ...] = ("markmonitor", "csc corporate domains", "com laude", "safenames",
                                         "nom-iq", "brandsight", "godaddy corporate domains",
                                         "corporation service company")

DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$")
NEAR_MISS_ORDER = ("spam", "not_com", "suffix_before_trade", "keyword_inside_word", "no_trade", "no_suffix")
NEAR_MISS_LIMIT = 40

# -- score table: factor -> points (all whole numbers, so rounding never surprises) --------
BASE_POINTS = 3
POINTS: dict[str, int] = {
    "registered_recent": 1,       # RDAP registration within RECENT_DAYS of the feed date
    "registered_old": -1,         # RDAP registration more than OLD_DAYS before the feed date
    "corporate_registrar": 1,     # registrar is a corporate brand-protection registrar
    "site_live": 1,               # the site answers with a real page
    "site_parked": -1,            # the site is a parking / for-sale page
    "certificate_issued": 1,      # a TLS certificate exists (only when the site is not already live)
    "form_d_name": 3,             # a Form D in the last 12 months by an entity with this name
    "form_d_initials": 2,         # ... or only its initials (weaker: initials collide)
    "form_d_large": 1,            # that filing's offering is FORM_D_LARGE_USD or more
    "pe_signals": 2,              # PE/IB background signals, only when supplied by the user
}
RECENT_DAYS = 30
OLD_DAYS = 365
FORM_D_WINDOW_DAYS = 365
FORM_D_LARGE_USD = 10_000_000


def _flat(word: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(word or "").lower())


def trade_keywords(override: Any = None) -> list[tuple[str, str]]:
    """[(keyword, label)], longest keyword first. 'override' is {label: [keywords]} (or
    {label: "keyword"}); an empty or unusable override falls back to DEFAULT_TRADES."""
    out: dict[str, str] = {}
    if isinstance(override, dict):
        for label, kws in override.items():
            lab = str(label or "").strip().lower()
            for kw in (kws if isinstance(kws, (list, tuple)) else [kws]):
                k = _flat(kw)
                if lab and len(k) >= 3:
                    out.setdefault(k, lab)
    if not out:
        for label, kws in DEFAULT_TRADES.items():
            for kw in kws:
                out.setdefault(_flat(kw), label)
    return sorted(out.items(), key=lambda kv: (-len(kv[0]), kv[0]))


def suffix_words(override: Any = None) -> tuple[str, ...]:
    words = [_flat(w) for w in override] if isinstance(override, (list, tuple)) else []
    words = [w for w in dict.fromkeys(words) if len(w) >= 3]
    return tuple(words) or DEFAULT_SUFFIXES


def clean_domain(line: Any) -> str | None:
    """A lower-case domain name, or None for blanks, comments and junk lines."""
    d = str(line or "").strip().lower().rstrip(".")
    if not d or d.startswith("#"):
        return None
    d = d.split()[0].split(",")[0]
    return d if DOMAIN_RE.match(d) else None


def _occurrences(hay: str, needle: str) -> list[int]:
    out, i = [], hay.find(needle)
    while i != -1:
        out.append(i)
        i = hay.find(needle, i + 1)
    return out


def _tokens(sld: str) -> tuple[str, set[int], set[int]]:
    """The name without hyphens, plus where hyphen-separated words start and end in it."""
    flat, starts, ends, pos = "", set(), set(), 0
    for tok in sld.split("-"):
        if not tok:
            continue
        starts.add(pos)
        pos += len(tok)
        ends.add(pos)
        flat += tok
    return flat, starts, ends


def find_suffixes(flat: str, suffixes: tuple[str, ...]) -> list[tuple[int, int, str]]:
    found = []
    for w in suffixes:
        for i in _occurrences(flat, w):
            end = i + len(w)
            if not w.endswith("s") and flat.startswith("s", end):
                end += 1  # "groups"
            found.append((i, end, w))
    return sorted(found)


def find_trades(flat: str, starts: set[int], ends: set[int], keywords: list[tuple[str, str]],
                suffixes: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[str]]:
    """Trade hits (longest keywords first, no overlaps) and the reasons hits were rejected."""
    hits: list[dict[str, Any]] = []
    rejected: list[str] = []
    taken: list[tuple[int, int]] = []
    for kw, label in keywords:
        for i in _occurrences(flat, kw):
            end = i + len(kw)
            if any(i < b and a < end for a, b in taken):
                continue
            inside = next((w for w in NOT_INSIDE.get(kw, ())
                           if any(j <= i and end <= j + len(w) for j in _occurrences(flat, w))), None)
            if inside:
                rejected.append(f"'{kw}' is only part of the word '{inside}', which is not a trade")
                taken.append((i, end))
                continue
            if len(kw) <= 4:
                rest = flat[end + 1:] if flat.startswith("s", end) else flat[end:]
                edge = (i in starts or end in ends or (end + 1 in ends and flat.startswith("s", end))
                        or any(rest.startswith(w) for w in suffixes + TRADE_FOLLOWERS))
                if not edge:
                    rejected.append(f"'{kw}' sits in the middle of a longer word, so it is not read as a trade")
                    continue
            taken.append((i, end))
            hits.append({"start": i, "end": end, "keyword": kw, "trade": label})
    return hits, rejected


def spam_reason(sld: str, leftover: list[str]) -> str | None:
    """Why a name looks like parked spam or machine-made junk, or None."""
    flat = sld.replace("-", "")
    if sld.startswith("xn--"):
        return "punycode name"
    if re.search(r"\d{4,}", sld):
        return "long run of digits"
    if sld.count("-") >= 3:
        return "three or more hyphens"
    if len(sld) > 45:
        return "very long name"
    if re.search(r"(.)\1{3,}", sld):
        return "the same character four or more times in a row"
    if len(re.findall(r"\d+", sld)) >= 2 or (flat and sum(c.isdigit() for c in flat) / len(flat) > 0.3):
        return "digits mixed through the name"
    word = next((w for w in SPAM_WORDS if w in flat), None)
    if word:
        return f"spam word '{word}'"
    for chunk in leftover:
        letters = re.sub(r"[^a-z]", "", chunk)
        if re.search(r"[^aeiouy]{6,}", letters) or (len(letters) >= 5 and not re.search(r"[aeiouy]", letters)):
            return f"gibberish letters ('{chunk}')"
    return None


def _words(flat: str, starts: set[int], spans: list[tuple[int, int]]) -> list[str]:
    cuts = sorted({0, len(flat), *starts, *(p for s in spans for p in s)})
    words: list[str] = []
    for a, b in zip(cuts, cuts[1:]):
        w = flat[a:b]
        if w == "s" and words:
            words[-1] += "s"
        elif w:
            words.append(w)
    return words


def classify(domain: str, keywords: list[tuple[str, str]] | None = None,
             suffixes: tuple[str, ...] | None = None) -> dict[str, Any]:
    """Decide one name. status is 'flagged', 'near_miss' (with a why-not reason) or 'ignored'."""
    keywords = keywords if keywords is not None else trade_keywords()
    suffixes = suffixes or DEFAULT_SUFFIXES
    out: dict[str, Any] = {"domain": domain, "status": "ignored", "trade": None, "keyword": None,
                           "suffix": None, "reason_code": None, "reason": None}
    d = clean_domain(domain)
    if not d:
        return out
    labels = d.split(".")
    sld, tld = labels[-2], labels[-1]
    out["domain"] = d
    flat, starts, ends = _tokens(sld)
    hits, rejected = find_trades(flat, starts, ends, keywords, suffixes)
    sfx = find_suffixes(flat, suffixes)
    if not hits and not sfx:
        return out
    # best pair: a trade word followed (anywhere later in the name) by a suffix word
    pair = None
    for h in sorted(hits, key=lambda h: (-len(h["keyword"]), h["start"])):
        after = [s for s in sfx if s[0] >= h["end"]]
        if after:
            pair = (h, after[0])
            break
    primary = pair[0] if pair else (sorted(hits, key=lambda h: (-len(h["keyword"]), h["start"]))[0] if hits else None)
    suffix = pair[1] if pair else (sfx[-1] if sfx else None)
    spans = [(x["start"], x["end"]) for x in ([primary] if primary else [])] + ([suffix[:2]] if suffix else [])
    words = _words(flat, starts, spans)
    matched = {flat[a:b] for a, b in spans}
    spam = spam_reason(sld, [w for w in words if w not in matched])
    if primary:
        out.update(trade=primary["trade"], keyword=primary["keyword"])
    if suffix:
        out["suffix"] = suffix[2]
    is_com = tld == "com" and len(labels) == 2
    listed = "/".join(suffixes)

    def near(code: str, reason: str) -> dict[str, Any]:
        out.update(status="near_miss", reason_code=code, reason=reason)
        return out

    if pair:
        if is_com and not spam:
            name_words = [w for w in words if w not in TRAILING_FILLERS or w in matched]
            out.update(status="flagged", words=name_words,
                       name=" ".join(w.upper() if w == "hvac" else w.capitalize() for w in name_words),
                       initials="".join(w[0] for w in name_words if w[0].isalpha()).upper(),
                       reason=f"trade word '{primary['keyword']}' ({primary['trade']}) followed by '{suffix[2]}'")
            return out
        if is_com:
            return near("spam", f"trade '{primary['keyword']}' and suffix '{suffix[2]}' are both there, "
                                f"but the name matches a spam pattern: {spam}")
        if not spam:
            return near("not_com", f"trade '{primary['keyword']}' and suffix '{suffix[2]}' are both there, "
                                   f"but it is .{tld}, and only .com names are flagged")
        return out
    if not is_com or spam:
        return out
    if hits and sfx:
        return near("suffix_before_trade",
                    f"'{suffix[2]}' comes before the trade word '{primary['keyword']}', which reads like a "
                    f"one-shop name (for example 'Alliance Roofing'), not a group")
    if sfx and rejected:
        return near("keyword_inside_word", f"has '{suffix[2]}' but no trade: {rejected[0]}")
    if hits:
        fin = next((w for w in FINANCE_WORDS if w in flat), None)
        extra = (f"; it has the finance word '{fin}', which is not on the suffix list "
                 f"(add it to 'suffixes' to flag names like this)") if fin else ""
        return near("no_suffix", f"trade word '{primary['keyword']}' ({primary['trade']}) but none of "
                                 f"{listed}{extra}")
    # suffix only: worth listing when the suffix ends the name (helps tune the trade list)
    last = sfx[-1]
    tail = flat[last[1]:]
    if last[1] in ends or tail in TRAILING_FILLERS:
        return near("no_trade", f"ends in '{last[2]}' but has no known trade keyword")
    return out


def filter_domains(domains: list[Any], trades: Any = None, suffixes: Any = None) -> dict[str, Any]:
    """Run the filter over a whole feed. Deterministic; input order is kept."""
    kws, sfx = trade_keywords(trades), suffix_words(suffixes)
    flagged: list[dict[str, Any]] = []
    near: list[dict[str, Any]] = []
    seen: set[str] = set()
    scanned = com = 0
    for raw in domains:
        d = clean_domain(raw)
        if not d or d in seen:
            continue
        seen.add(d)
        scanned += 1
        com += d.endswith(".com") and d.count(".") == 1
        flat = d.replace("-", "")
        if not any(w in flat for w in sfx) and not any(k in flat for k, _ in kws):
            continue  # fast path: nothing to look at
        c = classify(d, kws, sfx)
        if c["status"] == "flagged":
            flagged.append(c)
        elif c["status"] == "near_miss":
            near.append({"domain": c["domain"], "reason_code": c["reason_code"], "trade": c["trade"],
                         "why_not_flagged": c["reason"]})
    counts: dict[str, int] = {}
    for n in near:
        counts[n["reason_code"]] = counts.get(n["reason_code"], 0) + 1
    near.sort(key=lambda n: NEAR_MISS_ORDER.index(n["reason_code"]))  # stable: closest misses first
    return {"scanned": scanned, "com_scanned": com, "flagged": flagged, "near_misses": near[:NEAR_MISS_LIMIT],
            "near_miss_total": len(near), "near_miss_counts": dict(sorted(counts.items())),
            "trade_keywords": len(kws), "suffixes": list(sfx)}


# -- matching and scoring ------------------------------------------------------------------

def parse_day(v: Any) -> date | None:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v or "").strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def form_d_queries(cand: dict[str, Any], limit: int = 3) -> list[str]:
    """EDGAR search phrases for a flagged name: the full name, then its initials
    (e.g. "GGG I LLC" for Guild Garage Group)."""
    name, ini = str(cand.get("name") or "").strip(), str(cand.get("initials") or "")
    qs = [f'"{name}"'] if name else []
    if len(ini) >= 3:
        qs += [f'"{ini} I LLC"', f'"{ini} Holdings"']
    return qs[:limit]


def match_entity(entity: Any, cand: dict[str, Any]) -> str | None:
    """'name' when the filer's name holds the whole brand, 'initials' when it starts with
    the brand's initials as a word of its own, else None."""
    toks = re.findall(r"[a-z0-9]+", str(entity or "").lower())
    brand = "".join(cand.get("words") or [])
    if brand and brand in "".join(toks):
        return "name"
    ini = str(cand.get("initials") or "").lower()
    if len(ini) >= 3 and toks and toks[0] == ini:
        return "initials"
    return None


def _reason(factor: str, points: int, detail: str) -> dict[str, Any]:
    return {"factor": factor, "points": points, "detail": detail}


def _money(n: Any) -> str:
    return f"${n:,.0f}" if isinstance(n, (int, float)) and not isinstance(n, bool) else "amount not stated"


def score_candidate(cand: dict[str, Any], enr: dict[str, Any], feed_date: str | None) -> tuple[int, list[dict[str, Any]]]:
    """score = clamp(round(base + sum(points)), 1, 10). Every factor is listed, including
    the ones that were not checked (0 points), so the list explains the number.

    'enr' holds what was found for this name: rdap / site / cert (a record or None),
    form_d (list) and pe_signals (list), each with a '<name>_note' saying why it is absent."""
    day = parse_day(feed_date)
    reasons = [_reason("trade_suffix_match", BASE_POINTS, f"base: {cand.get('reason') or 'trade + suffix match'}")]

    rdap = enr.get("rdap")
    if not rdap:
        reasons.append(_reason("registration", 0, enr.get("rdap_note") or "not checked"))
    elif rdap.get("found") is False:
        reasons.append(_reason("registration", 0, "no RDAP record found for this name"))
    else:
        reg = parse_day(rdap.get("registered"))
        if reg is None or day is None:
            reasons.append(_reason("registration", 0, "RDAP gave no usable registration date"
                                   if reg is None else f"registered {reg}; no feed date to compare with"))
        else:
            age = (day - reg).days
            if age <= RECENT_DAYS:
                reasons.append(_reason("registration", POINTS["registered_recent"],
                                       f"registered {reg}, within {RECENT_DAYS} days of the feed date"))
            elif age > OLD_DAYS:
                reasons.append(_reason("registration", POINTS["registered_old"],
                                       f"registered {reg}, more than {OLD_DAYS} days before the feed date (not a new name)"))
            else:
                reasons.append(_reason("registration", 0, f"registered {reg}, {age} days before the feed date"))
        registrar = str(rdap.get("registrar") or "")
        if not registrar:
            reasons.append(_reason("registrar", 0, "registrar not stated"))
        elif any(c in registrar.lower() for c in CORPORATE_REGISTRARS):
            reasons.append(_reason("registrar", POINTS["corporate_registrar"],
                                   f"{registrar} is a corporate brand-protection registrar"))
        else:
            reasons.append(_reason("registrar", 0, f"{registrar} is a general retail registrar"))

    site = enr.get("site")
    live = False
    if not site:
        reasons.append(_reason("site", 0, enr.get("site_note") or "not checked"))
    elif site.get("parked"):
        reasons.append(_reason("site", POINTS["site_parked"], "the site is a parking or for-sale page"))
    elif isinstance(site.get("status"), int) and 200 <= site["status"] < 400:
        live = True
        reasons.append(_reason("site", POINTS["site_live"], f"the site is live (HTTP {site['status']})"))
    elif isinstance(site.get("status"), int):
        reasons.append(_reason("site", 0, f"the site answered HTTP {site['status']}"))
    else:
        reasons.append(_reason("site", 0, "no response from the site (new names often have none yet)"))

    cert = enr.get("cert")
    if not cert:
        reasons.append(_reason("certificate", 0, enr.get("cert_note") or "not checked"))
    elif not cert.get("certificates"):
        reasons.append(_reason("certificate", 0, "no TLS certificate issued yet"))
    elif live:
        reasons.append(_reason("certificate", 0, f"{cert['certificates']} TLS certificate(s) issued; "
                                                 "already counted under the live site"))
    else:
        reasons.append(_reason("certificate", POINTS["certificate_issued"],
                               f"{cert['certificates']} TLS certificate(s) issued (first {cert.get('first_issued') or 'date unknown'}): "
                               "someone is setting the site up"))

    filings = [f for f in (enr.get("form_d") or []) if isinstance(f, dict)]
    since = day - timedelta(days=FORM_D_WINDOW_DAYS) if day else None
    recent = [f for f in filings if parse_day(f.get("filed")) and (since is None or parse_day(f.get("filed")) >= since)]
    if not filings:
        reasons.append(_reason("form_d", 0, enr.get("form_d_note") or "not checked"))
    elif not recent:
        reasons.append(_reason("form_d", 0, f"{len(filings)} Form D filing(s) matched, but none in the last 12 months"))
    else:
        best = sorted(recent, key=lambda f: (f.get("matched_on") != "name", -(f.get("amount") or 0),
                                             str(f.get("filed"))))[0]
        kind = "form_d_name" if best.get("matched_on") == "name" else "form_d_initials"
        how = "by name" if kind == "form_d_name" else "by initials only (initials collide, so read the filing)"
        reasons.append(_reason("form_d", POINTS[kind],
                               f"Form D filed {best.get('filed')} by '{best.get('entity')}', matched {how}; "
                               f"{_money(best.get('amount'))}"))
        amt = best.get("amount")
        if isinstance(amt, (int, float)) and not isinstance(amt, bool) and amt >= FORM_D_LARGE_USD:
            reasons.append(_reason("form_d_amount", POINTS["form_d_large"],
                                   f"offering of {_money(amt)} is {_money(FORM_D_LARGE_USD)} or more"))
        else:
            reasons.append(_reason("form_d_amount", 0, f"offering under {_money(FORM_D_LARGE_USD)}"
                                   if isinstance(amt, (int, float)) and not isinstance(amt, bool) else "amount not stated"))

    pe = [p for p in (enr.get("pe_signals") or []) if isinstance(p, dict)]
    if pe:
        reasons.append(_reason("pe_ib_signals", POINTS["pe_signals"],
                               f"{len(pe)} private-equity / investment-banking signal(s) supplied by you; getem did not verify them"))
    else:
        reasons.append(_reason("pe_ib_signals", 0, "none supplied (getem never looks people up)"))

    total = sum(r["points"] for r in reasons)
    return max(1, min(10, int(round(total)))), reasons
