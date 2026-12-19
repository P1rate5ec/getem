"""Deterministic analyzers shared by tools. Each takes (ctx, **params), never crashes on
empty or dirty data, and reports what it excluded in "warnings".

'source' = the context key (an input or earlier step) holding records. Dotted paths
such as "priced.rows" reach into an earlier step's output.
"""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime
from typing import Any, Callable

ANALYZERS: dict[str, Callable[..., dict[str, Any]]] = {}


def analyzer(fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    ANALYZERS[fn.__name__] = fn
    return fn


def _get(ctx: dict[str, Any], source: str) -> Any:
    cur: Any = ctx
    for part in source.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def _records(ctx: dict[str, Any], source: str) -> list[dict[str, Any]]:
    data = _get(ctx, source)
    if isinstance(data, dict):  # an earlier analyzer's output: use its main list
        for k in ("rows", "records", "top", "items"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9}


def parse_number(v: Any) -> float | None:
    """'1,234' -> 1234; '$1.2K' -> 1200; '12%' -> 12; 'N/A' / '' / None -> None. Bools -> None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).strip().lower().replace(",", "").replace("\u00a0", "")
    s = re.sub(r"^(us|ca|c|cad|usd)?\s*[$\u20ac\u00a3]", "", s).strip().rstrip("%").strip()
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([kmb])?", s)
    if not m:
        return None
    return float(m.group(1)) * _SUFFIX.get(m.group(2) or "", 1)


def _num(v: Any, default: float = 0.0) -> float:
    n = parse_number(v)
    return default if n is None else n


def _tokens(s: Any) -> set[str]:
    return {w for w in re.findall(r"[^\W_]+", str(s or "").casefold()) if len(w) > 1}


@analyzer
def collect(ctx: dict[str, Any], keys: list[str] | None = None) -> dict[str, Any]:
    """Bundle named context entries (default: everything) into one dict."""
    return {k: ctx.get(k) for k in (keys or list(ctx))}


@analyzer
def rank_by(ctx, source: str, key: str, top: int = 20, descending: bool = True) -> dict[str, Any]:
    """Sort by a numeric key. Records without a usable value go last, whatever the order."""
    recs = _records(ctx, source)
    have = [r for r in recs if parse_number(r.get(key)) is not None]
    lacking = [r for r in recs if parse_number(r.get(key)) is None]
    have.sort(key=lambda r: _num(r.get(key)), reverse=descending)
    out = {"ranked_by": key, "count": len(recs), "top": (have + lacking)[:top]}
    if lacking:
        out["warnings"] = [f"{len(lacking)} record(s) had no usable '{key}' and were ranked last"]
    return out


@analyzer
def outlier_ratio(ctx, source: str, value_key: str = "views", group_key: str = "channel",
                  threshold: float = 3.0, top: int = 20, min_group: int = 3) -> dict[str, Any]:
    """Flag items whose value is >= threshold x the median of the OTHER items in their group
    (leave-one-out, so one huge hit can't hide itself). Groups smaller than min_group are
    reported as insufficient instead of producing noise."""
    recs = _records(ctx, source)
    groups: dict[str, list[tuple[int, float]]] = defaultdict(list)
    skipped = 0
    for i, r in enumerate(recs):
        v = parse_number(r.get(value_key))
        if v is None:
            skipped += 1
            continue
        groups[str(r.get(group_key, ""))].append((i, v))
    out, small = [], []
    for g, items in groups.items():
        if len(items) < min_group:
            small.append(g)
            continue
        for i, v in items:
            others = [x for j, x in items if j != i]
            med = statistics.median(others)
            ratio = v / med if med else 0.0
            if ratio >= threshold:
                out.append({**recs[i], "outlier_ratio": round(ratio, 2), "group_median_others": med})
    out.sort(key=lambda r: r["outlier_ratio"], reverse=True)
    warnings = []
    if small:
        warnings.append(f"{len(small)} group(s) had fewer than {min_group} items and were not scored: {small[:5]}")
    if skipped:
        warnings.append(f"{skipped} record(s) had no usable '{value_key}'")
    return {"threshold": threshold, "groups_scored": len(groups) - len(small), "outliers": out[:top],
            "warnings": warnings,
            "note": "Outliers show what worked, not why; check topic, hook and timing by hand."}


@analyzer
def join_demand(ctx, source: str, demand: str, item_key: str = "item", demand_item_key: str = "item",
                price_key: str = "sold_price", days_key: str = "days_to_sell",
                min_similarity: float = 0.5, thin_below: int = 3) -> dict[str, Any]:
    """Attach resale evidence to each supply record: median sold price and days-to-sell of
    demand records whose item names overlap (token Jaccard >= min_similarity)."""
    supply, dem = _records(ctx, source), _records(ctx, demand)
    rows = []
    for r in supply:
        t = _tokens(r.get(item_key))
        comps = []
        for d in dem:
            u = _tokens(d.get(demand_item_key))
            sim = len(t & u) / len(t | u) if t and u else 0.0
            if sim >= min_similarity and parse_number(d.get(price_key)) is not None:
                comps.append(d)
        prices = [_num(d.get(price_key)) for d in comps]
        days = [x for x in (parse_number(d.get(days_key)) for d in comps) if x is not None]
        row = dict(r)
        if parse_number(row.get("sell_price")) is None and prices:
            row["sell_price"] = statistics.median(prices)
        row["comps"] = len(comps)
        row["median_days_to_sell"] = statistics.median(days) if days else None
        row["thin_evidence"] = len(comps) < thin_below
        rows.append(row)
    unmatched = sum(1 for r in rows if not r["comps"] and parse_number(r.get("sell_price")) is None)
    return {"rows": rows, "warnings": [f"{unmatched} lot(s) matched no demand evidence"] if unmatched else []}


@analyzer
def margin(ctx, source: str, buy_key: str = "buy_price", sell_key: str = "sell_price",
           fee_pct: float = 0.0, premium_pct: float = 0.0, fixed_cost_key: str = "fixed_costs",
           tax_pct: float = 0.0, min_roi_pct: float = 0.0, shipping_key: str = "shipping",
           days_key: str = "median_days_to_sell") -> dict[str, Any]:
    """Landed margin per record and the maximum bid that still clears min_roi_pct.

    all-in cost = buy x (1+premium) x (1+tax) + fixed + shipping
    net sale    = sell x (1 - fee)
    ROI         = (net sale - cost) / cost
    max bid     = (net sale / (1+min_roi) - fixed - shipping) / ((1+premium) x (1+tax))
    Records without a sell price are listed as unpriced, never scored at -100%.
    """
    fee_pct, premium_pct, tax_pct, min_roi_pct = (_num(x) for x in (fee_pct, premium_pct, tax_pct, min_roi_pct))
    rows, unpriced = [], []
    for r in _records(ctx, source):
        sell = parse_number(r.get(sell_key))
        if sell is None:
            unpriced.append({**r, "reason": f"no '{sell_key}' (add demand evidence)"})
            continue
        buy = _num(r.get(buy_key))
        extra = _num(r.get(fixed_cost_key)) + _num(r.get(shipping_key))
        mult = (1 + premium_pct / 100) * (1 + tax_pct / 100)
        cost = buy * mult + extra
        net_sale = sell * (1 - fee_pct / 100)
        profit = net_sale - cost
        roi = profit / cost * 100 if cost else None
        max_bid = (net_sale / (1 + min_roi_pct / 100) - extra) / mult
        days = parse_number(r.get(days_key))
        rows.append({**r, "all_in_cost": round(cost, 2), "net_sale": round(net_sale, 2),
                     "profit": round(profit, 2), "roi_pct": None if roi is None else round(roi, 1),
                     "max_bid": round(max(0.0, max_bid), 2),
                     "roi_per_day": round(roi / days, 2) if roi is not None and days else None,
                     "passes": roi is not None and roi >= min_roi_pct})
    rows.sort(key=lambda r: (r["roi_pct"] is not None, r["roi_pct"] or 0), reverse=True)
    return {
        "assumptions": {"selling_fee_pct": fee_pct, "buyer_premium_pct": premium_pct,
                        "tax_pct": tax_pct, "min_roi_pct": min_roi_pct},
        "rows": rows, "passing": sum(1 for r in rows if r["passes"]), "unpriced": unpriced,
        "warnings": [f"{len(unpriced)} record(s) had no sell price"] if unpriced else [],
    }


@analyzer
def price_tiers(ctx, source: str, price_key: str = "price", own_price_key: str = "own_price") -> dict[str, Any]:
    recs = _records(ctx, source)
    prices = sorted(p for p in (parse_number(r.get(price_key)) for r in recs) if p is not None)
    if not prices:
        return {"note": "no usable competitor prices supplied", "count": 0, "warnings": ["no prices"]}
    q = statistics.quantiles(prices, n=4) if len(prices) >= 4 else [prices[0], statistics.median(prices), prices[-1]]
    out: dict[str, Any] = {"count": len(prices), "min": prices[0], "p25": q[0], "median": statistics.median(prices),
                           "p75": q[-1], "max": prices[-1],
                           "suggested_tiers": {"good": q[0], "better": statistics.median(prices), "best": q[-1]}}
    own = parse_number(ctx.get(own_price_key))
    if own is not None:
        out["own_price"] = own
        out["own_percentile"] = round(sum(p < own for p in prices) / len(prices) * 100)
    if len(prices) < len(recs):
        out["warnings"] = [f"{len(recs) - len(prices)} record(s) had no usable '{price_key}'"]
    return out


@analyzer
def ratio_gap(ctx, source: str, demand_key: str = "demand", supply_key: str = "supply", top: int = 20,
              min_demand: float = 0.0) -> dict[str, Any]:
    """Smoothed demand/supply ratio, (demand+1)/(supply+1): zero supply with real demand
    ranks first instead of vanishing. Rows below min_demand are dropped."""
    rows, dropped = [], 0
    for r in _records(ctx, source):
        d, s = parse_number(r.get(demand_key)), parse_number(r.get(supply_key))
        if d is None or s is None or d < min_demand:
            dropped += 1
            continue
        rows.append({**r, "gap_ratio": round((d + 1) / (s + 1), 2), "zero_supply": s == 0})
    rows.sort(key=lambda r: r["gap_ratio"], reverse=True)
    return {"rows": rows[:top], "warnings": [f"{dropped} row(s) lacked numbers or demand"] if dropped else []}


@analyzer
def win_rate(ctx, source: str, group_key: str = "category", outcome_key: str = "outcome",
             win_values: tuple = ("win", "won", "good", "success", "yes", True), min_sample: int = 10) -> dict[str, Any]:
    """Win rate per group with a 95% Wilson interval; small groups are flagged."""
    wins_set = {str(w).casefold() for w in win_values}
    stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in _records(ctx, source):
        g = str(r.get(group_key, "uncategorized"))
        stats[g][1] += 1
        if str(r.get(outcome_key)).casefold() in wins_set:
            stats[g][0] += 1
    min_sample = int(_num(min_sample, 10))
    table = []
    for g, (w, n) in stats.items():
        z, p = 1.96, w / n
        den = 1 + z * z / n
        centre = (p + z * z / (2 * n)) / den
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        table.append({"group": g, "wins": w, "n": n, "win_rate_pct": round(p * 100, 1),
                      "ci95_pct": [round(max(0, centre - half) * 100, 1), round(min(1, centre + half) * 100, 1)],
                      "small_sample": n < min_sample})
    table.sort(key=lambda t: t["win_rate_pct"], reverse=True)
    return {"groups": table, "note": f"Groups with fewer than {min_sample} decisions are noise, not signal."}


def _x_value(v: Any, i: int) -> float:
    n = parse_number(v)
    if n is not None:
        return n
    if isinstance(v, str):
        s = v.strip()
        m = re.fullmatch(r"(\d{4})[-/ ]?Q([1-4])", s, re.I)
        if m:
            return int(m.group(1)) * 4 + int(m.group(2))
        try:
            return datetime.fromisoformat(s if len(s) > 7 else s + "-01").date().toordinal()
        except ValueError:
            pass
    return float(i)


@analyzer
def trend(ctx, source: str, x_key: str = "period", y_key: str = "score", min_points: int = 5) -> dict[str, Any]:
    """Least-squares slope after sorting by x_key (numbers, ISO dates, YYYY-MM or YYYY-Qn)."""
    pts = []
    for i, r in enumerate(_records(ctx, source)):
        y = parse_number(r.get(y_key))
        if y is not None:
            pts.append((_x_value(r.get(x_key), i), y, r.get(x_key)))
    pts.sort(key=lambda p: p[0])
    if len(pts) < 2:
        return {"note": "need at least two periods", "points": len(pts)}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if len(set(xs)) < 2:
        return {"note": "all periods are identical", "points": len(pts)}
    slope, intercept = statistics.linear_regression(xs, ys)
    direction = "up" if slope > 0 else "down" if slope < 0 else "flat"
    out = {"points": len(pts), "first": {"x": pts[0][2], "y": ys[0]}, "last": {"x": pts[-1][2], "y": ys[-1]},
           "slope_per_x_unit": round(slope, 6), "direction": direction,
           "note": "Correlation, not prediction. Not financial advice."}
    if len(pts) < min_points:
        out["direction"] = f"insufficient data ({direction} on {len(pts)} points; need {min_points})"
        out["warnings"] = [f"only {len(pts)} points"]
    return out


_STOP = set(
    "the a an and or of to in for on with is are was were be it this that at by from as "
    "we you i they our your their my me us them not but if so do does did have has had "
    "can will just very more most also into about than then there here what when how "
    "le la les de des du et un une est pour pas que qui dans sur avec".split()
)


@analyzer
def keyword_frequency(ctx, source: str, text_key: str | list[str] = "text", top: int = 25,
                      min_len: int = 2) -> dict[str, Any]:
    """Top words and two-word phrases (Unicode-aware, so French text works). Phrases are
    built from adjacent words in the original text, not across removed stop words."""
    data = _get(ctx, source) or []
    keys = [text_key] if isinstance(text_key, str) else list(text_key)
    keys += [k for k in ("text", "body", "selftext", "abstract", "comment_text", "title", "content", "quote") if k not in keys]
    texts = []
    for r in data if isinstance(data, list) else [data]:
        if isinstance(r, dict):
            texts.append(" ".join(str(r[k]) for k in keys if r.get(k)))
        else:
            texts.append(str(r))
    words: Counter = Counter()
    bigrams: Counter = Counter()
    for t in texts:
        raw = re.findall(r"[^\W\d_][\w'\-]*", str(t).casefold())
        keep = [w if (len(w) >= min_len and w not in _STOP) else None for w in raw]
        words.update(w for w in keep if w)
        bigrams.update(f"{a} {b}" for a, b in zip(keep, keep[1:]) if a and b)
    out = {"documents": len(texts), "top_terms": words.most_common(top),
           "top_phrases": [p for p in bigrams.most_common(top) if p[1] > 1] or bigrams.most_common(min(top, 10))}
    if texts and not words:
        out["warnings"] = [f"no text found under keys {keys[:4]}"]
    return out


@analyzer
def weighted_score(ctx, source: str, weights: dict[str, float], top: int = 20) -> dict[str, Any]:
    rows = []
    total_w = sum(weights.values()) or 1
    for r in _records(ctx, source):
        score = sum(_num(r.get(k)) * w for k, w in weights.items()) / total_w
        rows.append({**r, "score": round(score, 2)})
    rows.sort(key=lambda r: r["score"], reverse=True)
    return {"weights": weights, "rows": rows[:top]}


_EMPTY = {"", "n/a", "na", "none", "null", "-", "no"}


@analyzer
def filter_records(ctx, source: str, key: str, equals: Any = None, min: float | None = None,
                   max: float | None = None, missing_or_empty: bool = False) -> dict[str, Any]:
    """Keep records matching the filter. missing_or_empty=True keeps records whose key is
    absent, blank or 'N/A' (e.g. businesses with no website)."""
    keep = []
    for r in _records(ctx, source):
        v = r.get(key)
        if missing_or_empty:
            if v is None or str(v).strip().casefold() in _EMPTY:
                keep.append(r)
            continue
        if equals is not None and v != equals:
            continue
        n = parse_number(v)
        if min is not None and (n is None or n < min):
            continue
        if max is not None and (n is None or n > max):
            continue
        keep.append(r)
    return {"filter": {"key": key, "equals": equals, "min": min, "max": max, "missing_or_empty": missing_or_empty},
            "kept": len(keep), "records": keep}


@analyzer
def novel_destinations(ctx, source: str, watch_key: str = "tail", place_key: str = "to",
                       date_key: str = "date", watchlist: Any = None, baseline_days: int = 90,
                       window_days: int = 14, known_places: list[str] | None = None) -> dict[str, Any]:
    """Per aircraft: destinations in the recent window never (or rarely) seen in the baseline
    period before it. Frequency alone isn't 'unusual'; novelty against a baseline is."""
    tails: set[str] = set()
    for w in watchlist or []:
        if isinstance(w, dict):
            tails |= {str(t).upper() for t in w.get("known_tail_numbers") or w.get("tails") or []}
            if w.get("hq_airport"):
                (known_places := known_places or []).append(str(w["hq_airport"]))
        elif isinstance(w, str):
            tails.add(w.upper())
    known = {str(p).upper() for p in known_places or []}  # home bases are never 'novel'
    legs = []
    for r in _records(ctx, source):
        d = r.get(date_key)
        try:
            day = datetime.fromisoformat(str(d)[:10]).date()
        except ValueError:
            continue
        legs.append((str(r.get(watch_key, "")).upper(), str(r.get(place_key, "")).upper(), day, r))
    if not legs:
        return {"destinations": [], "warnings": ["no dated flight legs"]}
    end = max(day for *_, day, _ in legs)
    win_start = end.toordinal() - window_days
    base_start = win_start - baseline_days
    seen: dict[tuple[str, str], int] = Counter()
    recent: dict[tuple[str, str], list[date]] = defaultdict(list)
    for tail, place, day, _ in legs:
        if tails and tail not in tails:
            continue
        o = day.toordinal()
        if base_start <= o < win_start:
            seen[(tail, place)] += 1
        elif o >= win_start:
            recent[(tail, place)].append(day)
    out = [{"tail": t, "destination": p, "visits_in_window": len(ds), "visits_in_baseline": seen.get((t, p), 0),
            "last_seen": max(ds).isoformat()}
           for (t, p), ds in recent.items() if p not in known and seen.get((t, p), 0) <= 1]
    out.sort(key=lambda x: (x["visits_in_baseline"], -x["visits_in_window"]))
    warnings = []
    if tails and not any(t in tails for t, *_ in legs):
        warnings.append("no legs matched the watchlist tail numbers")
    span = end.toordinal() - min(day for *_, day, _ in legs).toordinal()
    if span < window_days + 30:
        warnings.append(f"only {span} days of history; the baseline is thin")
    return {"window_days": window_days, "baseline_days": baseline_days, "destinations": out,
            "warnings": warnings, "note": "Novel trips are hypotheses, not evidence. Not financial advice."}


@analyzer
def mention_rate(ctx, source: str, brand: str = "", competitors: list[str] | None = None,
                 text_key: str = "answer", question_key: str = "question") -> dict[str, Any]:
    """Share of AI answers that mention each brand (case-insensitive, word boundary)."""
    recs = _records(ctx, source)
    brand = re.sub(r"\s*\(.*\)\s*$", "", str(brand or "")).strip()  # "Acme (form builder)" -> "Acme"
    names = [n for n in [brand, *(competitors or [])] if n]
    counts = {n: 0 for n in names}
    per_q: dict[str, dict[str, int]] = defaultdict(lambda: Counter())
    for r in recs:
        text = str(r.get(text_key) or r.get("text") or "")
        for n in names:
            if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text, re.I):
                counts[n] += 1
                per_q[str(r.get(question_key, ""))][n] += 1
    total = len(recs) or 1
    table = [{"name": n, "mentions": c, "share_pct": round(c / total * 100, 1), "is_you": n == brand}
             for n, c in counts.items()]
    table.sort(key=lambda t: t["mentions"], reverse=True)
    return {"answers": len(recs), "rows": table,
            "questions_missing_you": [q for q, c in per_q.items() if brand and not c.get(brand)]
            + [str(r.get(question_key)) for r in recs if str(r.get(question_key, "")) not in per_q],
            "warnings": ["no AI answers to score"] if not recs else []}


@analyzer
def checklist(ctx, items: list[str], title: str = "Checklist", done_map: dict[str, str] | None = None) -> dict[str, Any]:
    """A checklist; items listed in done_map are ticked from boolean inputs."""
    done_map = done_map or {}
    return {"title": title, "items": [{"item": i, "done": bool(ctx.get(done_map[i])) if i in done_map else False}
                                      for i in items]}


@analyzer
def verify_quotes(ctx, source: str, corpus: str, quote_key: str = "quote", text_key: str = "text") -> dict[str, Any]:
    """Keep only model-extracted items whose quote really appears in the gathered texts
    (whitespace and case-insensitive). Stops invented 'facts' reaching ad copy."""
    items = _records(ctx, source)
    texts = []
    for r in (_get(ctx, corpus) or []):
        texts.append(str(r.get(text_key, "")) if isinstance(r, dict) else str(r))
    hay = re.sub(r"\s+", " ", " ".join(texts)).casefold()
    rows = []
    for it in items:
        q = re.sub(r"\s+", " ", str(it.get(quote_key, ""))).strip().strip('"').casefold()
        rows.append({**it, "verified": bool(q) and q in hay})
    bad = sum(1 for r in rows if not r["verified"])
    return {"rows": [r for r in rows if r["verified"]], "rejected": [r for r in rows if not r["verified"]],
            "warnings": [f"{bad} item(s) quoted text not found in the sources and were dropped"] if bad else []}


@analyzer
def bid_pricing(ctx, source: str, quotes: str, markup_pct: float = 20.0, id_key: str = "id",
                quote_id_key: str = "opportunity_id", qty_key: str = "quantity", cost_key: str = "unit_cost") -> dict[str, Any]:
    """Join supplier quotes to opportunities; price each bid at the cheapest quote plus markup."""
    qs = _records(ctx, quotes)
    rows = []
    for o in _records(ctx, source):
        cands = [q for q in qs if str(q.get(quote_id_key)) == str(o.get(id_key)) and parse_number(q.get(cost_key)) is not None]
        qty = parse_number(o.get(qty_key))
        row = {"opportunity": o.get(id_key), "title": o.get("title"), "quantity": qty, "quotes": len(cands)}
        if cands:
            best = min(cands, key=lambda q: _num(q.get(cost_key)))
            unit = _num(best.get(cost_key))
            price = unit * (1 + _num(markup_pct) / 100)
            row.update({"best_supplier": best.get("supplier"), "unit_cost": unit, "unit_bid_price": round(price, 2),
                        "lead_time_days": best.get("lead_time_days"),
                        "total_cost": round(unit * qty, 2) if qty else None,
                        "total_bid": round(price * qty, 2) if qty else None,
                        "gross_profit": round((price - unit) * qty, 2) if qty else None})
        rows.append(row)
    missing = sum(1 for r in rows if not r["quotes"])
    return {"markup_pct": _num(markup_pct), "rows": rows,
            "warnings": [f"{missing} opportunity(ies) have no supplier quote"] if missing else []}


def days_between(a: str, b: str | None = None) -> int | None:
    try:
        d1 = datetime.fromisoformat(a[:10]).date()
        d2 = datetime.fromisoformat(b[:10]).date() if b else date.today()
        return (d2 - d1).days
    except (TypeError, ValueError):
        return None
