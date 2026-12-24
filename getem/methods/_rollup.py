"""Roll-Up Radar logic: the name filter and the 1-10 score. Pure code, no network, no LLM.

The filter keeps .com names that pair a local trade keyword with a suffix word (group,
partners, holdings, alliance, brands, ...) at the end of the name, or that end in a generic
platform phrase ("home services", "service partners"). Keywords count only at a word
boundary, never inside a longer word or a well-known brand. Spam patterns are dropped and
every near miss is explained. Each flagged name also gets a transparent "name shape":
platform-shaped (strong suffix, national scope, generic platform phrase) or shop-shaped
(a surname, first name or city in front of the trade, "<Name> Dental Group"). Shop-shaped
names stay candidates with a low score and the reason, never silently dropped.

The score is base + adjustments, clamped to 1..10, and the reasons list always adds up to
the number (docs/CONTRACTS.md section 3).

The keyword lists live in getem/data/rollup_keywords.json; the `trades` and `suffixes`
inputs still replace the trade map and the suffix words per run.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

# Versions stamped on every signal (shared contract: score_version / filter_version).
# Bump rule: change SCORE_VERSION whenever a point value, a factor, the base, a band or the
# clamp changes (scores from different versions are not comparable). Change FILTER_VERSION
# whenever getem/data/rollup_keywords.json or the matching rules in this file change what is
# flagged or how a name is shaped; tests/test_signal_quality.py pins a fingerprint of the
# keyword file so an unversioned edit fails the tests. Format: YYYY.MM.DD-n.
SCORE_VERSION = "2026.12.24-1"
FILTER_VERSION = "2026.12.19-2"

KEYWORDS_FILE = Path(__file__).resolve().parents[1] / "data" / "rollup_keywords.json"
_DATA: dict[str, Any] = json.loads(KEYWORDS_FILE.read_text(encoding="utf-8"))


def _flat(word: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(word or "").lower())


def _words_of(key: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(w for w in (_flat(x) for x in _DATA.get(key) or ()) if w))


DEFAULT_SUFFIXES: tuple[str, ...] = _words_of("suffixes")
STRONG_SUFFIXES: frozenset[str] = frozenset(_words_of("strong_suffixes"))
PHRASE_SUFFIXES: tuple[str, ...] = _words_of("phrase_suffixes")      # "of america", "family of brands"
PRACTICE_SUFFIXES: tuple[str, ...] = _words_of("practice_suffixes")  # "management", after a practice trade only

# canonical trade label -> keywords looked for inside the name (spaces and hyphens ignored)
DEFAULT_TRADES: dict[str, tuple[str, ...]] = {
    str(label): tuple(str(k) for k in kws) for label, kws in (_DATA.get("trades") or {}).items()}
# generic platform phrases that need no single trade word: label -> phrases
STANDALONE_PATTERNS: dict[str, tuple[str, ...]] = {
    str(label): tuple(_flat(k) for k in kws) for label, kws in (_DATA.get("standalone_patterns") or {}).items()}
SERVICE_WORDS: tuple[str, ...] = _words_of("service_words")
NON_TRADE_QUALIFIERS: tuple[str, ...] = _words_of("non_trade_qualifiers")
PRACTICE_TRADES: frozenset[str] = frozenset(str(x) for x in _DATA.get("practice_trades") or ())
EDGE_ONLY: frozenset[str] = frozenset(_words_of("edge_only"))

# A keyword found only inside one of these longer words is not a trade hit.
NOT_INSIDE: dict[str, tuple[str, ...]] = {
    _flat(k): tuple(_flat(w) for w in v) for k, v in (_DATA.get("not_inside") or {}).items()}
# Well-known brands and ordinary words that contain a trade or suffix keyword.
COLLISIONS: tuple[str, ...] = _words_of("collisions")

# Words that may follow a trade keyword directly ("dental care partners").
TRADE_FOLLOWERS: tuple[str, ...] = _words_of("followers")

# Finance words that often sit in fund names. They are NOT suffix words: "Roofing Capital
# Partners" reads like an investment firm, so it is a near miss with that reason.
FINANCE_WORDS: tuple[str, ...] = _words_of("finance_words")

TRAILING_FILLERS: tuple[str, ...] = _words_of("trailing_fillers")
TRAIL_WORDS: tuple[str, ...] = _words_of("trail_words")
SPAM_WORDS: tuple[str, ...] = _words_of("spam_words")

# Registrars used mostly by corporate legal and brand teams (not retail registrars).
CORPORATE_REGISTRARS: tuple[str, ...] = tuple(str(x).lower() for x in _DATA.get("corporate_registrars") or ())

SHOP_WORDS: dict[str, str] = {_flat(k): str(v) for k, v in (_DATA.get("shop_words") or {}).items()}
GLUE_WORDS: frozenset[str] = frozenset(_words_of("glue_words"))
SURNAMES: frozenset[str] = frozenset(_words_of("surnames"))
FIRST_NAMES: frozenset[str] = frozenset(_words_of("first_names"))
CITIES: frozenset[str] = frozenset(_words_of("cities"))
STATES: frozenset[str] = frozenset(_words_of("states"))
SCOPE_REGIONS: frozenset[str] = frozenset(_words_of("scope_regions"))

DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$")
NEAR_MISS_ORDER = ("spam", "not_com", "finance_name", "suffix_before_trade", "keyword_inside_word",
                   "no_trade", "no_suffix")
NEAR_MISS_LIMIT = 40
SERVICES_LABEL = "multi-trade services"
LONG_KEYWORD = 8   # keywords this long are distinctive: they need no known word right after them


def _display_map() -> dict[str, str]:
    out: dict[str, str] = {}
    for key in ("phrase_suffixes", "practice_suffixes", "suffixes"):
        for w in _DATA.get(key) or ():
            out.setdefault(_flat(w), str(w).lower())
    for group in ("trades", "standalone_patterns"):
        for kws in (_DATA.get(group) or {}).values():
            for w in kws:
                out.setdefault(_flat(w), str(w).lower())
    return out


_DISPLAY = _display_map()


def _show(word: str) -> str:
    """A matched keyword as people write it ('homeservices' -> 'home services')."""
    return _DISPLAY.get(word, word)

# -- score table: factor -> points (all whole numbers, so rounding never surprises) --------
# Rule: evidence that was not checked scores 0 and says "not checked"; evidence that was
# checked and speaks against a roll-up takes points off; the normal state of any brand-new
# name (registered days ago, no site yet, no certificate yet, no Form D yet) is no information
# and scores 0. How much was checked is reported apart from the score (evidence_coverage).
BASE_POINTS = 3
POINTS: dict[str, int] = {
    "platform_shape": 1,          # per platform cue in the name (strong suffix, national scope, platform phrase)
    "shop_shape": -1,             # per shop cue (surname / first name / city in front, shop words, '<Trade> Group' practice name)
    "registered_recent": 0,       # registered within RECENT_DAYS: expected, the name came from the new-domain feed
    "registered_old": -1,         # RDAP registration more than OLD_DAYS before the feed date
    "rdap_not_found": -1,         # RDAP was asked and has no record of the name
    "corporate_registrar": 1,     # registrar is a corporate brand-protection registrar
    "site_live": 1,               # the site answers with a real page
    "site_parked": -1,            # the site is a parking / for-sale page
    "certificate_issued": 1,      # a TLS certificate exists (only when the site is not already live)
    "form_d_name": 3,             # a Form D in the last 12 months by an entity with the full name
    "form_d_initials": 1,         # ... or only its initials (initials collide; never lifts a name into the top band)
    "form_d_none": -1,            # Form D search ran and found nothing, for a name RDAP shows is older than RECENT_DAYS
    "form_d_large": 1,            # a full-name filing's offering is FORM_D_LARGE_USD or more
    "pe_signals": 2,              # PE/IB background signals, only when supplied by the user
}
SHAPE_CAP = 2          # name shape adds at most +2 and takes at most -2
TOP_BAND = 8           # scores 8-10 are the top band
RECENT_DAYS = 30
OLD_DAYS = 365
FORM_D_WINDOW_DAYS = 365
FORM_D_LARGE_USD = 10_000_000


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
    out, i = [], hay.find(needle) if needle else -1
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


def _collision_at(flat: str, i: int, end: int, word: str,
                  owned: list[tuple[int, int]] | None = None) -> str | None:
    """The well-known brand or word that swallows flat[i:end], if any. A collision whose
    front part belongs to a trade hit ('garage|group' is not 'agegroup') does not count."""
    for c in COLLISIONS:
        if c == word or len(c) <= end - i:
            continue
        for j in _occurrences(flat, c):
            if j <= i and end <= j + len(c):
                if owned and j < i and any(a < i and j < b for a, b in owned):
                    continue
                return c
    return None


def _cover(s: str, vocab: frozenset[str] | set[str], max_len: int = 24) -> list[str] | None:
    """Split s completely into words of vocab (fewest words), or None. Digits are allowed as a word."""
    if not s:
        return []
    best: list[list[str] | None] = [None] * (len(s) + 1)
    best[0] = []
    for i in range(len(s)):
        if best[i] is None:
            continue
        m = re.match(r"\d+", s[i:])
        steps = [m.end()] if m else []
        steps += [n for n in range(1, min(max_len, len(s) - i) + 1) if s[i:i + n] in vocab]
        for n in steps:
            cand = best[i] + [s[i:i + n]]  # type: ignore[operator]
            if best[i + n] is None or len(cand) < len(best[i + n]):  # type: ignore[arg-type]
                best[i + n] = cand
    return best[len(s)]


@lru_cache(maxsize=8)
def _trail_vocab(suffixes: tuple[str, ...]) -> frozenset[str]:
    """Words allowed after a suffix word without breaking it ('... partners usa llc')."""
    return frozenset(TRAILING_FILLERS + TRAIL_WORDS) | SCOPE_REGIONS | STATES | CITIES


@lru_cache(maxsize=8)
def _boundary_words(keywords: tuple[tuple[str, str], ...], suffixes: tuple[str, ...]) -> tuple[str, ...]:
    """Words a trade keyword may run straight into: another trade, a suffix, a follower..."""
    words = set(suffixes) | set(PHRASE_SUFFIXES) | set(PRACTICE_SUFFIXES) | set(TRADE_FOLLOWERS)
    words |= {k for k, _ in keywords} | set(SERVICE_WORDS) | set(TRAILING_FILLERS) | set(TRAIL_WORDS)
    words |= set(FINANCE_WORDS) | {p for ps in STANDALONE_PATTERNS.values() for p in ps} | {"and", "n"}
    return tuple(sorted(words, key=len, reverse=True))


def _right_ok(flat: str, end: int, ends: set[int], boundary: tuple[str, ...]) -> bool:
    rest = flat[end:]
    return (not rest or end in ends or bool(re.match(r"\d", rest))
            or any(rest.startswith(w) for w in boundary))


def find_suffixes(flat: str, suffixes: tuple[str, ...], ends: set[int] | None = None,
                  extras: bool = True, owned: list[tuple[int, int]] | None = None) -> tuple[list[tuple[int, int, str]], list[tuple[int, int, str]], list[str]]:
    """(valid, raw, rejected). A suffix is valid only at the end of the name, or followed only
    by fillers, places and the like ('partners-usa', 'group llc'). 'raw' holds every
    occurrence that is not inside a well-known brand or word (for the near-miss reasons)."""
    words = list(suffixes) + (list(PHRASE_SUFFIXES) if extras else [])
    trail = _trail_vocab(tuple(suffixes))
    valid, raw, rejected = [], [], []
    for w in words:
        for i in _occurrences(flat, w):
            end = i + len(w)
            if not w.endswith("s") and flat.startswith("s", end) and _cover(flat[end + 1:], trail) is not None:
                end += 1  # "groups"
            coll = _collision_at(flat, i, end, w, owned)
            if coll:
                rejected.append(f"'{w}' is only part of '{coll}', a well-known brand or word")
                continue
            raw.append((i, end, w))
            if _cover(flat[end:], trail) is not None:
                valid.append((i, end, w))
    return sorted(valid), sorted(raw), rejected


def find_trades(flat: str, starts: set[int], ends: set[int], keywords: list[tuple[str, str]],
                suffixes: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[str]]:
    """Trade hits (longest keywords first, no overlaps) and the reasons hits were rejected.
    A keyword counts only when it is not part of a longer word or brand; a keyword shorter
    than LONG_KEYWORD letters must also be followed by another known word (a suffix, a
    follower, another trade) or end the name, so 'pool' in 'pooltable' does not count."""
    hits: list[dict[str, Any]] = []
    rejected: list[str] = []
    taken: list[tuple[int, int]] = []
    boundary = _boundary_words(tuple(keywords), tuple(suffixes))
    for kw, label in keywords:
        for i in _occurrences(flat, kw):
            end = i + len(kw)
            if any(i < b and a < end for a, b in taken):
                continue
            inside = next((w for w in NOT_INSIDE.get(kw, ())
                           if any(j <= i and end <= j + len(w) for j in _occurrences(flat, w))), None)
            coll = None if inside else _collision_at(flat, i, end, kw)
            if inside or coll:
                why = (f"'{kw}' is only part of the word '{inside}', which is not a trade" if inside else
                       f"'{kw}' is only part of '{coll}', a well-known brand or word")
                rejected.append(why)
                taken.append((i, end))
                continue
            if kw in EDGE_ONLY and i not in starts:
                rejected.append(f"'{kw}' counts only at the start of the name or after a hyphen")
                taken.append((i, end))
                continue
            if flat.startswith("s", end) and not kw.endswith("s") and _right_ok(flat, end + 1, ends, boundary):
                end += 1  # plural: "plumbers alliance"
            elif len(kw) < LONG_KEYWORD and not _right_ok(flat, end, ends, boundary):
                rejected.append(f"'{kw}' runs straight into '{flat[end:end + 8]}', so it is part of a longer word, not a trade")
                taken.append((i, end))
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


_PEOPLE_PLACES = SURNAMES | FIRST_NAMES | CITIES
_SHOP_VOCAB = _PEOPLE_PLACES | frozenset(SHOP_WORDS) | GLUE_WORDS | STATES | SCOPE_REGIONS


def name_shape(prefix: str, trade: str | None, suffix: str | None, tail: str, platform_phrase: str | None,
               default_suffixes: bool = True) -> dict[str, Any]:
    """Platform-shaped or shop-shaped, from the words around the match. Returns
    {shape, points, cues: [{points, detail}]}; points are capped at +/-SHAPE_CAP."""
    plus: list[str] = []
    minus: list[str] = []
    if suffix and default_suffixes:
        if suffix in STRONG_SUFFIXES:
            plus.append(f"'{suffix}' is a word single shops rarely use")
        elif suffix == "ofamerica":
            plus.append("'of america' claims national scope")
        elif suffix in PHRASE_SUFFIXES:
            plus.append(f"'{_show(suffix)}' is the name of a multi-brand platform")
        elif suffix in PRACTICE_SUFFIXES and trade in PRACTICE_TRADES:
            plus.append(f"'{trade} {suffix}' is the usual name of a practice-management company")
    if platform_phrase:
        plus.append(f"'{_show(platform_phrase)}' is a generic multi-trade platform name")
    words = _cover(prefix, _SHOP_VOCAB) if prefix else None
    scope = [w for w in (words or []) if w in SCOPE_REGIONS]
    scope += [w for w in (_cover(tail, _trail_vocab(())) or []) if w in SCOPE_REGIONS]
    if suffix == "ofamerica":
        scope = [w for w in scope if w not in ("america", "american")]
    if scope:
        plus.append(f"'{scope[0]}' points to multi-state or national scope")
    if words and not scope:
        people = [w for w in words if w in SURNAMES or w in FIRST_NAMES or (w.endswith("s") and w[:-1] in FIRST_NAMES)]
        towns = [w for w in words if w in CITIES and w not in people]
        if people:
            minus.append(f"'{people[0]}' is a personal name in front of the trade, which reads like one shop or practice")
        elif towns:
            minus.append(f"'{towns[0]}' is a city name in front of the trade, which reads like one local shop")
    shop_word = None
    for w in sorted(SHOP_WORDS, key=len, reverse=True):
        if prefix and (prefix.startswith(w) or prefix.endswith(w)) and not (words and w in GLUE_WORDS):
            shop_word = w
            break
    if shop_word:
        minus.append(f"'{shop_word}': {SHOP_WORDS[shop_word]}")
    if trade in PRACTICE_TRADES and suffix == "group":
        minus.append(f"'<Name> {trade.title()} Group' is the everyday name of one practice or agency")
    cues = [{"points": POINTS["platform_shape"], "detail": d} for d in plus]
    cues += [{"points": POINTS["shop_shape"], "detail": d} for d in minus]
    state = next((w for w in (words or []) if w in STATES), None)
    if state:
        cues.append({"points": 0, "detail": f"'{state}' is a state name, which fits a shop or a platform (no points)"})
    pts = max(-SHAPE_CAP, min(0, POINTS["shop_shape"] * len(minus))) + min(SHAPE_CAP, POINTS["platform_shape"] * len(plus))
    shape = "platform" if pts > 0 else "shop" if pts < 0 else "neutral"
    return {"shape": shape, "points": pts, "cues": cues}


def shape_detail(shape: dict[str, Any]) -> str:
    cues = shape.get("cues") or []
    if not any(c["points"] for c in cues):
        return "neutral: nothing in the name says platform or single shop" + "".join(f"; {c['detail']}" for c in cues)
    capped = "" if abs(sum(c["points"] for c in cues)) <= SHAPE_CAP else f" (capped at +/-{SHAPE_CAP})"
    return f"{shape.get('shape')}-shaped name{capped}: " + "; ".join(f"{c['points']:+d} {c['detail']}" for c in cues)


def classify(domain: str, keywords: list[tuple[str, str]] | None = None,
             suffixes: tuple[str, ...] | None = None) -> dict[str, Any]:
    """Decide one name. status is 'flagged', 'near_miss' (with a why-not reason) or 'ignored'.
    A flagged name also carries its shape ('platform', 'neutral' or 'shop') and the cues."""
    keywords = keywords if keywords is not None else trade_keywords()
    suffixes = suffixes or DEFAULT_SUFFIXES
    default_sfx = tuple(suffixes) == DEFAULT_SUFFIXES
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
    owned = [(h["start"], h["end"]) for h in hits]
    sfx, raw_sfx, sfx_rejected = find_suffixes(flat, suffixes, ends, extras=default_sfx, owned=owned)
    if default_sfx:  # "management" is a suffix only right after a practice trade
        for i, end, w in find_suffixes(flat, PRACTICE_SUFFIXES, ends, extras=False, owned=owned)[0]:
            if any(h["end"] == i and h["trade"] in PRACTICE_TRADES for h in hits):
                sfx = sorted(sfx + [(i, end, w)])
    # generic platform phrases ("home services") at the end of the name, or right before a suffix
    std = None
    for label, phrases in STANDALONE_PATTERNS.items():
        for p in phrases:
            for i in _occurrences(flat, p):
                end = i + len(p)
                if _collision_at(flat, i, end, p):
                    continue
                tail_ok = _cover(flat[end:], _trail_vocab(tuple(suffixes))) is not None
                if tail_ok or any(s[0] == end for s in sfx):
                    if std is None or len(p) > len(std[2]):
                        std = (i, end, p, label)
    # "service(s)" right before a suffix word works as a trade (Service Partners, Services Group)
    svc, svc_rejected = None, None
    if sfx:
        for w in SERVICE_WORDS:
            for i in _occurrences(flat, w):
                end = i + len(w)
                if not any(s[0] == end for s in sfx) or any(h["start"] <= i < h["end"] for h in hits):
                    continue
                qual = next((q for q in NON_TRADE_QUALIFIERS if flat[:i].endswith(q)), None)
                if qual:
                    svc_rejected = f"'{qual} {w}' is not a local trade"
                elif svc is None:
                    svc = (i, end, w)
    if not hits and not sfx and not std and not raw_sfx and not sfx_rejected:
        return out
    order = sorted(hits, key=lambda h: (-len(h["keyword"]), h["start"]))
    pair = None
    for h in order:
        after = [s for s in sfx if s[0] >= h["end"]]
        if after:
            pair = (h, after[0])
            break
    is_com = tld == "com" and len(labels) == 2
    listed = "/".join(suffixes)
    # what matched: a trade + suffix pair, a platform phrase, or "services" + suffix
    if pair:
        primary, suffix = pair
        kind = "trade"
    elif std:
        primary = {"start": std[0], "end": std[1], "keyword": std[2], "trade": std[3]}
        after = [s for s in sfx if s[0] >= std[1]]
        suffix = after[0] if after else None
        kind = "phrase"
    elif svc:
        primary = {"start": svc[0], "end": svc[1], "keyword": svc[2], "trade": SERVICES_LABEL}
        suffix = next(s for s in sfx if s[0] == svc[1])
        kind = "services"
    else:
        primary = order[0] if order else None
        suffix = (sfx[-1] if sfx else None)
        kind = None
    spans = [(primary["start"], primary["end"])] if primary else []
    spans += [suffix[:2]] if suffix else []
    words = _words(flat, starts, spans)
    matched = {flat[a:b] for a, b in spans}
    spam = spam_reason(sld, [w for w in words if w not in matched])
    if primary:
        out.update(trade=primary["trade"], keyword=primary["keyword"])
    if suffix:
        out["suffix"] = suffix[2]
    elif raw_sfx:
        out["suffix"] = raw_sfx[-1][2]

    def near(code: str, reason: str) -> dict[str, Any]:
        out.update(status="near_miss", reason_code=code, reason=reason)
        return out

    if kind:
        sname = _show(suffix[2]) if suffix else ""
        what = (f"trade word '{primary['keyword']}' ({primary['trade']}) followed by '{sname}'" if kind == "trade" else
                f"generic platform phrase '{_show(primary['keyword'])}'" + (f" followed by '{sname}'" if suffix else "")
                if kind == "phrase" else f"'{primary['keyword']}' followed by '{sname}' (a multi-trade services name)")
        gap_end = suffix[0] if suffix else len(flat)
        fin = next((w for w in FINANCE_WORDS if w not in suffixes and flat[primary["end"]:gap_end].endswith(w)), None)
        if is_com and not spam and fin:
            return near("finance_name", f"{what}, but '{(fin + ' ' + sname).strip()}' reads like an investment "
                                        "firm, not a roll-up of trade businesses")
        if is_com and not spam:
            name_words = [w for w in words if w not in TRAILING_FILLERS or w in matched]
            prefix = flat[:primary["start"]]
            tail = flat[suffix[1]:] if suffix else flat[primary["end"]:]
            shape = name_shape(prefix, primary["trade"], suffix[2] if suffix else None, tail,
                               None if kind == "trade" else primary["keyword"] if kind == "phrase"
                               else f"{primary['keyword']} {sname}", default_sfx)
            out.update(status="flagged", words=name_words, pattern=kind,
                       name=" ".join(w.upper() if w == "hvac" else w.capitalize() for w in name_words),
                       initials="".join(w[0] for w in name_words if w[0].isalpha()).upper(),
                       reason=what, shape=shape["shape"], shape_points=shape["points"],
                       shape_cues=shape["cues"], shape_detail=shape_detail(shape))
            return out
        if is_com:
            return near("spam", f"{what}, but the name matches a spam pattern: {spam}")
        if not spam:
            return near("not_com", f"{what}, but it is .{tld}, and only .com names are flagged")
        return out
    if is_com and spam and hits and raw_sfx:  # e.g. 'roofing group casino': the junk hides the suffix
        return near("spam", f"trade '{primary['keyword']}' and suffix '{_show(raw_sfx[-1][2])}' are both there, "
                            f"but the name matches a spam pattern: {spam}")
    if not is_com or spam:
        return out
    if hits and raw_sfx and raw_sfx[0][0] < order[0]["start"]:
        return near("suffix_before_trade",
                    f"'{raw_sfx[0][2]}' comes before the trade word '{primary['keyword']}', which reads like a "
                    f"one-shop name (for example 'Alliance Roofing'), not a group")
    if sfx and (rejected or svc_rejected):
        return near("keyword_inside_word", f"has '{sfx[-1][2]}' but no trade: {(rejected or [svc_rejected])[0]}")
    if hits:
        fin = next((w for w in FINANCE_WORDS if w in flat), None)
        extra = (f"; it has the finance word '{fin}', which is not on the suffix list "
                 f"(add it to 'suffixes' to flag names like this)") if fin else ""
        extra += f"; {sfx_rejected[0]}" if sfx_rejected else ""
        return near("no_suffix", f"trade word '{primary['keyword']}' ({primary['trade']}) but none of "
                                 f"{listed} at the end of the name{extra}")
    if sfx:
        fin = next((w for w in FINANCE_WORDS if w not in suffixes and flat[:sfx[-1][0]].endswith(w)), None)
        extra = f" ('{fin} {sfx[-1][2]}' reads like an investment firm)" if fin else ""
        hint = (" (some franchise platforms are named '<Word> Brands' with no trade: check by hand)"
                if sfx[-1][2] == "brands" and not fin else "")
        return near("no_trade", f"ends in '{sfx[-1][2]}' but has no known trade keyword{extra}{hint}")
    return out


@lru_cache(maxsize=8)
def _prefilter(keywords: tuple[tuple[str, str], ...], suffixes: tuple[str, ...]) -> re.Pattern[str]:
    words = {k for k, _ in keywords} | set(suffixes) | set(PHRASE_SUFFIXES)
    words |= {p for ps in STANDALONE_PATTERNS.values() for p in ps}
    return re.compile("|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)))


def filter_domains(domains: list[Any], trades: Any = None, suffixes: Any = None) -> dict[str, Any]:
    """Run the filter over a whole feed. Deterministic; input order is kept."""
    kws, sfx = trade_keywords(trades), suffix_words(suffixes)
    quick = _prefilter(tuple(kws), sfx)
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
        if not quick.search(d.replace("-", "")):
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
            "trade_keywords": len(kws), "suffixes": list(sfx),
            "filter_version": FILTER_VERSION}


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
    (e.g. "GGG I LLC" for Guild Garage Group). Initials shorter than MATCH_MIN_INITIALS
    letters are never searched: they collide with too many unrelated filers."""
    name, ini = str(cand.get("name") or "").strip(), str(cand.get("initials") or "")
    qs = [f'"{name}"'] if name else []
    if len(ini) >= MATCH_MIN_INITIALS:
        qs += [f'"{ini} I LLC"', f'"{ini} Holdings"']
    return qs[:limit]


