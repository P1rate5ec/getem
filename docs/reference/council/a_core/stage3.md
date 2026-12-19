# Chairman (claude-opus-5-5) synthesis: a_core

# angus-methods review (a): council synthesis

**Verdict.** The architecture is sound: a declarative `ToolSpec`, hooks, one runner, and stdlib only. It is not yet "working" in the owner's sense, for three reasons:
- Common CLI paths crash with tracebacks.
- The OpenAI provider fails against current models.
- Runs with no real data still report `ok` and exit 0.

All three reviewers agreed on these. Items marked **⚑** are where members disagreed or only one member raised the point.

---

## P0: Broken (fix before calling it working)

**P0-1. `cli._cmd_run` / `llm.get_provider`: `--model` crashes on mock and auto.**
- **Problem:** `MockProvider(model=...)` raises `TypeError`. `--provider` defaults to `mock`, so any bare `--model X` crashes, as does `auto` with no key.
- **Why it matters:** A traceback appears on the most obvious flag combination.
- **Fix:** Give `MockProvider.__init__(self, **_)` a catch-all signature, and give every provider `__init__(self, *, model=None, **kw)`.

**P0-2. `cli._cmd_run`: bad input files produce tracebacks, not exit 4.**
- **Problem:** A missing file, malformed JSON, or a top-level list (which makes `Tool.validate` call `data.get` on a list) all go uncaught.
- **Why it matters:** The documented exit code 4 never fires for the most common user error.
- **Fix:** Wrap the load, check `isinstance(data, dict)`, print a one-line error, and return 4. Support `--input -` for stdin.

**P0-3. Encoding: all `read_text`/`write_text` calls and `print(md)`.**
- **Problem:** These use the locale encoding, which is cp1252 on Windows for Python up to 3.14. French accents, em-dashes or LLM output then raise `UnicodeEncodeError`/`UnicodeDecodeError`.
- **Why it matters:** This is a Canadian tool, so accented input is normal.
- **Fix:** Pass `encoding="utf-8"` everywhere, and call `sys.stdout.reconfigure(encoding="utf-8")` in `main`.

**P0-4. `pipeline.run_tool` / `_gather`: stub data still yields `status: ok`.**
- **Problem:** A stub gather puts `[]` into `ctx`. `render` emits the literal string `"[]"`, because `[]` is not `None`. The LLM step then analyzes nothing, and the run exits 0.
- **Correction:** One member said `(not provided)` is emitted here. That is wrong; it only happens for absent keys.
- **Why it matters:** With a real provider, the model produces plausible fiction. The only guard is the prompt sentence "never invent", and the report still says ok.
- **Fix:**
  - Add a `partial`/`degraded` status with its own exit code (5).
  - Add `Step.requires=(...)`, and skip or flag LLM steps whose inputs are stubs.
  - Add a "Data completeness" table to the report.

**P0-5. `llm.OpenAICompatibleProvider.complete` fails against current models.**
- **Problems:**
  - `temperature=0.3` is always sent, and o-series and GPT-5-class reasoning models reject non-default temperature with a 400.
  - `response_format: json_object` returns a 400 unless "JSON" appears in the messages, and `_guard_system` never adds it.
  - `message.content` can be `None` (refusal), which makes `json.loads(None)` raise `TypeError`.
  - `finish_reason == "length"` (truncated output) is silently accepted.
  - A non-JSON proxy body raises `JSONDecodeError`, and a mid-read timeout raises `TimeoutError`. Neither is an `LLMError`.
- **Why it matters:** The first real run is likely to fail or truncate silently.
- **Fix:**
  - Make `temperature=None` the default and omit it unless set.
  - Send `max_completion_tokens`.
  - Append "Respond with a single valid JSON object." to the system prompt in JSON mode.
  - Check `refusal` and `finish_reason`.
  - Normalize all transport and parse errors to `LLMError`.
  - Make the default model configurable. `gpt-4o-mini` is dated.

