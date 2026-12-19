#!/usr/bin/env python3
"""Roll-Up Radar name-filter evaluation (stdlib only, offline).

Runs the filter and the name-only score over the labelled lists in
fixtures/rollup-radar/eval/ and prints recall and false-flag rates:

  known_platforms.txt  roll-up platform brands as plausible .com names (assembled from memory,
                       NOT verified, for regression only)
  single_shops.txt     made-up single practices / shops ("Smith Dental Group")
  nonsense.txt         names that must never be flagged

Definitions
  recall              known platforms flagged / all known platforms
  shop false flags    single shops flagged AND not shop-shaped (name-only score >= the neutral
                      base): a shop that would rank like a real candidate
  nonsense flagged    nonsense names flagged at all

Usage:  python3 scripts/rollup_eval.py [--misses]
These numbers come from a hand-made list, not a backtest; a real backtest on live feeds is still needed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "fixtures" / "rollup-radar" / "eval"
PRACTICE_SECTORS = ("dental", "veterinary")


def load(name: str) -> list[tuple[str, str]]:
    """[(domain, sector or '')] from one eval file; '#' lines and blanks are skipped."""
    out = []
    for line in (EVAL_DIR / name).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            parts = line.split("\t")
            out.append((parts[0].strip().lower(), parts[1].strip() if len(parts) > 1 else ""))
    return out


def evaluate() -> dict:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from getem.methods import _rollup as R

    def run(domain: str) -> dict:
        c = R.classify(domain)
        if c["status"] == "flagged":
            c["name_score"] = R.score_candidate(c, {}, None)[0]
        return c

    known = [(d, sec, run(d)) for d, sec in load("known_platforms.txt")]
    shops = [(d, run(d)) for d, _ in load("single_shops.txt")]
    junk = [(d, run(d)) for d, _ in load("nonsense.txt")]
    flagged = [x for x in known if x[2]["status"] == "flagged"]
    outside = [x for x in known if x[1] not in PRACTICE_SECTORS]
    shop_flagged = [x for x in shops if x[1]["status"] == "flagged"]
    shop_false = [x for x in shop_flagged if x[1]["name_score"] >= R.BASE_POINTS]
    junk_flagged = [x for x in junk if x[1]["status"] == "flagged"]

    def avg(xs: list[int]) -> float | None:
        return round(sum(xs) / len(xs), 2) if xs else None

    return {
        "filter_version": R.FILTER_VERSION, "score_version": R.SCORE_VERSION,
        "known": len(known), "known_flagged": len(flagged),
        "recall": round(len(flagged) / len(known), 3),
        "known_outside_dental_vet": len(outside),
        "known_outside_flagged": sum(x[2]["status"] == "flagged" for x in outside),
        "recall_outside_dental_vet": round(sum(x[2]["status"] == "flagged" for x in outside) / len(outside), 3),
        "known_shop_shaped": sum(x[2].get("shape") == "shop" for x in flagged),
        "known_avg_name_score": avg([x[2]["name_score"] for x in flagged]),
        "shops": len(shops), "shops_flagged": len(shop_flagged),
        "shops_shop_shaped": sum(x[1].get("shape") == "shop" for x in shop_flagged),
        "shop_false_flags": len(shop_false),
        "shop_false_flag_rate": round(len(shop_false) / len(shops), 3),
        "shops_avg_name_score": avg([x[1]["name_score"] for x in shop_flagged]),
        "nonsense": len(junk), "nonsense_flagged": len(junk_flagged),
        "nonsense_flag_rate": round(len(junk_flagged) / len(junk), 3),
        "misses": [d for d, _, c in known if c["status"] != "flagged"],
        "shop_false_flag_names": [d for d, _ in shop_false],
        "nonsense_flagged_names": [d for d, _ in junk_flagged],
    }


def main(argv: list[str]) -> int:
    r = evaluate()
    print(f"Roll-Up Radar filter eval (filter {r['filter_version']}, score {r['score_version']})")
    print("Eval set assembled from memory, not verified; regression only, not a backtest.")
    print(f"recall (known platforms flagged):   {r['known_flagged']}/{r['known']} = {r['recall']:.1%}")
    print(f"  outside dental and vet:           {r['known_outside_flagged']}/{r['known_outside_dental_vet']} "
          f"= {r['recall_outside_dental_vet']:.1%}")
    print(f"  flagged but shop-shaped:          {r['known_shop_shaped']}; average name-only score {r['known_avg_name_score']}")
    print(f"single shops flagged (candidates):  {r['shops_flagged']}/{r['shops']}, shop-shaped {r['shops_shop_shaped']}, "
          f"average name-only score {r['shops_avg_name_score']}")
    print(f"shop false flags (not shop-shaped): {r['shop_false_flags']}/{r['shops']} = {r['shop_false_flag_rate']:.1%}")
    print(f"nonsense flagged:                   {r['nonsense_flagged']}/{r['nonsense']} = {r['nonsense_flag_rate']:.1%}")
    if r["nonsense_flagged_names"]:
        print("  " + ", ".join(r["nonsense_flagged_names"]))
    if "--misses" in argv:
        print("shop false flags: " + ", ".join(r["shop_false_flag_names"]))
        print("missed platforms: " + ", ".join(r["misses"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