# -- Form D entity matching (strict, and every match says why) ---------------------------
MATCH_MIN_INITIALS = 3
# Words that only say what legal form a filer has.
ENTITY_LEGAL_WORDS: frozenset[str] = frozenset((
    "llc", "lp", "llp", "lllp", "inc", "incorporated", "corp", "corporation", "co", "company", "ltd",
    "limited", "plc", "pbc", "pllc", "pc"))
# Words a sponsor adds to a platform's own holding and co-investment entities.
ENTITY_VEHICLE_WORDS: frozenset[str] = frozenset((
    "holdings", "holding", "holdco", "parent", "topco", "midco", "intermediate", "buyer", "acquisition",
    "acquisitions", "acquisitionco", "aggregator", "blocker", "investors", "investor", "invest", "coinvest",
    "investment", "investments", "rollover", "splitter", "management", "mgmt", "equity", "platform"))
ENTITY_SERIES_WORDS: frozenset[str] = frozenset(("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"))
# Vehicle words that are fine after the whole brand ('Smith Dental Group Investors LLC') but,
# after bare initials, read as an asset manager's own name ('SDG Management', 'SDG Equity').
ENTITY_MANAGER_WORDS: frozenset[str] = frozenset((
    "investors", "investor", "invest", "coinvest", "investment", "investments", "management", "mgmt",
    "equity", "rollover", "splitter", "aggregator", "blocker"))
