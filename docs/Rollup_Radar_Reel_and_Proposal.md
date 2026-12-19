# getem: reel research and product proposal

Prepared 2026-12-18 (America/Toronto). No paid APIs used.

## 1. The reel

- URL: https://www.instagram.com/reel/DhDdkdWy6JH/
- Creator: Angus the Nontechnical (angus.sewell), same creator as the 29-method report
- Posted: 2026-12-17 10:08 ET; 65 s; 4,131 likes, 1,651 comments at fetch time
- Downloaded with yt-dlp without a login; transcribed locally with faster-whisper small.en.

### Caption
> Imagine keeping a billion dollar deal secret and then buying the domain name
>
> Comment "RECON" and I'll send you the prompt that checks who's behind every new trade domain.
>
> And this really happens: three ex-private equity guys launched a garage door roll-up in 2024, did close to 30 acquisitions, and Oak Hill agreed to buy it for $800M+ in 2026.
>
> #ai #buildwithai #vibecoding

### Transcript (faster-whisper, local)
~~~
[   0.0-   3.3] You can predict the next gold rush before it even happens
[   3.3-   6.2] You don't need to be fucking Ashton Kutcher to get in on something way early
[   6.2-  11.0] You just need to know what private equity is about. To start buying up next and according to this dude who predicted an Amazon deal
[  11.0-  12.4] literal hours before it happened
[  12.4-  18.7] You can figure this out by vibe coding and apparently it all starts with website names if you have your AI pull every single new domain name
[  18.7-  24.0] from one of these feeds right here every single day and then have it flag everything that's a trade plus the word group or partners like
[  24.0-  28.3] Texas roofing group or something that's how this guy caught the Amazon deal and then using this prompt right-
[  28.3-  32.2] Here, which I'll send you if you comment the word recon it will look up who's behind each one per-
[  32.2-  33.7] And perchance did they recently tell the SEC-
[  33.7-  37.9] SEC to raise a bunch of money it turns out this is a weirdly common thing for people to do
[  37.9-  39.5] So if you wanted to get even crazier
[  39.5-  43.4] You'd have your AI email a whole bunch of shops that are in that trade and be like yo, dude
[  43.4-  48.4] How many people have recently tried to buy you and if you get a bunch of responses from that same trade being like actually yes
[  48.4-  52.0] Quite a few and you know, you might have a lead. So what do you even do with this information?
[  52.0-  54.6] Maybe build a software they'll need and sell it to the private equity guys
[  54.6-  56.9] Or maybe start one of those companies and make them by you or maybe start one of those companies and make them buy you
[  56.9-  59.3] Or fuck it build your own private equity company either way
[  59.3-  62.9] You got to follow your boy while you're at it because I'm going to keep posting every
~~~

### On-screen prompt ("ROLL-UP RADAR", partly hidden by the "Comment RECON" sticker)
1. Download the newly registered domains file (WhoisDS daily list) and load every name.
2. Keep any .com that is a local trade plus "group", "partners", "holdings", "alliance" or "brands" (roofing, garage, hvac, plumbing, pest, landscaping, fencing, pool, auto glass, dental, vet...). Drop parked spam and obvious one-shop names.
3. For each one: look up its RDAP registration date and registrar, check if the site is live, and search the web and LinkedIn for who's behind it (people with private equity or investment banking backgrounds count).
4. Search SEC EDGAR for any Form D filed in the last 12 months by a fund or LLC with that name or its initials (e.g. "GGG I LLC" for Guild Garage Group). Note the amount raised, the date, and the named people.
5. Give me a table: domain, trade, registered date, who's behind it, Form D (amount, date, link), and a 1-10 score for "private equity roll-up about to start" [rest hidden].
6. Keep a running sheet so I can see which trades keep showing up week over week.
"Never contact anyone yourself."

On screen: DomainInvesting.com article "Domain Name Registrations Reveal Amazon Acquisition" (Amazon registered NLX-related names: AmazonNLX.com, NLXAmazon.com, AmazonNLX.ai, GetNLX.com, NLXApp.com, NLXbyAmazon.com, NLXCloud.com); an email drafts screen (garage door shops: "Write one short email to a bunch of garage door shops asking how many people have tried to buy them lately"); a "Quick question: Yo dude, how many people have recently tried to buy you?"; Schryver & Co article on Oak Hill agreeing to acquire Guild Garage Group for $800M+ in 2026.

## 2. What the method is
Signal: PE "roll-up" buyers (firms buying many small local trade businesses) register brand domains before announcing. Pipeline: daily new-domain feed -> keyword filter (trade + group/partners/holdings/alliance/brands) -> RDAP registration data + site liveness + who is behind it -> SEC Form D funding filings -> scored table + week-over-week trade trend. Suggested uses: build software the roll-up needs, start a company in that trade to be acquired, or invest alongside. The "email shops asking who tried to buy you" escalation is cold outreach and, as phrased, is close to pretexting.

