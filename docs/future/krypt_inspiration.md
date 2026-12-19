> **PHASE 2 REFERENCE ONLY.** This document describes the krypt.cc UI style and Krypt app ideas for a later phase. Do not implement anything from it in Phase 1 beyond keeping the frontend separable.

# krypt.cc: what it is, and what getem can borrow to become a multifaceted app

Prepared Fri Dec 18, 2026 (America/Toronto). Research only. No paid API was used, and no code was copied.
Repo status at the time of writing: \`DreadpiratePickles/getem\` is public and holds only a README, so nothing has been built there yet.

## 1. What krypt.cc is

**krypt.cc is Krypt, run by Mimosa Solutions.** It is one website holding several products side by side:
- **Bio pages** (\`krypt.cc/you\`), which are premium link-in-bio profiles, plus an \`/explore\` gallery.
- **A catalog of about 20 free desktop tools** at \`/tools\`, filterable by category (All / Donor / Trading / Utility). Each card shows the category, name, one-line pitch, download and view counts, and a "Source" badge when the code is public.
- **Krypt Pay**, a crypto storefront for selling Discord roles, downloads and memberships. It has developer docs with idempotency keys, signed webhooks and scoped API keys.
- **Krypt Code**, a paid coding agent for the terminal ($20, $100 or $200 a month).
- **Krypt Agent** (\`/agent\`, "coming soon"), a free open-source agent harness with a context engine and plug-in tools.
- A blog of setup guides and "best X" comparison posts, plus a Discord for support.

The site itself is a Next.js app, which you can tell from the \`/_next/static\` assets. It uses a "liquid-glass" visual style.

### Pages checked
| URL | What it showed |
|---|---|
| https://krypt.cc/ | The landing page with four product sections: Bio, Tools, Pay, Code |
| https://krypt.cc/tools | The catalog of 20 tools with category filters, counts and Source badges |
| https://krypt.cc/tools/radar | **Krypt Radar is a spatial audio visualizer for deaf gamers.** It has nothing to do with business or opportunity radars. |
| https://krypt.cc/tools/marketo | Krypt Marketo, "a desktop hub" for reels and social accounts. "The AI drives it; the UI is for watching, approving and grabbing files." It has an MCP server, a built-in chat (xAI, OpenAI, OpenRouter, Ollama, any OpenAI-compatible URL) and an approval step for posts and messages. |
| https://krypt.cc/tools/trader | Krypt Trader V6.5, a Kalshi trading bot (source on GitHub) |
| https://krypt.cc/tools/polybot | Krypt PolyBot V3.5, a Polymarket bot (source on GitHub) |
| https://krypt.cc/bot | Krypto Bot, a memecoin trading terminal |
| https://krypt.cc/mirror | Krypto Mirror, a copy-trading bot |
| https://krypt.cc/tools/studio, /editor, /cord, /ghost, /larp | The other tools |
| https://krypt.cc/agent | Krypt Agent, the open harness ("coming soon") |
| https://krypt.cc/pay/developers | Krypt Pay API docs |
| https://krypt.cc/code | Krypt Code plans |
| https://krypt.cc/blog and /blog/is-krypt-legit | Blog posts and the list of public source repos |
| https://krypt.cc/sitemap.xml, /robots.txt | The full page list. /dashboard, /admin and /purchases are behind login. |
| Web search for "krypt.cc" | Scam-checker pages (Scam Detector 86.6/100). Ownership is hidden behind a privacy WHOIS. |

### Public source code
Yes, some of it. I cloned these shallow and read the READMEs, folder layout and key module docs:

| Repo | Language / licence | Notes |
|---|---|---|
| https://github.com/kryptccgit/KryTrader | Python backend + Electron/React/TypeScript, MIT, 56 stars | The richest design. See section 2. |
| https://github.com/kryptccgit/KryPolybot | same stack, MIT | Same codebase family, with a command palette ("Search markets, or jump to a screen…") |
| https://github.com/kryptccgit/KryStudio | TypeScript + Rust engine, MIT | Beat studio with 101 MCP tools, \`get_playbook\`, \`review_song\`, and "one document, one way to change it" |
| https://github.com/kryptccgit/KryRadar | TypeScript/Electron, MIT | Audio visualizer, with an "Honest about the limits" section |
| https://github.com/kryptccgit/KryEditor | TypeScript/Electron, "NOASSERTION" licence | Video editor |

Posts also link https://github.com/scripflipped/Krypt-Cleaner, -Cursor and -Tweaker, but the scripflipped profile returns 404 through the API.
Marketo, Krypto Bot, Mirror, Cord, Ghost and Larp have no public source. A GitHub search for "krypt.cc" found no other related repos.
The clones are in \`/workspace/getem-research/src/\` for reference. They are MIT-licensed, but we should borrow ideas, not code, so getem stays clean and dependency-light.

## 2. How Krypt's open-source apps are built (the parts that matter)

All of them share one pattern. **One local engine sits behind several "surfaces"**: the desktop UI, an MCP server for the user's own AI client, an HTTP API with an OpenAPI spec, an in-app autopilot, and phone bots. Every surface calls the same backend functions, so "an agent's backtest is the Backtest page's backtest… Nothing here is a second implementation of anything." Studio puts it as "One document, one way to change it… The UI, MCP agents and the built-in chat all call the same validated commands."

**KryTrader's sidebar is grouped by who is driving:**
- **Agents:** AI Agents, Agent Hub
- **Manual:** Terminal, My Book
- **Automation:** Dashboard, Strategies, Positions, Signals, 15m Crypto, Perpetuals, Scripts, Backtest, History, Profiles
- **System:** Settings, API Keys, Logs, Privacy, Guide, About

That grouping is the clearest "multifaceted" idea to borrow: one app with different modes for a human, an agent and a scheduler, all over the same data.

Specific patterns:
1. **Three ways to connect an AI** on one "AI Agents" page: in-app Autopilot (your key or local Ollama/LM Studio, run on a timer within daily run, token and tool-call budgets, off by default); "your own MCP client" with a Copy-config button; and an HTTP API that is "off until its own switch is on".
2. **Named agents:** profiles with a name, emoji, colour, a written guide, their own rules and their own token. Results and spend are tracked per agent. An agent's rules "can only make it stricter than your global settings".
3. **Rails enforced in the backend, not the prompt:** read, dry-run and act are separate permissions. Actions that matter wait in an approval queue and expire. There is a kill switch. Paper and live books are kept apart. Every attempt is logged, refusals included.
4. **Loopback only, with a token**, plus Host/Origin checks against DNS rebinding from a browser page.
5. **Honest numbers:** "A number nobody could produce shows as a dash, not a 0". Missing data is shown as missing and left out of totals. The model is told which numbers are missing, in those words.
6. **Scoreboard with discipline:** forecasts are scored later against what happened, compared pairwise against the value at the moment they were made. There's no verdict before 30 settled cases, and a difference within two standard errors is called "no measurable difference".
7. **Provenance on screen:** "Every figure says where it came from." A weak match between sources "shows nothing rather than a fictional arbitrage".
8. **Connections/health panel:** one row per connection, each with a fix. Local checks are free and instant. Network checks "run ONLY when the user clicks Run checks".
9. **Studio's agent loop:** \`get_playbook\` hands the agent a recipe with a numbered build order, and \`review_song\` is a mandatory self-check that lists ranked issues, each with its fix, for at most two rounds. Every agent edit is one undo step, and "Revert all AI edits" removes them all.
10. **Privacy page** listing every outbound host with live call counts and a switch for each. No telemetry. Logs are scrubbed of secrets.
11. **Explainability:** a "Why not trading" panel says why an engine did *not* act.
12. **Command palette** to search entities or jump to a screen.

## 3. Caveats and things to avoid

- **Grey-hat or ToS-risky tools in the catalog:**
  - Krypt Cord is a Discord "selfbot" client. Its own page says "discord bans selfbots".
  - Krypt Ghost is an iPhone location spoofer.
  - Krypt Larp is "editable dashboard examples", meaning mock-ups of fake balances and stats. That is fine for fiction but risky if used to mislead.
  - Krypto Mirror copies other wallets' trades.
  - Krypt Marketo automates Instagram, X, TikTok and YouTube activity through a signed-in browser, which likely conflicts with those platforms' terms on automation.

  Borrow none of their behaviour. getem's existing anti-deception and CASL guardrails stay as they are.
- **Promotions:** the trading pages carry referral links and promote a $KRYPTO memecoin. Ignore that side.
- **Stack mismatch:** Krypt's apps are heavy desktop Electron apps with a Python sidecar and React. getem should stay Python with the standard library and a local web UI, so no Node build is needed. The patterns carry over without the stack.
- **Name confusion:** "Krypt Radar" is about audio. Don't use it as a design reference for the Roll-Up Radar.
- **Trust:** the owner is hidden behind a WHOIS privacy service. That doesn't affect borrowing design ideas.

## 4. What translates cleanly into getem

| Krypt pattern | getem equivalent |
|---|---|
| One engine, many surfaces (UI, MCP, HTTP, autopilot) | One \`getem.core\` pipeline used by the CLI, web UI, MCP server, HTTP/webhook API and scheduler |
| Sidebar grouped Agents / Manual / Automation / System | Facets grouped by who drives them: Watch (feeds), Work (methods), Agents, System |
| Catalog with category filters, counts and badges | **Method catalog** of 30 methods with category, verdict from the Angus report (solid / caveats / overhyped / risky), data sources used, and "needs LLM?" |
| Tool detail pages with About, guides and downloads | **Method page**: what it does, inputs, example, sources, compliance notes, skill link, Run button, recent runs |
| Paper vs Live | **Dry run vs Live data**: \`--dry-run\` uses fixtures and mock LLM. Runs that would contact people or send anything go to the approval queue. |
| Approval queue, expiring, re-checked on approve | **Approvals** for outreach drafts, exports containing personal data, and watcher alerts to outside channels |
| Named agents with narrow-only rules | **Agent profiles** (e.g. "Roll-up scout", read-only) with per-profile tokens and scopes |
| Scoreboard, paired, minimum sample, "no measurable difference" | **Method scoreboard**: did a flagged signal pan out? For roll-ups, was the domain followed by acquisitions or a Form D? Tracks hits per method over time and refuses a verdict on small samples. |
| Dash for missing values; "every figure says where it came from" | Keep v2's partial-result status (exit 5). Add a **source chip** on every field (source name, fetched-at, URL) |
| Connections panel, network checks only on click | **Doctor** page: connector status, Ollama reachable, optional extras installed (Scrapling, Docling, WhisperX, changedetection) |
| get_playbook + review self-check | **Playbooks** per method: a numbered recipe for agents plus a deterministic review step that lists issues with fixes |
| Privacy page listing outbound hosts | **Privacy** page: every host getem contacts (WhoisDS, RDAP, EDGAR, Cert Spotter, USAspending, OSM, Hacker News…) with counts and on/off switches |
| "Why not trading" | **"Why not flagged"**: per candidate, which filter or score factor kept it out |
| Command palette | Ctrl+K to jump to a method, entity, run or facet |
| Undo history per agent | Runs are immutable and append-only. Notes and tags can be edited, and edits are logged. |

## 5. getem as a multifaceted app: blueprint

**Idea:** getem is one local "opportunity radar" workbench. Several facets (modes) share **one data layer**: SQLite for signals, entities, runs, evidence, scores, watchers, approvals and agent tokens. Every facet, and every agent, goes through the **same pipeline**: validate → fail-closed compliance → gather → deterministic analysis and scoring → optional local-LLM step → output scan → store → report.

### Facets
1. **Radar / Signal Feed (Watch).** A live, filterable feed of signals from scheduled runs. The flagship is **Roll-Up Radar (#30)**: new .com domains, filtered to trade + group/partners/holdings/alliance/brands, enriched with RDAP, site liveness and Cert Spotter, and matched to SEC Form D. It shows a 1–10 score with its factors explained, and a week-over-week trade heatmap ("running sheet"). Other feeds: SBIR awards, government bids, dying-app signals, price changes. Views: feed, table, trade heatmap, "why not flagged".
2. **Method Workbench / Playbooks (Work).** The catalog of all 30 methods (29 Angus methods + pe-rollup-radar). Each method page has a generated input form from its schema, an example loader, a dry-run toggle, Run, and the report. Playbooks are the method skills shown as numbered steps. The LLM defaults to local Ollama and falls back to mock. Keyword filters and scoring are plain code, so radars work with no model at all.
3. **Intel Vault / Entity Dossiers.** One page per entity (company, domain, trade, local business, app, bid), linking every signal, run and piece of evidence that mentions it. Each field has a source chip and fetched-at time, and a timeline shows changes. Entities are linked across methods: a roll-up domain, its Form D filer, and the trade's week-over-week count.
4. **Automation & Watchers.** Schedules (\`getem watch\`, cron or systemd timer) for daily radars. Optional changedetection.io page watches. Alert rules (e.g. "score ≥ 7 in roofing") go to the local feed, a webhook, or email *to yourself*. The **Approvals** inbox holds anything outbound. There is a kill switch that pauses all watchers.
5. **Agents & API (Agents).** An MCP server over stdio (\`getem mcp\`) exposing tools such as \`list_methods\`, \`get_playbook\`, \`run_method\`, \`search_signals\`, \`get_entity\`, \`get_history\` and \`review_run\`. There is also an HTTP JSON API on 127.0.0.1 with a bearer token and Host/Origin checks, for n8n or Activepieces webhooks. Agent profiles get scopes: read, run (dry), and request-action, which only queues an approval. Every agent call is logged, refusals included.
6. **Scoreboard & History (Review).** Run history with status (ok / partial / blocked / invalid) and exports. Outcome tracking: mark signals as confirmed, false or pending, then compute hit rates per method with minimum-sample rules.
7. **Export Studio.** Reports in Markdown, JSON and CSV, dossier exports, and a weekly "radar digest". Optionally render reels or videos later with HyperFrames. No deception features.
8. **System.** Doctor/Connections, Privacy (outbound hosts), Settings (provider: Ollama / mock / optional cloud), Logs (scrubbed), and Skills browser.

### Architecture
\`\`\`
            CLI          Web UI (localhost)      MCP (stdio)      HTTP API / webhooks      Scheduler
             \                 |                      |                  |                   /
              +----------------+--------- getem.core service layer ------+------------------+
                               (one set of commands; every surface calls it)
                                   |
   validate -> compliance (fail-closed) -> gather (connectors) -> analyze/score (code)
            -> optional LLM (Ollama | mock | optional cloud) -> output scan -> store
                                   |
                 SQLite: signals, entities, evidence(+source, fetched_at), runs,
                         scores, outcomes, watchers, approvals, agent_profiles, audit_log
                                   |
        connectors: 13 from v2 + nrd_feed, rdap, edgar_form_d, cert_transparency,
                    scrapling_fetch*, docling_parse*, changedetection*, whisperx*   (*optional extras)
\`\`\`

### Repo layout (proposed)
\`\`\`
getem/
  getem/core/          pipeline, specs, registry, compliance, providers, scoring
  getem/connectors/    one module per source, with fixtures
  getem/methods/       30 method specs (+ analyzers)
  getem/store/         SQLite schema, migrations, queries (signals, entities, runs, approvals...)
  getem/service.py     the single command layer used by every surface
  getem/watch.py       scheduler + alert rules
  getem/approvals.py   queue, expiry, re-check on approve
  getem/agents.py      profiles, scopes, tokens, audit
  getem/mcp_server.py  stdio MCP
  getem/api.py         loopback HTTP JSON API + webhooks
  getem/web/           localhost UI: static HTML/JS + JSON endpoints (stdlib http.server)
  getem/export/        md/json/csv/digest
  getem/cli.py         list describe example run watch history approve serve mcp doctor
  skills/<slug>/SKILL.md   (30)
  examples/  tests/ (offline fixtures)  docs/  integrations/ (optional compose for changedetection.io, Activepieces/n8n)
\`\`\`

### Web UI pages (sidebar groups)
- **Watch:** Radar feed · Roll-Up Radar · Trade heatmap · Approvals
- **Work:** Method catalog · Method page/run · Runs & reports · Export
- **Intel:** Entities · Dossier · Search (Ctrl+K)
- **Automation:** Watchers · Schedules · Alert rules
- **Agents:** MCP/API setup (copy config) · Agent profiles · Agent activity log · Scoreboard
- **System:** Doctor · Privacy · Settings · Skills · Logs

### Build order
1. Port angus-methods-v2 core, the 29 methods and their skills. Rename the CLI to \`getem\`. Default provider: Ollama if reachable, else mock.
2. Add the store (SQLite) and \`service.py\` as the single command layer. Add #30 pe-rollup-radar with nrd_feed, rdap, edgar_form_d and cert_transparency, deterministic explained scoring, and week-over-week counts.
3. Add the web UI with the catalog, method run page, radar feed and history. Add Ctrl+K and source chips.
4. Add entities/dossiers, approvals, watchers, and the Doctor and Privacy pages.
5. Add the MCP server and loopback HTTP API with agent profiles and scopes. Add the scoreboard/outcomes.
6. Optional extras: Scrapling, Docling, changedetection.io, WhisperX, Activepieces/n8n examples.

### Guardrails carried over
- Fail-closed compliance (CASL/GDPR consent, anti-deception). The reel's "email shops asking who tried to buy them" is never automated: drafts only, behind approval and consent.
- Local-first, no telemetry. The UI and API listen on 127.0.0.1 only.
- Missing values show as "—" and are never guessed. Partial runs are labelled partial.
- No paid API required. Cloud providers stay optional and off by default.
