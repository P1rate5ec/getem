"""Roll-Up Radar signal quality: recall, precision, name shape, the score table and versions.

Pins the fixes for the Dec 2026 review (findings 3, 4 and 8):
- recall: the trade vocabulary goes well beyond dental and vet, plus generic platform phrases;
- precision: keywords count only at word boundaries, never inside another word or a known
  brand; single shops stay candidates but score low with an explicit reason;
- score: not checked = 0, checked and negative = points off, no free point for a new name, an
  initials-only Form D can never lift a name into the top band, platform > shop on the name alone;
- versions: SCORE_VERSION / FILTER_VERSION and the contract fields on every signal.

The eval set under fixtures/rollup-radar/eval/ was assembled from memory and is NOT verified;
the numbers pinned here are regression floors, not a backtest. All offline.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from getem import MockProvider, registry, run_tool
from getem.core.pipeline import RunOptions
from getem.methods import _rollup as R

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "fixtures" / "rollup-radar" / "eval"
SLUG = "pe-rollup-radar"

# Bump together: editing getem/data/rollup_keywords.json changes this fingerprint, and the test
# below then asks for a new FILTER_VERSION (see the bump rule in _rollup.py).
KEYWORDS_FINGERPRINT = {"2026.12.19-2": "e15069f696945ce9"}


def _eval_module():
    spec = importlib.util.spec_from_file_location("rollup_eval", ROOT / "scripts" / "rollup_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ev():
    return _eval_module().evaluate()


def by_factor(reasons):
    return {r["factor"]: r for r in reasons}


def name_score(domain):
    c = R.classify(domain)
    assert c["status"] == "flagged", c
    score, reasons = R.score_candidate(c, {}, "2026-12-17")
    assert score == sum(r["points"] for r in reasons) or score in (1, 10)
    return score, reasons, c


# ---------- versions ----------------------------------------------------------------------------

def test_versions_are_strings_and_the_keyword_file_is_pinned():
    for v in (R.SCORE_VERSION, R.FILTER_VERSION):
        assert isinstance(v, str) and re.fullmatch(r"\d{4}\.\d{2}\.\d{2}-\d+", v), v
    data = json.loads(R.KEYWORDS_FILE.read_text(encoding="utf-8"))
    fp = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    assert R.FILTER_VERSION in KEYWORDS_FINGERPRINT, "bump FILTER_VERSION and pin the new fingerprint"
    assert KEYWORDS_FINGERPRINT[R.FILTER_VERSION] == fp, (
        f"rollup_keywords.json changed (fingerprint {fp}): bump FILTER_VERSION in _rollup.py and pin it here")
    res = R.filter_domains(["texasroofinggroup.com"])
    assert res["filter_version"] == R.FILTER_VERSION


def test_keyword_file_is_packaged_and_well_formed():
    assert R.KEYWORDS_FILE.parent.name == "data" and R.KEYWORDS_FILE.parent.parent.name == "getem"
    assert "data/*" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert {"group", "partners", "holdings", "alliance", "brands"} <= set(R.DEFAULT_SUFFIXES)   # the spec's five
    assert "capital" not in R.DEFAULT_SUFFIXES and "capital" in R.FINANCE_WORDS
    assert len(R.DEFAULT_TRADES) >= 40 and all(R.DEFAULT_TRADES.values())
    assert set(R.PRACTICE_TRADES) <= set(R.DEFAULT_TRADES)


# ---------- recall (finding 3) -----------------------------------------------------------------

@pytest.mark.parametrize("domain,trade", [
    # the spec's base rule: trade + group/partners/holdings/alliance/brands, .com only
    ("texasroofinggroup.com", "roofing"),
    ("guildgaragegroup.com", "garage door"),
    ("fremontelectriciangroup.com", "electrical"),
    # trades well beyond dental and vet
    ("coastalhvacpartners.com", "hvac"),
    ("summitpestholdings.com", "pest control"),
    ("pinnaclelawncarebrands.com", "landscaping"),
    ("evergreentreecarepartners.com", "tree care"),
    ("bluelineautoglassgroup.com", "auto glass"),
    ("keystonecollisioncenters.com", "collision repair"),
    ("brightcarwashholdings.com", "car wash"),
    ("atlasrestorationpartners.com", "restoration"),
    ("crestsepticalliance.com", "septic"),
    ("ironwoodpavingpartners.com", "paving"),
    ("sentryfireprotectionpartners.com", "fire and security"),
    ("vertexelevatorgroup.com", "elevator"),
    ("motionphysicaltherapypartners.com", "physical therapy"),
    ("clearskindermatologypartners.com", "dermatology"),
    ("brightviseyecarepartners.com", "eye care"),
    ("harborbehavioralhealthpartners.com", "behavioural health"),
    ("lumamedspapartners.com", "med spa"),
    ("quickurgentcarepartners.com", "urgent care"),
    ("ledgeraccountingpartners.com", "accounting"),
    ("anchorinsuranceagencypartners.com", "insurance agency"),
    ("bastionmanageditpartners.com", "managed it"),
    ("serenityfuneralpartners.com", "funeral"),
    ("sproutchildcarepartners.com", "childcare"),
    ("rapidtowingholdings.com", "towing"),
    ("clearviewwindowanddoorgroup.com", "windows"),
    ("primejanitorialpartners.com", "cleaning"),
])
def test_recall_trades_beyond_dental_and_vet(domain, trade):
    c = R.classify(domain)
    assert c["status"] == "flagged" and c["trade"] == trade, c


@pytest.mark.parametrize("domain,needle", [
    ("heartlandhomeservices.com", "home services"),           # no suffix word needed
    ("bluecardinalhomeservicesgroup.com", "home services"),
    ("granitepeakresidentialservices.com", "residential services"),
    ("ironclad-facility-services.com", "facility services"),
    ("apexservicepartners.com", "service"),                   # Service Partners: no trade word at all
    ("northwindservicesgroup.com", "services"),
    ("summitservicebrands.com", "service"),
    ("bluestonefamilyofbrands.com", "family of brands"),
])
def test_generic_platform_phrases_need_no_trade_word(domain, needle):
    c = R.classify(domain)
    assert c["status"] == "flagged" and c["shape"] == "platform", c
    assert needle in c["reason"]


def test_not_every_services_name_is_a_trade():
    for d in ("customerservicegroup.com", "financialservicesgroup.com", "legalservicespartners.com",
              "webservicesgroup.com", "translationservicespartners.com"):
        c = R.classify(d)
        assert c["status"] == "near_miss" and "is not a local trade" in c["reason"], c


def test_eval_recall_floors(ev):
    # before (filter of Dec 18, 2026): 40/416 = 9.6% overall and 7/335 = 2.1% outside dental and vet
    assert ev["known"] >= 400
    assert ev["recall"] >= 0.27, ev["recall"]
    assert ev["recall_outside_dental_vet"] >= 0.21, ev["recall_outside_dental_vet"]
    # the flagged platforms rank above the flagged shops on the name alone
    assert ev["known_avg_name_score"] >= R.BASE_POINTS + 0.5 > ev["shops_avg_name_score"] + 1.5


# ---------- precision (finding 4) --------------------------------------------------------------

@pytest.mark.parametrize("domain,code,needle", [
    ("cleaninggroupon.com", "no_suffix", "groupon"),           # the three names the review found flagged
    ("glassdoorgroup.com", "keyword_inside_word", "glassdoor"),
    ("talentpoolgroup.com", "keyword_inside_word", "talentpool"),
    ("regroupdental.com", "no_suffix", "regroup"),
    ("pooltablepartners.com", "keyword_inside_word", "pool"),  # short keyword running into another word
    ("tirelessgroup.com", "keyword_inside_word", "tire"),
    ("velvetgroup.com", "keyword_inside_word", "velvet"),
    ("roofingcapitalpartners.com", "finance_name", "investment firm"),   # capital partners is NOT a roll-up
    ("dentalequitypartners.com", "finance_name", "equity"),
    ("summitcapitalpartners.com", "no_trade", "investment firm"),
])
def test_substrings_and_brands_never_flag(domain, code, needle):
    c = R.classify(domain)
    assert c["status"] == "near_miss" and c["reason_code"] == code, c
    assert needle in c["reason"]


def test_suffix_inside_a_compound_does_not_block_a_real_trade():
    # 'agegroup' and 'regroup' are collision words, but here the front part belongs to the trade
    assert R.classify("guildgaragegroup.com")["status"] == "flagged"
    assert R.classify("quickurgentcaregroup.com")["status"] == "flagged"


def test_the_suffix_must_end_the_name():
    assert R.classify("groupon-deals.com")["status"] == "ignored"
    assert R.classify("roofinggroupcasino.com")["reason_code"] == "spam"
    assert R.classify("peakdentalpartnersusa.com")["status"] == "flagged"      # fillers and places may follow
    assert R.classify("peakdentalpartners-tx.com")["status"] == "flagged"
    assert R.classify("dentalpartnersonline.com")["status"] == "flagged"


def test_eval_precision_ceilings(ev):
    # before: 11/88 nonsense names flagged, and 70/85 single shops flagged at the same score as anything else
    assert ev["nonsense_flagged"] == 0, ev["nonsense_flagged_names"]
    assert ev["shop_false_flag_rate"] <= 0.03, ev["shop_false_flag_names"]
    assert ev["shops_shop_shaped"] >= 0.9 * ev["shops"]


@pytest.mark.parametrize("domain,needle", [
    ("smithdentalgroup.com", "'smith' is a personal name"),
    ("fremontelectriciangroup.com", "'fremont' is a city name"),
    ("joesplumbinggroup.com", "'joes' is a personal name"),
    ("patelfamilydentalgroup.com", "family business"),
    ("mainstreetdentalgroup.com", "street or neighbourhood"),
    ("bestroofinggroup.com", "lead-generation"),
    ("lakeviewdentalgroup.com", "everyday name of one practice"),
])
def test_single_shops_stay_candidates_with_a_low_score_and_the_reason(domain, needle):
    score, reasons, c = name_score(domain)
    assert c["shape"] == "shop" and score < R.BASE_POINTS
    shape = by_factor(reasons)["name_shape"]
    assert shape["points"] < 0 and needle in shape["detail"], shape


def test_platform_shaped_names_outscore_shop_shaped_names_with_no_other_evidence():
    shop, _, _ = name_score("smithdentalgroup.com")
    neutral, reasons, _ = name_score("texasroofinggroup.com")
    platform, preasons, _ = name_score("southernveterinarypartners.com")
    assert shop < neutral < platform
    assert "state name" in by_factor(reasons)["name_shape"]["detail"]
    detail = by_factor(preasons)["name_shape"]["detail"]
    assert "'partners' is a word single shops rarely use" in detail and "'southern'" in detail
    # name shape is capped at +/-2
    for d in ("smithdentalgroup.com", "drmillerfamilydentalgroup.com", "usdermatologypartners.com"):
        assert abs(by_factor(name_score(d)[1])["name_shape"]["points"]) <= R.SHAPE_CAP


# ---------- score (finding 8) ------------------------------------------------------------------

CAND = {"domain": "guildgaragegroup.com", "trade": "garage door", "words": ["guild", "garage", "group"],
        "name": "Guild Garage Group", "initials": "GGG", "reason": "trade word 'garage' followed by 'group'"}


def test_not_checked_and_checked_negative_do_not_score_the_same():
    unchecked, r1 = R.score_candidate(CAND, {"form_d_note": "not checked (offline)"}, "2026-12-17")
    negative, r2 = R.score_candidate(CAND, {"form_d_note": "no Form D in the last 12 months matched \"GGG I LLC\""},
                                     "2026-12-17")
    assert unchecked == R.BASE_POINTS == negative         # looking and finding nothing is not worse than not looking
    assert by_factor(r1)["form_d"]["points"] == 0 and "not checked" in by_factor(r1)["form_d"]["detail"]
    assert by_factor(r2)["form_d"]["points"] == 0 and by_factor(r2)["form_d"]["checked"] is True
    assert by_factor(r2)["form_d"]["detail"].startswith("checked:")
    # the two are told apart by the coverage, not by the score
    assert R.evidence_coverage(r1) == {"checked": 0, "of": 4, "not_checked": ["registration", "site", "certificate", "form_d"]}
    assert R.evidence_coverage(r2) == {"checked": 1, "of": 4, "not_checked": ["registration", "site", "certificate"]}
    gone, r3 = R.score_candidate(CAND, {"rdap": {"found": False}}, "2026-12-17")
    assert gone == unchecked - 1 and by_factor(r3)["registration"]["points"] == -1


def test_no_form_d_costs_a_point_only_for_a_name_known_to_be_older():
    def pts(registered):
        rdap = {"found": True, "registered": registered, "registrar": "GoDaddy.com, LLC"} if registered else None
        _, rs = R.score_candidate(CAND, {"rdap": rdap, "form_d_note": "no Form D matched"}, "2026-12-17")
        return by_factor(rs)["form_d"]["points"]
    assert pts("2026-12-16") == pts("2026-11-17") == pts(None) == 0      # up to 30 days old, or age unknown
    assert pts("2026-11-16") == pts("2020-01-01") == R.POINTS["form_d_none"] == -1
    # the audit's example: guildgaragegroup.com the day after it was registered, everything checked
    score, rs = R.score_candidate(CAND, {"rdap": {"found": True, "registered": "2023-07-09", "registrar": "GoDaddy.com, LLC"},
                                         "site": {"status": None}, "cert": {"certificates": 0},
                                         "form_d_note": "no Form D matched"}, "2023-07-10")
    assert score == R.BASE_POINTS and R.evidence_coverage(rs)["checked"] == 4


def test_check_limit_spends_its_lookups_on_the_most_platform_shaped_names(monkeypatch):
    import getem.connectors as con
    asked = []

    def fake(name, params, _):
        asked.append(params["domain"] if "domain" in params else name)
        return [], None
    monkeypatch.setattr(con, "run_connector", fake)
    names = ["smithdentalgroup.com", "texasroofinggroup.com", "southernveterinarypartners.com", "peakdentalpartners.com"]
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "feed_date": "2026-12-17", "domains": names,
                                        "check_limit": 2, "filing_first": "off"}, MockProvider(), RunOptions(offline=False))
    looked_up = {d for d in asked if d.endswith(".com")}
    assert looked_up == {"southernveterinarypartners.com", "peakdentalpartners.com"}
    out = {s.name: s.output for s in res.steps}
    assert [r["domain"] for r in out["evidence"]["records"]] == names          # the report keeps the feed's order
    assert all("over check_limit" in r["site_note"] for r in out["evidence"]["records"][:2])


def test_a_new_registration_earns_nothing():
    score, reasons = R.score_candidate(CAND, {"rdap": {"found": True, "registered": "2026-12-16",
                                                        "registrar": "Example Registrar"}}, "2026-12-17")
    reg = by_factor(reasons)["registration"]
    assert reg["points"] == 0 and "new-domain feed" in reg["detail"] and score == R.BASE_POINTS
    assert R.POINTS["registered_recent"] == 0


def test_no_site_or_certificate_yet_is_neutral_but_labelled_checked():
    _, reasons = R.score_candidate(CAND, {"site": {"status": None}, "cert": {"certificates": 0}}, "2026-12-17")
    f = by_factor(reasons)
    assert f["site"]["points"] == 0 and f["site"]["detail"].startswith("checked:")
    assert f["certificate"]["points"] == 0 and f["certificate"]["detail"].startswith("checked:")


@pytest.mark.parametrize("filing,kind,points", [
    ({"match_kind": "full_name"}, "full_name", 3),
    ({"match_kind": "initials"}, "initials", 1),
    ({"matched_on": "name"}, "full_name", 3),             # older field name
    ({"matched_on": "initials"}, "initials", 1),
    ({}, "initials", 1),                                  # no kind stated: the weaker match, never a full name
    ({"match_kind": "full_name", "matched_on": "initials"}, "full_name", 3),   # the new field wins
])
def test_form_d_match_kind_is_read_gracefully(filing, kind, points):
    f = {"entity": "GGG I LLC", "filed": "2026-10-01", "amount": 50_000_000, **filing}
    assert R.form_d_match_kind(f) == kind
    _, reasons = R.score_candidate(CAND, {"form_d": [f]}, "2026-12-17")
    fx = by_factor(reasons)
    assert fx["form_d"]["points"] == points
    assert fx["form_d_amount"]["points"] == (1 if kind == "full_name" else 0)
    if not filing:
        assert "no match kind stated" in fx["form_d"]["detail"]


def test_an_initials_collision_cannot_lift_a_family_practice():
    # the review's case: one initials collision lifted a family practice to 8
    c = R.classify("smithfamilydentalgroup.com")
    full_house = {"rdap": {"found": True, "registered": "2026-12-16", "registrar": "MarkMonitor Inc."},
                  "site": {"status": 200}, "form_d": [{"entity": "SFDG I LLC", "filed": "2026-11-01",
                                                       "amount": 80_000_000, "match_kind": "initials"}]}
    score, reasons = R.score_candidate(c, full_house, "2026-12-17")
    assert score <= 4 and by_factor(reasons)["form_d"]["points"] == 1
    # a name that sits at 7 without the filing: the initials match may not be what lifts it to 8
    best = {**full_house, "pe_signals": [{"note": "x"}], "cert": {"certificates": 1}}
    without = {k: v for k, v in best.items() if k != "form_d"}
    assert R.score_candidate(CAND, without, "2026-12-17")[0] == R.TOP_BAND - 1
    score, reasons = R.score_candidate(CAND, best, "2026-12-17")
    assert score == R.TOP_BAND - 1 == sum(r["points"] for r in reasons)
    cap = by_factor(reasons)["initials_cap"]
    assert cap["points"] == -1 and "top band" in cap["detail"]
    # a name already in the top band on other evidence keeps its score (the initials did not lift it)
    platform = R.classify("usdermatologypartners.com")
    assert R.score_candidate(platform, without, "2026-12-17")[0] >= R.TOP_BAND
    assert "initials_cap" not in by_factor(R.score_candidate(platform, best, "2026-12-17")[1])
    # a full-name match with the same evidence lifts the plain name into the top band
    named = {**best, "form_d": [{"entity": "Guild Garage Group LLC", "filed": "2026-11-01",
                                 "amount": 80_000_000, "match_kind": "full_name"}]}
    assert R.score_candidate(CAND, named, "2026-12-17")[0] == 10


def test_score_bands_and_clamp():
    assert R.score_band(R.TOP_BAND) == "top" and R.score_band(R.TOP_BAND - 1) == "middle" and R.score_band(2) == "low"
    low = {"rdap": {"found": True, "registered": "2019-01-01", "registrar": "x"}, "site": {"parked": True},
           "form_d_note": "no Form D in the last 12 months matched x"}
    score, reasons = R.score_candidate(R.classify("smithdentalgroup.com"), low, "2026-12-17")
    assert score == 1 and sum(r["points"] for r in reasons) < 1           # clamped at 1


def test_candidates_without_shape_fields_are_shaped_from_the_domain():
    score, reasons = R.score_candidate({"domain": "smithdentalgroup.com", "reason": "x"}, {}, None)
    assert by_factor(reasons)["name_shape"]["points"] == -2 and score == 1
    score, reasons = R.score_candidate({"reason": "x"}, {}, None)
    assert by_factor(reasons)["name_shape"] == {"factor": "name_shape", "points": 0, "detail": "name shape not assessed",
                                                   "checked": False}


# ---------- overrides still work --------------------------------------------------------------

def test_overrides_replace_the_lists():
    res = R.filter_domains(["texasbakerycollective.com", "texasroofinggroup.com"],
                           trades={"bakery": ["bakery"]}, suffixes=["collective"])
    assert [(c["domain"], c["trade"]) for c in res["flagged"]] == [("texasbakerycollective.com", "bakery")]
    # with custom suffixes, the default strong-suffix cue is not applied
    c = R.classify("windowcapital.com", suffixes=("capital",))
    assert c["status"] == "flagged" and c["shape"] == "neutral"


# ---------- the radar emits the contract fields --------------------------------------------------

def run_radar(data):
    return run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, **data}, MockProvider(),
                    RunOptions(offline=True))


def test_radar_signals_carry_versions_origin_and_registration_date():
    res = run_radar({"feed_date": "2026-12-17",
                     "domains": ["smithdentalgroup.com", "southernveterinarypartners.com", "heartlandhomeservices.com",
                                 "cleaninggroupon.com", "glassdoorgroup.com"],
                     "rdap_records": [{"domain": "heartlandhomeservices.com", "registered": "2026-12-15T08:00:00Z",
                                       "registrar": "Example Registrar"}]})
    radar = next(s for s in res.steps if s.name == "radar").output
    sigs = {s["key"]: s for s in radar["signals"]}
    assert set(sigs) == {"smithdentalgroup.com", "southernveterinarypartners.com", "heartlandhomeservices.com"}
    for s in sigs.values():
        assert s["origin"] == "domain" and s["score_version"] == R.SCORE_VERSION
        assert s["filter_version"] == R.FILTER_VERSION
        assert sum(r["points"] for r in s["reasons"]) == s["score"]
        assert sum(not isinstance(v, (dict, list)) for v in s.values()) <= 10   # the report still shows a table
    assert sigs["heartlandhomeservices.com"]["registered_on"] == "2026-12-15"
    assert sigs["smithdentalgroup.com"]["registered_on"] is None                # not checked: null, not invented
    assert sigs["smithdentalgroup.com"]["checks"]["name_shape"] == "shop"
    assert [s["key"] for s in radar["signals"]][-1] == "smithdentalgroup.com"   # the shop ranks last
    assert radar["score_version"] == R.SCORE_VERSION and radar["filter_version"] == R.FILTER_VERSION
    near = {n["domain"] for n in radar["near_misses"]}
    assert {"cleaninggroupon.com", "glassdoorgroup.com"} <= near
    rows = next(s for s in res.steps if s.name == "shortlist").output["rows"]
    assert {r["domain"]: r["shape"] for r in rows}["smithdentalgroup.com"] == "shop"


def test_sample_day_still_surfaces_fremont_and_keeps_the_near_miss():
    res = run_radar({"nrd_file": "fixtures/rollup-radar/nrd-2026-12-17-sample.txt", "source": "file"})
    radar = next(s for s in res.steps if s.name == "radar").output
    assert [s["key"] for s in radar["signals"]] == ["fremontelectriciangroup.com"]
    near = {n["domain"]: n for n in radar["near_misses"]}
    assert near["unitedcapital-window.com"]["reason_code"] == "no_suffix"


# ---------- the eval set itself ----------------------------------------------------------------

def test_eval_files_are_labelled_and_not_copied_into_the_keywords():
    head = (EVAL / "known_platforms.txt").read_text(encoding="utf-8")[:600].lower()
    assert "assembled from memory, not verified, for regression only" in head
    for name in ("single_shops.txt", "nonsense.txt"):
        assert "for regression only" in (EVAL / name).read_text(encoding="utf-8")[:400].lower()
    data = json.loads(R.KEYWORDS_FILE.read_text(encoding="utf-8"))
    vocab: set[str] = set()

    def walk(x):
        if isinstance(x, str):
            vocab.add(R._flat(x))
        elif isinstance(x, dict):
            for k, v in x.items():
                if not str(k).startswith("_"):
                    vocab.add(R._flat(k))
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk({k: v for k, v in data.items() if not k.startswith("_")})
    ev_mod = _eval_module()
    for f in ("known_platforms.txt", "single_shops.txt", "nonsense.txt"):
        for domain, _ in ev_mod.load(f):
            sld = domain.split(".")[0].replace("-", "")
            assert sld not in vocab, f"{domain} from the eval set is copied into the keyword lists"


def test_eval_script_runs_and_prints_the_numbers():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "rollup_eval.py")], capture_output=True,
                         text=True, timeout=120, cwd=str(ROOT))
    assert out.returncode == 0, out.stderr
    assert "recall" in out.stdout and "nonsense flagged" in out.stdout and "not verified" in out.stdout