# Words that mark a fund or an asset manager's own vehicle. With initials alone these are
# almost always an unrelated filer ("SDG Fund II LP" is not Smith Dental Group).
ENTITY_FUND_WORDS: frozenset[str] = frozenset((
    "fund", "funds", "capital", "ventures", "venture", "partners", "credit", "income", "growth", "opportunity",
    "opportunities", "master", "feeder", "offshore", "onshore", "reit", "realty", "trust", "strategies",
    "strategy", "advisors", "advisers", "asset", "assets", "yield", "lending", "debt", "mezzanine",
    "secondary", "secondaries", "crypto", "bitcoin", "token", "digital", "estate", "properties", "property",
    "apartments", "energy", "oil", "gas", "royalty", "minerals", "series", "portfolio", "access", "spv"))
# After the whole brand name, these extra words still read as the brand's own entity.
# Fund words are deliberately not here: "Smith Dental Group Fund I LP" is a fund, not the platform.
ENTITY_NAME_TAIL_WORDS: frozenset[str] = frozenset(("us", "usa", "the"))


def entity_tokens(entity: Any) -> list[str]:
    """Lower-case words of a filer name: 'L.P.' -> 'lp', 'Co-Invest' -> 'co', 'invest'."""
    return re.findall(r"[a-z0-9]+", str(entity or "").lower().replace(".", "").replace("'", ""))


