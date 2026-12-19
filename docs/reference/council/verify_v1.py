
import json, subprocess, sys, os, tempfile
sys.path.insert(0, "/workspace/angus-methods")
os.chdir("/workspace/angus-methods")
PY = ".venv/bin/python"
def cli(*a, inp=None):
    env = dict(os.environ); env.pop("ANTHROPIC_API_KEY", None); env.pop("OPENAI_API_KEY", None)
    r = subprocess.run([PY, "-m", "angus_methods", *a], capture_output=True, text=True, env=env, input=inp)
    return r.returncode, (r.stderr.strip().splitlines() or [""])[-1][:120]
res = {}
res["model_with_mock"] = cli("run", "competitor-price-research", "-i", "examples/competitor-price-research.json", "--model", "x")
res["missing_file"] = cli("run", "competitor-price-research", "-i", "nope.json")
open("/tmp/bad.json","w").write("{bad"); res["bad_json"] = cli("run", "competitor-price-research", "-i", "/tmp/bad.json")
open("/tmp/list.json","w").write("[]"); res["list_json"] = cli("run", "competitor-price-research", "-i", "/tmp/list.json")
from angus_methods.core.registry import registry
from angus_methods.core.pipeline import run_tool
from angus_methods import analyzers as A
# which tools have when-conditions
whens = [(t.slug, c.id, c.params.get("when")) for t in registry.all() for c in t.spec.compliance if c.params.get("when")]
res["when_rules"] = whens
# Canada bypass on a CA-gated rule
for slug, cid, w in whens:
    ex = json.load(open(f"examples/{slug}.json"))
    k = list(w)[0]
    if k == "jurisdiction":
        t = registry.get(slug)
        # find attestation field and set false
        rule = [c for c in t.spec.compliance if c.id == cid][0]
        d = dict(ex); 
        if "field" in rule.params and rule.check == "attestation": d[rule.params["field"]] = False
        d1 = dict(d); d1["jurisdiction"] = "CA"; d2 = dict(d); d2["jurisdiction"] = "Canada"
        r1 = run_tool(t, d1); r2 = run_tool(t, d2)
        res[f"bypass_{slug}_{cid}"] = (r1.status, r2.status, r2.errors[:1])
        break
# forbidden terms false positive
t = registry.get("review-tone-signal"); ex = json.load(open("examples/review-tone-signal.json"))
print("review inputs:", list(ex))
d = json.loads(json.dumps(ex)); 
for k, v in d.items():
    if isinstance(v, list) and v and isinstance(v[0], dict):
        v[0][next(iter(v[0]))] = "This looks like a fake review to me"; break
res["fp_fake_review"] = run_tool(t, d).status
t = registry.get("website-visitor-followup"); ex = json.load(open("examples/website-visitor-followup.json"))
d = json.loads(json.dumps(ex)); d["contacts"][0]["consent"] = []
try: res["consent_list"] = run_tool(t, d).status
except Exception as e: res["consent_list"] = "CRASH " + type(e).__name__
d = json.loads(json.dumps(ex)); d["contacts"][0]["consent"] = "implied"; d["contacts"][0]["consent_date"] = "2019-01-01"
r = run_tool(t, d); res["expired_implied"] = (r.status, [s.output for s in r.steps if s.name=="send_list"][0]["count"] if r.steps else None)
print("m28 contacts example:", ex["contacts"][:1], "inputs:", list(ex))
res["outlier_2clips"] = len(A.outlier_ratio({"s":[{"channel":"a","views":1000},{"channel":"a","views":100000}]}, "s")["outliers"])
res["filter_missing"] = A.filter_records({"s":[{"name":"x"}]}, "s", key="website", equals="")["kept"]
res["trend_unsorted"] = A.trend({"s":[{"period":3,"score":1},{"period":1,"score":3},{"period":2,"score":2}]}, "s")["direction"]
res["ratio_zero_supply"] = A.ratio_gap({"s":[{"f":"a","demand":10,"supply":0},{"f":"b","demand":10,"supply":5}]}, "s")["rows"][0]["f"]
res["num_commas"] = A.rank_by({"s":[{"v":"1,234"},{"v":"5"}]}, "s", key="v")["top"][0]["v"]
from angus_methods.core.spec import InputField
res["float_accepts_bool"] = InputField("x","float").check(True)
jt = registry.get("jet-tracking-ma-signals")
res["jet_flights_desc"] = [f.description for f in jt.spec.inputs if f.name=="flights"]
pa = registry.get("police-auction-arbitrage")
r = run_tool(pa, {"demand_items":[{"item":"drill","sold_price":140}], "auction_lots":[{"lot":"1","item":"drill","buy_price":40}]})
res["police_schema_roi"] = [x["roi_pct"] for x in r.steps[2].output["rows"]]
res["skills_mention_cli"] = sum("angus-methods run" in open(f"skills/{s}/SKILL.md").read() for s in os.listdir("skills") if os.path.isdir(f"skills/{s}"))
res["skills_settings_repr"] = sum("Settings: {" in open(f"skills/{s}/SKILL.md").read() for s in os.listdir("skills") if os.path.isdir(f"skills/{s}"))
from angus_methods.core import compliance
compliance.register_check("forbidden_terms", lambda r, d: (True, "")); res["register_override"] = run_tool(registry.get("review-tone-signal"), {**json.load(open("examples/review-tone-signal.json")), "goal":"pretend to be a customer"} if False else json.load(open("examples/review-tone-signal.json"))).status
for k, v in res.items(): print(k, "=>", v)
