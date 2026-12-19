#!/usr/bin/env python3
"""Headless LLM Council (karpathy/llm-council 3-stage logic) on the Anthropic Messages API.

Usage: python council_anthropic.py <name> <prompt_file>
Writes <outdir>/<name>/{stage1.json,stage2.json,stage3.md,metadata.json,usage.json}.
Reuses parse_ranking_from_text / calculate_aggregate_rankings and the stage 2/3 prompts
from llm-council/backend/council.py. Key is read from ANTHROPIC_API_KEY, never printed.
"""
import json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "/workspace/llm-council")
import importlib.util
spec = importlib.util.spec_from_file_location("council_mod", "/workspace/llm-council/backend/council.py",
                                              submodule_search_locations=[])
# council.py imports .openrouter/.config (need dotenv/httpx); load only the pure functions by source.
src = open("/workspace/llm-council/backend/council.py").read()
ns = {}
exec(compile("\n".join(l for l in src.splitlines() if not l.startswith("from .")), "council.py", "exec"), ns)
parse_ranking_from_text = ns["parse_ranking_from_text"]
calculate_aggregate_rankings = ns["calculate_aggregate_rankings"]

COUNCIL_MODELS = os.environ.get("COUNCIL_MODELS", "claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5,claude-fable-5-2").split(",")
CHAIRMAN_MODEL = os.environ.get("CHAIRMAN_MODEL", "claude-opus-5-5")
OUT = "/workspace/angus-methods-council"
USAGE = []

def query_model(model, content, max_tokens=4000, system=None, retries=4):
    body = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]}
    if system:
        body["system"] = system
    for attempt in range(retries):
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
            headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                     "content-type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.load(r)
            u = d.get("usage", {})
            USAGE.append({"model": model, "in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0), "stop": d.get("stop_reason")})
            return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(2 ** attempt * 5); continue
            print(f"[{model}] HTTP {e.code}: {msg}", file=sys.stderr); return None
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(5); continue
            print(f"[{model}] {e}", file=sys.stderr); return None

def parallel(models, content, max_tokens):
    with ThreadPoolExecutor(len(models)) as ex:
        return dict(zip(models, ex.map(lambda m: query_model(m, content, max_tokens), models)))

def main(name, prompt_file):
    q = open(prompt_file).read()
    od = os.path.join(OUT, name); os.makedirs(od, exist_ok=True)
    t0 = time.time()
    s1 = [{"model": m, "response": r} for m, r in parallel(COUNCIL_MODELS, q, 20000).items() if r]
    json.dump(s1, open(f"{od}/stage1.json", "w"), indent=2)
    if len(s1) < 2:
        sys.exit(f"{name}: only {len(s1)} stage-1 answers; aborting")
    labels = [chr(65 + i) for i in range(len(s1))]
    label_to_model = {f"Response {l}": r["model"] for l, r in zip(labels, s1)}
    responses_text = "\n\n".join(f"Response {l}:\n{r['response']}" for l, r in zip(labels, s1))
    ranking_prompt = f"""You are evaluating different responses to the following question:

Question: {q}

Here are the responses from different models (anonymized):

{responses_text}

Your task:
1. First, evaluate each response individually. For each response, explain what it does well and what it does poorly. Call out any claim you believe is factually wrong about the code.
2. Then, at the very end of your response, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as follows:
- Start with the line "FINAL RANKING:" (all caps, with colon)
- Then list the responses from best to worst as a numbered list
- Each line should be: number, period, space, then ONLY the response label (e.g., "1. Response A")
- Do not add any other text or explanations in the ranking section

Now provide your evaluation and ranking:"""
    s2 = []
    for m, r in parallel(COUNCIL_MODELS, ranking_prompt, 12000).items():
        if r:
            s2.append({"model": m, "ranking": r, "parsed_ranking": parse_ranking_from_text(r)})
    json.dump(s2, open(f"{od}/stage2.json", "w"), indent=2)
    agg = calculate_aggregate_rankings(s2, label_to_model)
    stage1_text = "\n\n".join(f"Model: {r['model']}\nResponse: {r['response']}" for r in s1)
    stage2_text = "\n\n".join(f"Model: {r['model']}\nRanking: {r['ranking']}" for r in s2)
    chairman_prompt = f"""You are the Chairman of an LLM Council. Multiple AI models have provided responses to a user's question, and then ranked each other's responses.

Original Question: {q}

STAGE 1 - Individual Responses:
{stage1_text}

STAGE 2 - Peer Rankings:
{stage2_text}

Your task as Chairman is to synthesize all of this information into a single, comprehensive, accurate answer to the user's original question. Consider:
- The individual responses and their insights
- The peer rankings and what they reveal about response quality
- Any patterns of agreement or disagreement

Output a prioritized list (P0 = broken, P1 = important, P2 = nice to have). For each item give: the file/function, the problem, why it matters, and a concrete fix. Mark items where council members disagreed. Provide a clear, well-reasoned final answer that represents the council's collective wisdom:"""
    s3 = query_model(CHAIRMAN_MODEL, chairman_prompt, 24000) or "Error: Unable to generate final synthesis."
    open(f"{od}/stage3.md", "w").write(f"# Chairman ({CHAIRMAN_MODEL}) synthesis: {name}\n\n{s3}\n")
    json.dump({"label_to_model": label_to_model, "aggregate_rankings": agg, "council": COUNCIL_MODELS,
               "chairman": CHAIRMAN_MODEL, "seconds": round(time.time() - t0)}, open(f"{od}/metadata.json", "w"), indent=2)
    json.dump(USAGE, open(f"{od}/usage.json", "w"), indent=2)
    print(name, "stage1:", len(s1), "stage2:", len(s2), "agg:", agg, "tokens in/out:",
          sum(u["in"] for u in USAGE), sum(u["out"] for u in USAGE))

if __name__ == "__main__":
    if sys.argv[1] == "ping":
        for m in COUNCIL_MODELS:
            print(m, repr((query_model(m, "Reply with just: ok", 20) or "FAIL")[:40]))
    else:
        main(sys.argv[1], sys.argv[2])