def _tail_word_ok(tok: str, extra: frozenset[str] = frozenset()) -> bool:
    return (tok in ENTITY_LEGAL_WORDS or tok in ENTITY_VEHICLE_WORDS or tok in ENTITY_SERIES_WORDS
            or tok in extra or tok.isdigit() or len(tok) == 1)


def explain_match(entity: Any, cand: dict[str, Any]) -> dict[str, Any]:
    """Decide whether a Form D filer is the flagged name, and say why either way.

    Returns {"matched_on", "match_kind", "match_confidence", "match_reason",
    "needs_corroboration"}. matched_on is 'name', 'initials' or None.

    full_name (strong): the filer's name starts with the brand's words, in order, and the
        only other words are legal forms or holding-entity words (LLC, LP, Inc, Holdings,
        Parent, Co-Invest, I, II ...). 'Guild Garage Group Holdings, LLC' matches;
        'North Texas Roofing Group LLC' does not match texasroofinggroup.com.
    initials (weak): the filer's name is the brand's initials (three letters or more)
        followed by at least one series or holding-entity word and nothing else besides
        legal forms: 'GGG I LLC', 'GGG Holdings LLC'. The initials on their own, or with
        a fund word ('SDG Fund II LP', 'SDG Capital Partners'), do not match. An initials
        match is a lead to read, not a fact: needs_corroboration is True."""
    out: dict[str, Any] = {"matched_on": None, "match_kind": None, "match_confidence": None,
                           "match_reason": "", "needs_corroboration": False}
    toks = entity_tokens(entity)
    if toks and toks[0] == "the":
        toks = toks[1:]
    if not toks:
        out["match_reason"] = "the filer has no name"
        return out
    brand = "".join(_flat(w) for w in cand.get("words") or []) or _flat(cand.get("name"))
    name = str(cand.get("name") or brand)
    joined = "".join(toks)
    if brand and len(brand) >= 6:
        acc, n = "", 0
        while n < len(toks) and len(acc) < len(brand):
            acc += toks[n]
            n += 1
        if acc == brand:
            rest = toks[n:]
            other = [t for t in rest if not _tail_word_ok(t, ENTITY_NAME_TAIL_WORDS)]
            if not other:
                tail = f" plus the entity words '{' '.join(rest)}'" if rest else ""
                out.update(matched_on="name", match_kind="full_name", match_confidence="strong",
                           match_reason=f"the filer's name is the whole brand '{name}'{tail}")
                return out
            out["match_reason"] = (f"the filer's name starts with '{name}' but goes on with other words "
                                   f"('{' '.join(other)}'), so it reads as a different business")
            return out
        if brand in joined:
            out["match_reason"] = (f"'{name}' is only part of a longer filer name, "
                                   "so it reads as a different business")
            return out
    ini = _flat(cand.get("initials"))
    if toks[0] == ini and len(ini) < MATCH_MIN_INITIALS:
        out["match_reason"] = f"only {len(ini)} initials: too short to match on"
        return out
    if len(ini) >= MATCH_MIN_INITIALS and toks[0] == ini:
        rest = toks[1:]
        fund = [t for t in rest if t in ENTITY_FUND_WORDS or t in ENTITY_MANAGER_WORDS]
        other = [t for t in rest if not _tail_word_ok(t) and t not in fund]
        shaped = [t for t in rest if t in ENTITY_VEHICLE_WORDS or t in ENTITY_SERIES_WORDS]
        up = ini.upper()
        if fund:
            out["match_reason"] = (f"starts with the initials {up} but '{' '.join(fund)}' marks a fund or an "
                                   "asset manager's vehicle, and initials collide across unrelated filers")
        elif other:
            out["match_reason"] = f"starts with the initials {up} but goes on with other words ('{' '.join(other)}')"
        elif not shaped:
            out["match_reason"] = (f"the initials {up} on their own are not enough: no series or holding-entity "
                                   "word (I, II, Holdings, Parent ...) follows them")
        else:
            out.update(matched_on="initials", match_kind="initials", match_confidence="weak",
                       needs_corroboration=True,
                       match_reason=(f"initials only: {up} (for '{name}') followed by '{' '.join(rest)}'. "
                                     "Initials collide, so this is a lead to read, not a fact: it needs a "
                                     "corroborating fact (same city, a named officer, the filing text)"))
        return out
    out["match_reason"] = f"the filer's name is neither '{name}' nor its initials"
    return out