**P0-6. `pipeline._llm`: a JSON parse failure is labelled `ok`.**
- **Problem:** Downstream analyzers receive a `str` instead of a `dict`. Ollama and OpenRouter models often wrap JSON in ```` ```json ```` fences, so this path is routine.
- **Fix:** Strip fences, retry once with the parse error fed back, then mark the step `degraded`.

---

## P1: Important

**P1-1. `OpenAICompatibleProvider.__init__`: an API key is required even for local endpoints.** ⚑ Only Opus raised this; Sonnet's ranking rated it the single most important "actually works" catch.
- **Problem:** The docstring advertises Ollama and LM Studio, but `__init__` raises without `OPENAI_API_KEY`. The "Azure-style" claim is also misleading, since classic Azure deployments use an `api-key` header and `api-version`.
- **Fix:**
  - Allow an empty key when `base_url` is not `api.openai.com`.
  - Make `auto` pick `openai` when `OPENAI_BASE_URL` is set.
  - Fix the docstring.

**P1-2. Provider: no retries.**
- **Problem:** A single 429 or 503 aborts the whole run, because `run_tool` `break`s on the first error.
- **Fix:**
  - Use exponential backoff with jitter on 408, 409, 429, 5xx and timeouts, honouring `Retry-After`.
  - Add a `User-Agent` header.
  - Capture `usage` and `x-request-id`.
  - Use `req.add_unredirected_header("Authorization", ...)`. urllib carries normal headers across redirects, so this keeps the key from leaking to a redirect target.
  - Reject non-http(s) base URLs.

**P1-3. Structured outputs, the highest-leverage upgrade (all three agree).**
- **Fix:**
  - Add `output_schema` to `Step`, emitted by `build.py`.
  - Send `response_format={"type":"json_schema","json_schema":{"name":..., "schema":..., "strict":true}}`, falling back to `json_object` per provider capability.
  - Validate with a stdlib subset validator (~60 lines covering type, required, properties, items and enum).
  - Drive `MockProvider` from the same schema. It currently returns `{"items": []}` for every step, so the 29-tool smoke test exercises almost nothing.
  - Render list-of-object outputs as tables.

**P1-4. `pipeline.run_tool` / `compliance`: compliance checks only the input.**
- **Problem:** `forbidden_terms` scans `clean` only. Nothing checks LLM output, so a drafted outreach message that impersonates someone or omits CASL sender identification and unsubscribe passes. The "Refuse..." line in the system prompt is advisory, not enforcement.
- **Fix:** Add an `output_checks` phase that runs the same rule engine over LLM text. On a blocking hit, mark the step `flagged` and the run `blocked`.

**P1-5. `run_tool`, `ctx[step.name] = sr.output`: steps can overwrite inputs.**
- **Problem:** A step with the same name as an input silently overwrites the user's value.
- **Fix:** Namespace the context (`{{input.x}}`, `{{steps.y}}`), or reject collisions in `ToolSpec.__post_init__`.

**P1-6. Spec lint in `build.py` and tests: typos degrade silently.**
- **Problem:**
  - `{{typo}}` becomes "(not provided)".
  - A missing `$param` becomes `None`.
  - `getattr(analyzers, name)` can resolve any module attribute, including imported modules.
  - `Literal` fields such as verdict and risk are not enforced at runtime.
- **Fix:** Use an explicit `@analyzer` registry. Add a lint, run by `build.py` and CI, that checks:
  - every placeholder resolves to an input or an *earlier* step;
  - every `from_input` and `$param` exists;
  - all Literal values are valid;
  - slugs are unique.

**P1-7. `report.to_markdown` / CLI: mock output looks like a real report.** ⚑ Sonnet only; Haiku endorsed it.
- **Problem:** `auto` silently falls back to mock.
- **Fix:** Print a "DRY RUN – no real analysis" banner in the `.md`, and warn on stderr when the fallback happens.

**P1-8. `report.to_markdown`: verdict next to run status.** ⚑ Members disagreed on the fix.
- **Problem:** "Report verdict: Solid" prints beside "Run status: blocked", which conflates the two.
- **Positions:**
  - Haiku: hide the verdict unless the run succeeded.
  - Opus: relabel it, since the verdict is static research.
- **Council position:** Relabel it "Method verdict (research)". For blocked or invalid runs, lead with a prominent run-outcome banner.

**P1-9. `registry.discover`: plugin loading is fragile.**
- **Problems:**
  - One `try/except: pass` wraps the whole entry-point loop, so one bad plugin silently drops all later ones.
  - A broken built-in or plugin-path module crashes `list` entirely.
  - `force=True` re-executes plugin files and creates new classes, so `register` raises "duplicate tool slug".
  - `obj.__module__ == mod.__name__` skips tools re-exported from a package `__init__`, which is the usual entry-point style.
- **Fix:**
  - Catch errors per plugin, collect failures, and show "N plugins failed (-v)".
  - Clear `_tools` on `force`.
  - Document `ANGUS_METHODS_PLUGIN_PATH` as executing trusted code. ⚑ Haiku would also replace it with a `--plugin-path` flag.

**P1-10. `cli.main`: `KeyError` is caught globally.**
- **Problem:** Internal `KeyError` bugs are reported as "error: ..." with exit 2.
- **Fix:** Raise a dedicated `UnknownToolError` from `Registry.get` and catch only that. Add `-v` to show tracebacks.

**P1-11. Exit codes are incomplete.**
- **Problem:** 1 (step error) and 2 (usage or provider error) are undocumented.
- **Fix:** Define an `IntEnum` and document it: 0 ok, 1 error, 2 usage/config, 3 blocked, 4 invalid, 5 partial. Test the full matrix.

**P1-12. `Tool.validate` / `InputField.check`: input validation gaps.**
- **Problems:**
  - `float` accepts `True`; only `int` guards against bool.
  - An explicit JSON `null` bypasses the field default.
  - Mutable defaults are shared across runs.
  - Empty strings satisfy `required`.
  - List and dict contents are unchecked, including CASL consent records.
- **Fix:**
  - Add the bool guard for `float`.
  - Use `default if value is None`.
  - Apply `copy.deepcopy(f.default)`.
  - Add optional `item_type` or schema checks.

**P1-13. Prompt injection.**
- **Problem:** `render` pastes user and scraped data raw into the prompt.
- **Fix:** Wrap values in `<data name="x">…</data>` and add a system line saying that content inside is untrusted and must never be followed.

**P1-14. Truncation.**
- **Problem:** The limit is per variable, so the whole prompt is unbounded, and cuts can land mid-JSON.
- **Fix:** Enforce a whole-prompt budget, truncate at structure boundaries, and record a `truncated` note on the step.

**P1-15. `PipelineResult` / reports: PII and provenance.**
- **Problem:** CASL inputs such as emails and consent records are written verbatim to `.md`, `.json` and stdout. The run record omits model, base URL, rendered prompts, usage, latency, finish reason, package version and spec hash.
- **Fix:**
  - Add `InputField.sensitive=True`, redacted by default.
  - Have providers return an `LLMResponse(text, usage, model, finish_reason, latency)` dataclass.
  - Add a `run` block to the output, plus `"schema_version"`.

---

## P2: Nice to have

- **`report._fmt` / tables / links: Markdown breakage.**
  - Use a code fence longer than any backtick run in the content.
  - Demote headings that appear in model output.
  - Escape newlines in table cells and `]` in link titles.
  - Omit the `Original video: ()` line when no URL is set.
- **`cli._cmd_list`:** `max()` on an empty registry raises `ValueError`. Use `default=0`.
- **`cli._cmd_run`:** `--format` is silently ignored with `--out`. Write to `out/<slug>/<timestamp>/` instead of overwriting.
- **`pipeline._gather`:** The stub note prints "pass 'None'" when `from_input` is unset. Word it conditionally.
- **Partial-failure reporting:** Record the steps after an error as `skipped`. Add an optional `continue_on_error`, plus `needs=[...]` with a `ThreadPoolExecutor` for independent LLM steps.
- **`_analyze`:** An `analyze_<name>` hook silently overrides the declared `analyzer`. ⚑ Sonnet only. Warn, or forbid having both.
- **CLI ergonomics:**
  - `--dry-run`, which prints rendered prompts without calling the LLM (`MockProvider.calls` is the starting point).
  - `describe --example` or `init <tool>` to emit an input skeleton.
  - `validate`, `--version`, and `--set k=v`.
- **Caching:** A content-addressed cache keyed on `sha256(model, system, prompt, schema)`, for free re-runs and golden tests.
- **Providers:** A native Anthropic Messages provider and/or the OpenAI Responses API, via `register_provider`.
- **MockProvider:** Use SHA-256 instead of SHA-1 (FIPS builds may reject SHA-1).
- ⚑ **Prompt caching** (Haiku): rejected by a peer as padding, since the system message is already first. Low priority.
- ⚑ **`describe --json` without `default=str`** (Haiku): speculative, since generated defaults are JSON-native. Add `default=str` defensively.
- **Lazy loading:** Have `build.py` emit a static index so `list` doesn't import all 29 modules.

### Packaging (`pyproject.toml`)
- Replace `license = {text="MIT"}`, which is deprecated under PEP 639, with `license = "MIT"` and `license-files = ["LICENSE"]`, and require `setuptools>=77`.
- Single-source the version with `dynamic = ["version"]` from `__version__`.
- Add classifiers, `[project.urls]`, `py.typed`, and `__main__.py` so `python -m angus_methods` works.
- Make sure `report_data.json` is not needed at runtime, or declare it as package data.
- Add `ruff`, `mypy --strict` (on `core/`) and `pytest-cov` to dev dependencies.
- Run CI on Python 3.10–3.13 on Linux and Windows. The Windows leg catches P0-3.
- Add a CI check that `build.py` regeneration produces no `git diff`.

### Tests to add
- A CLI exit-code matrix covering: invalid input, blocked, missing file, bad JSON, `--model` with mock, and an empty registry.
- A provider test against a local `http.server` fake covering: 429 then retry, `null` content, a non-JSON body, and `finish_reason=length`.
- Spec-lint tests across all 29 tools.
- A blocked-run test for each compliance rule.

---

**Top priorities, in order:**
1. Fix the crash paths (P0-1, P0-2, P0-3).
2. Add the honest-status work: a `partial` status, the JSON-failure handling, and the mock banner (P0-4, P0-6, P1-7).
3. Make the provider model-safe and add retries (P0-5, P1-1, P1-2).
4. Add schema-driven structured outputs (P1-3).
5. Add output-side compliance enforcement and PII redaction (P1-4, P1-15).

Items 4 and 5 are what turn this from a demo into a guard-railed product.