## 3. Feasibility checks run today (free, no login)
- WhoisDS free daily NRD list for 2026-12-17: downloaded, 70,000 domains (14,977 .com). Page says lists are free and reusable incl. commercial use "except where otherwise stated".
- Simple trade+suffix regex on that day: 2 candidates (fremontelectriciangroup.com, unitedcapital-window.com). Low volume is fine for a daily radar; filter needs tuning (suffix-only names like "xyzholdings.com" need the trade list to be broad).
- RDAP (rdap.verisign.com): 200; returns registration date and registrar (not registrant identity, which is redacted).
- SEC EDGAR full-text search (efts.sec.gov): found "GGG I LLC" Form D filed 2024-03-06. Caveat: SEC returned 403 "undeclared automated tool" when the User-Agent contained the word "contact" or "github"; a plain UA worked. The connector must send a UA that follows SEC's fair-access policy (name + real email) and avoid those words; needs retesting.
- Cert Spotter certificate-transparency API: 200 (free alternative/extra for new domains that got TLS certs).
- GitHub: DreadpiratePickles/getem does not exist (404). gh on the box is not logged in.

## 4. Existing work
- /workspace/angus-methods-v2: stdlib Python CLI (list/describe/example/run/doctor), ToolSpec pipeline (validate -> fail-closed compliance -> gather -> deterministic analyzers -> fenced LLM steps -> output scan/report), providers auto/anthropic/openai-compatible (Ollama)/mock, 13 free connectors, plugin registry, 29 tools, 29 skills, 122 tests.
- /workspace/yt-Vp_4em-d7SE/Repo_Feasibility_Report.md: 43 repos; 10 feasible now (Text-to-CAD, Scrapling, changedetection.io, Docling, WhisperX, Agent Reach, Impeccable, HyperFrames, Uptime Kuma, ActivityWatch).

## 5. Proposal (see executor report for the full version)

### getem = one "opportunity radar" workbench
Core loop for every method: **watch public signals -> filter -> enrich with free sources -> deterministic scoring -> local LLM summary -> compliance gate -> report / alert / history**.
The reel's Roll-Up Radar is the clearest example of that loop and becomes the flagship method (#30 pe-rollup-radar). The 29 Angus tools are "methods" (specs) on the same engine; the 43-repo list supplies optional engines/connectors plugged in behind the same interfaces.

Layers:
1. Core engine (from angus-methods-v2, renamed getem): specs, pipeline, compliance, LLM providers, report.
2. Connectors: existing 13 + new: nrd_feed (WhoisDS daily list), rdap_lookup, edgar_form_d (full-text search), cert_transparency (Cert Spotter), scrapling_fetch, changedetection_diff, docling_parse, whisperx_transcribe (optional extras).
3. Methods: 29 + pe-rollup-radar (+ later jet-tracking-ma-signals shares the "M&A signal" analyzers).
4. Store: SQLite history (daily candidates, scores, trade counts week over week) -> the reel's "running sheet".
5. Scheduler: 'getem watch' / cron for daily radars; changedetection.io optional for page watches.
6. Interfaces: CLI (getem list/run/watch/history/serve/doctor), local web UI (stdlib http.server, localhost only), JSON API for Activepieces/n8n webhooks, skills/ for agents.
7. LLM: default local Ollama (OpenAI-compatible); mock for tests; cloud keys optional, never required. Keyword filter + scoring are code, so the radar works with no LLM at all.
8. Compliance: keep fail-closed CASL/GDPR consent, deception blocks; new radar carries not-financial-advice attestation; the "email shops" step is NOT automated (pretext-style cold outreach) — drafts only, consent-gated.

Repo layout:
getem/
  getem/core/  getem/connectors/  getem/methods/  getem/analyzers/  getem/store.py  getem/watch.py  getem/web/  getem/cli.py
  skills/<slug>/SKILL.md   examples/   tests/   docs/ (sources: Angus report, 43-repo report, reel notes)   integrations/ (optional docker-compose for changedetection.io, Activepieces)

MVP (first build):
- Port v2 core + 29 methods + skills; rename CLI to getem; default provider = Ollama when reachable, else mock.
- Add method #30 pe-rollup-radar with nrd_feed, rdap_lookup, edgar_form_d connectors, deterministic 1-10 score with explained factors, SQLite history + week-over-week trade counts, CSV/MD/JSON output.
- Add scrapling_fetch and docling_parse only if they install cleanly as optional extras (pip extras, graceful fallback).
- Minimal local web UI: list methods, fill input form, view reports, radar history table.
- Tests offline with fixtures (saved NRD sample, RDAP/EDGAR fixtures).
Later: changedetection watcher, WhisperX, Impeccable site audit, HyperFrames output, Activepieces webhook.
Leave out: Text-to-CAD/InvenTree (hobby), Uptime Kuma/ActivityWatch (ops/personal), licence-trap or privacy-risk repos (Dify, Invoice Ninja, Typebot, Voice Studio, Traccar, Frigate), heavy media stacks (ComfyUI, OpenMontage, OpenShorts, Pipecat) unless a method needs them.