def match_entity(entity: Any, cand: dict[str, Any]) -> str | None:
    """'name' for a full-name match (strong), 'initials' for an initials match (weak, needs
    a corroborating fact), else None. The rules and the reason are in explain_match."""
    return explain_match(entity, cand)["matched_on"]


def split_as_of(filings: list[dict[str, Any]], as_of: date | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split matched filings into (on or before the as-of day, filed later). A filing made
    after the day being scored is never evidence for that day: it comes back in the second
    list with 'days_after' set, so a replay of an old day reads exactly as it would have
    then. With no as-of day everything is 'on or before'. A filing with no date cannot be
    placed, so it is counted in neither list's evidence: it goes to 'later' with days_after None."""
    if as_of is None:
        return [dict(f) for f in filings], []
    then: list[dict[str, Any]] = []
    later: list[dict[str, Any]] = []
    for f in filings:
        filed = parse_day(f.get("filed"))
        if filed is not None and filed <= as_of:
            then.append(dict(f))
        else:
            later.append({**f, "days_after": (filed - as_of).days if filed else None})
    return then, later


def _reason(factor: str, points: int, detail: str, checked: bool) -> dict[str, Any]:
    """One scoring reason. 'checked' says whether the source was actually consulted and
    gave an answer that can stand for this factor (True), or could not be looked at /
    gave nothing usable (False: offline, over the limit, source down, nothing supplied).
    The store keeps an earlier checked reason over a later unchecked one, so a replay or
    re-run without evidence never wipes richer evidence or lowers a score."""
    return {"factor": factor, "points": points, "detail": detail, "checked": bool(checked)}


def _money(n: Any) -> str:
    return f"${n:,.0f}" if isinstance(n, (int, float)) and not isinstance(n, bool) else "amount not stated"


def form_d_match_kind(filing: dict[str, Any]) -> str:
    """'full_name' or 'initials' for one matched filing. Reads 'match_kind' (Form D worker's
    field) and falls back to the older 'matched_on' ('name' / 'initials'). When neither says,
    the weaker 'initials' is assumed, so an unknown match never scores like a full name."""
    mk = str(filing.get("match_kind") or "").strip().lower()
    if mk in ("full_name", "initials"):
        return mk
    mo = str(filing.get("matched_on") or "").strip().lower()
    return "full_name" if mo in ("name", "full_name") else "initials"


def _shape_of(cand: dict[str, Any]) -> tuple[int, str]:
    if isinstance(cand.get("shape_points"), int) and not isinstance(cand.get("shape_points"), bool):
        return cand["shape_points"], str(cand.get("shape_detail") or cand.get("shape") or "")
    if cand.get("domain"):
        c = classify(str(cand["domain"]))
        if c.get("status") == "flagged":
            return c["shape_points"], c["shape_detail"]
    return 0, "name shape not assessed"


def score_candidate(cand: dict[str, Any], enr: dict[str, Any], feed_date: str | None) -> tuple[int, list[dict[str, Any]]]:
    """score = clamp(round(base + sum(points)), 1, 10). Every factor is listed, including
    the ones that were not checked (0 points, "not checked"), so the list explains the number.

    'enr' holds what was found for this name: rdap / site / cert (a record or None),
    form_d (list) and pe_signals (list), each with a '<name>_note' saying why it is absent.
    Not checked = 0 points; checked and speaking against a roll-up = points off."""
    day = parse_day(feed_date)
    reasons = [_reason("trade_suffix_match", BASE_POINTS, f"base: {cand.get('reason') or 'trade + suffix match'}", True)]
    shape_pts, shape_txt = _shape_of(cand)
    reasons.append(_reason("name_shape", shape_pts, shape_txt, shape_txt != "name shape not assessed"))

    rdap = enr.get("rdap")
    if not rdap:
        reasons.append(_reason("registration", 0, enr.get("rdap_note") or "not checked", False))
    elif rdap.get("found") is False:
        reasons.append(_reason("registration", POINTS["rdap_not_found"],
                               "checked: no RDAP record found for this name (it may already be gone)", True))
    else:
        reg = parse_day(rdap.get("registered"))
        if reg is None or day is None:
            reasons.append(_reason("registration", 0, "RDAP gave no usable registration date"
                                   if reg is None else f"registered {reg}; no feed date to compare with", False))
        else:
            age = (day - reg).days
            if age <= RECENT_DAYS:
                reasons.append(_reason("registration", POINTS["registered_recent"],
                                       f"registered {reg}, within {RECENT_DAYS} days of the feed date "
                                       "(expected: the name came from the new-domain feed, so no points)", True))
            elif age > OLD_DAYS:
                reasons.append(_reason("registration", POINTS["registered_old"],
                                       f"registered {reg}, more than {OLD_DAYS} days before the feed date (not a new name)", True))
            else:
                reasons.append(_reason("registration", 0, f"registered {reg}, {age} days before the feed date", True))
        registrar = str(rdap.get("registrar") or "")
        if not registrar:
            reasons.append(_reason("registrar", 0, "registrar not stated", False))
        elif any(c in registrar.lower() for c in CORPORATE_REGISTRARS):
            reasons.append(_reason("registrar", POINTS["corporate_registrar"],
                                   f"{registrar} is a corporate brand-protection registrar", True))
        else:
            reasons.append(_reason("registrar", 0, f"{registrar} is a general retail registrar", True))

    site = enr.get("site")
    live = False
    if not site:
        reasons.append(_reason("site", 0, enr.get("site_note") or "not checked", False))
    elif site.get("parked"):
        reasons.append(_reason("site", POINTS["site_parked"], "the site is a parking or for-sale page", True))
    elif isinstance(site.get("status"), int) and 200 <= site["status"] < 400:
        live = True
        reasons.append(_reason("site", POINTS["site_live"], f"the site is live (HTTP {site['status']})", True))
    elif isinstance(site.get("status"), int):
        reasons.append(_reason("site", 0, f"checked: the site answered HTTP {site['status']} "
                                          "(normal for a brand-new name, no points either way)", True))
    else:
        reasons.append(_reason("site", 0, "checked: no response from the site (new names often have none yet, "
                                          "no points either way)", True))

    cert = enr.get("cert")
    if not cert:
        reasons.append(_reason("certificate", 0, enr.get("cert_note") or "not checked", False))
    elif not cert.get("certificates"):
        reasons.append(_reason("certificate", 0, "checked: no TLS certificate issued yet (normal for a brand-new name)", True))
    elif live:
        reasons.append(_reason("certificate", 0, f"{cert['certificates']} TLS certificate(s) issued; "
                                                 "already counted under the live site", True))
    else:
        reasons.append(_reason("certificate", POINTS["certificate_issued"],
                               f"{cert['certificates']} TLS certificate(s) issued (first {cert.get('first_issued') or 'date unknown'}): "
                               "someone is setting the site up", True))

    filings = [f for f in (enr.get("form_d") or []) if isinstance(f, dict)]
    since = day - timedelta(days=FORM_D_WINDOW_DAYS) if day else None
    recent = [f for f in filings if parse_day(f.get("filed")) and (since is None or parse_day(f.get("filed")) >= since)]
    initials_pts = 0
    note = str(enr.get("form_d_note") or "")
    if not filings:
        if note.startswith("no Form D"):   # the search ran and came back empty
            # a Form D is often filed months after the name is registered, so an empty search says
            # something only about a name known to be older; a new or undated name loses nothing
            reg = parse_day(rdap.get("registered")) if rdap else None
            if reg and day and (day - reg).days > RECENT_DAYS:
                reasons.append(_reason("form_d", POINTS["form_d_none"], f"checked: {note}", True))
            else:
                reasons.append(_reason("form_d", 0, f"checked: {note} (normal for a new name: the filing often "
                                                    "comes months later, no points either way)", True))
        else:
            reasons.append(_reason("form_d", 0, note or "not checked", False))
    elif not recent:
        reasons.append(_reason("form_d", 0, f"{len(filings)} Form D filing(s) matched, but none in the last 12 months", True))
    else:
        best = sorted(recent, key=lambda f: (form_d_match_kind(f) != "full_name", -(f.get("amount") or 0),
                                             str(f.get("filed"))))[0]
        kind = form_d_match_kind(best)
        stated = bool(best.get("match_kind") or best.get("matched_on"))
        how = ("by the full name" if kind == "full_name" else
               "by initials only (initials collide, so read the filing)" if stated else
               "with no match kind stated, so counted as the weaker initials match")
        pts = POINTS["form_d_name" if kind == "full_name" else "form_d_initials"]
        initials_pts = pts if kind == "initials" else 0
        reasons.append(_reason("form_d", pts, f"Form D filed {best.get('filed')} by '{best.get('entity')}', matched {how}; "
                                              f"{_money(best.get('amount'))}", True))
        amt = best.get("amount")
        is_num = isinstance(amt, (int, float)) and not isinstance(amt, bool)
        if kind != "full_name":
            reasons.append(_reason("form_d_amount", 0, "not counted: the filing matched by initials only", True))
        elif is_num and amt >= FORM_D_LARGE_USD:
            reasons.append(_reason("form_d_amount", POINTS["form_d_large"],
                                   f"offering of {_money(amt)} is {_money(FORM_D_LARGE_USD)} or more", True))
        else:
            reasons.append(_reason("form_d_amount", 0, f"offering under {_money(FORM_D_LARGE_USD)}"
                                   if is_num else "amount not stated", is_num))

    pe = [p for p in (enr.get("pe_signals") or []) if isinstance(p, dict)]
    if pe:
        reasons.append(_reason("pe_ib_signals", POINTS["pe_signals"],
                               f"{len(pe)} private-equity / investment-banking signal(s) supplied by you; getem did not verify them", True))
    else:
        reasons.append(_reason("pe_ib_signals", 0, "none supplied (getem never looks people up)", False))

    total = sum(r["points"] for r in reasons)
    # an initials-only Form D match can never be what lifts a name into the top band
    if initials_pts and total >= TOP_BAND and total - initials_pts < TOP_BAND:
        cut = total - (TOP_BAND - 1)
        reasons.append(_reason("initials_cap", -cut, f"capped at {TOP_BAND - 1}: an initials-only Form D match "
                                                     f"cannot lift a name into the top band ({TOP_BAND}-10) on its own", True))
        total -= cut
    return max(1, min(10, int(round(total)))), reasons


COVERAGE_FACTORS: tuple[str, ...] = ("registration", "site", "certificate", "form_d")


def evidence_coverage(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    """How complete the evidence behind a score is: which of the four public sources (RDAP,
    website, certificates, Form D) were really checked. Kept apart from the score, so a name
    nobody looked at cannot pass for one that was looked at and came back clean."""
    checked = {r.get("factor") for r in reasons if r.get("checked")}
    return {"checked": sum(f in checked for f in COVERAGE_FACTORS), "of": len(COVERAGE_FACTORS),
            "not_checked": [f for f in COVERAGE_FACTORS if f not in checked]}


def score_band(score: int) -> str:
    return "top" if score >= TOP_BAND else "middle" if score >= 5 else "low"
