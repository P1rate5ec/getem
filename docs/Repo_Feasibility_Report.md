# Repo Feasibility Report: "I investigated 43 open source Github repos that print $$$"

Prepared for Bobby (Canada, America/Toronto) on 2026-12-12. Video: https://www.youtube.com/watch?v=Vp_4em-d7SE by Corey Ganim.

## 0. How to read this

- **Verdicts** are for *you*, a technical, hands-on person who builds Python tooling, owns a Bambu Lab X1 and a PortaPack, and has the angus-methods app:
  - **Feasible now**: installable in about an hour with pip/npm/uv, no paid keys, and useful on its own.
  - **Feasible with effort**: works, but needs Docker/Postgres, a GPU, hardware, paid API keys or a long setup.
  - **Not worth it**: it runs, but poor fit, poor value, or a licensing/legal trap for what you would use it for.
  - **Not feasible**: can't realistically be done. (No repo needed this label for personal use; one business plan from the video is blocked, see Voice Studio.)
- Each repo also gets a **value to you** rating and an **"as a paid service"** flag, because the video is about selling these. "Caution" means a legal, licence or terms-of-service issue you must handle first. "Blocked" means don't do it as described.
- **What "Ran" means.** I used a sandboxed folder on the box (8 CPU cores, 15 GB RAM, no GPU, no Docker) under `/workspace/yt-Vp_4em-d7SE/sandbox/`. I installed or ran 11 repos for real and say exactly what happened. For the other 32 I could not run them (Docker, GPU, cameras or paid keys needed), so those sections rest on the repo's README/LICENSE, release data and the web sources I link. I did not use any paid model API and ran no sudo or untrusted install scripts.
- **Stats** come from the GitHub API on 2026-12-12 (dates are UTC dates). "Open issues+PRs" is GitHub's combined count. "Distinct authors in the last 100 commits" is a rough proxy for how many people maintain it, not a contributor count.
- Prices in the "claims" lines are the video's own numbers (from the auto-generated transcript, so a few may be mis-transcribed). Every CVE or incident I mention was found on the linked page; I did not verify each against NVD myself.
- I am not a lawyer. Canadian points below are pointers to official guidance, not legal advice.

## 1. The video in short

- **Title:** I investigated 43 open source Github repos that print $$$
- **Channel:** Corey Ganim · published 2026-12-10 · length 02:10:41 · 35,239 views · 951 likes · 26 comments (top comments are short and mostly praise or questions).
- **The pitch:** pick a free open-source GitHub repo, have Claude Code set it up and run it behind the scenes, then sell the *outcome* (for example "weekly competitor price report" or "after-hours AI receptionist") to a small business for a setup fee plus a monthly retainer. He uses a tool called Treg (treg.to) to find leads. The 43 repos are grouped in seven sections; each chapter gives the offer, the buyer, a price and a lead source. A free "playbook" (email signup) and his paid community are promoted in the description.
- **What the transcript and description do and don't give you:** the description lists all 43 GitHub links, so none had to be guessed. I could not verify his income claim ("over $100,000 this year") or any client results.
- **My overall read:** the repos are mostly real and active. The weak parts are (a) several repos are not as free as the video says (hosted prices quoted as "hosting costs", licences that restrict what he suggests, paid API keys), (b) many have had serious security bugs recently, and (c) he skips Canadian-relevant rules: CASL for email, PIPEDA for calls, cameras, GPS and monitoring staff. Several of the cold-outreach hooks he suggests (a free sample redone and emailed to a stranger, secret-shopper test enquiries) are exactly where CASL and site terms bite.

### Stars in the video vs now (spoken numbers; shows how fast these repos move)

| Repo | In the video | GitHub today |
|---|---|---|
| Dify | 156,000 | 162,921 |
| OpenSEO | "almost 19,000" | 30,458 |
| OpenShorts | "almost 5K" | 10,496 |
| Voice Studio | 92,500 | 126,460 |
| Security Audit Skill | 51,200 | 86,283 |
| Agent Reach | 105,000 | 119,867 |
| Postiz | "over 37,000" | 43,650 |
| Elmo | 615 | 857 |

Stars are a popularity signal, not a quality or safety signal. Several of these repos are under a year old with six-figure star counts, so judge them by the tests and issues below.

## 2. Ranked table (best fit for you first)

Count by verdict: Feasible now: 10 · Feasible with effort: 27 · Not worth it: 6 · Not feasible: 0.

| # | Repo | Verdict | Value to you | As a paid service | Effort | Tried on the box |
|---|---|---|---|---|---|---|
| 1 | [Text-to-CAD](#1-text-to-cad) | **Feasible now** | High | OK | 1 hour | Ran |
| 2 | [Scrapling](#2-scrapling) | **Feasible now** | High | Caution (site terms) | 1–2 hours | Ran |
| 3 | [changedetection.io](#3-changedetection-io) | **Feasible now** | High | OK | 30 minutes | Ran |
| 4 | [Docling](#4-docling) | **Feasible now** | High | OK | 30–60 minutes | Ran |
| 5 | [WhisperX](#5-whisperx) | **Feasible now** | High | Caution (PIPEDA) | 1–2 hours | Ran (transcribe; align blocked) |
| 6 | [Agent Reach](#6-agent-reach) | **Feasible now** | High | Caution (site terms) | 30–60 minutes | Ran |
| 7 | [Impeccable](#7-impeccable) | **Feasible now** | Medium | OK | 15–30 minutes | Ran |
| 8 | [HyperFrames](#8-hyperframes) | **Feasible now** | Medium | OK | 1–2 hours | Ran |
| 9 | [Uptime Kuma](#9-uptime-kuma) | **Feasible now** | Medium | OK | 30 minutes | Ran (booted) |
| 10 | [ActivityWatch](#10-activitywatch) | **Feasible now** | Medium | Caution (privacy) | 15 minutes | No (see section) |
| 11 | [Security Audit Skill](#11-security-audit-skill) | **Feasible with effort** | Medium-High | Caution (liability) | 1–2 hours per first audit | No (see section) |
| 12 | [Elmo](#12-elmo) | **Feasible with effort** | Medium | Caution (scraping terms) | 3–4 hours | No (see section) |
| 13 | [Firecrawl](#13-firecrawl) | **Feasible with effort** | Medium | OK | 30 minutes (cloud/local) to a day (self-host) | No (see section) |
| 14 | [Browser Use](#14-browser-use) | **Feasible with effort** | Medium | Caution (secret-shopper idea) | 2–4 hours | Installed only |
| 15 | [Open Notebook](#15-open-notebook) | **Feasible with effort** | Medium | OK | 2–3 hours | No (see section) |
| 16 | [InvenTree](#16-inventree) | **Feasible with effort** | Medium | OK | 2–3 hours | No (see section) |
| 17 | [Metabase](#17-metabase) | **Feasible with effort** | Medium | OK (not embedded) | 1 hour (Docker or JAR) | No (see section) |
| 18 | [Pipecat](#18-pipecat) | **Feasible with effort** | Medium | Caution (PIPEDA) | 1 day for a demo; weeks for production | Installed/import only |
| 19 | [OpenSEO](#19-openseo) | **Feasible with effort** | Medium | OK | 2–4 hours | No (see section) |
| 20 | [OpenMontage](#20-openmontage) | **Feasible with effort** | Medium | OK | 3–6 hours | No (see section) |
| 21 | [OpenShorts](#21-openshorts) | **Feasible with effort** | Medium | OK | 3–5 hours | No (see section) |
| 22 | [Activepieces](#22-activepieces) | **Feasible with effort** | Medium | OK | 2–4 hours | No (see section) |
| 23 | [Twenty](#23-twenty) | **Feasible with effort** | Medium | OK | 3–6 hours | No (see section) |
| 24 | [Listmonk](#24-listmonk) | **Feasible with effort** | Medium | Caution (CASL) | 2–3 hours + deliverability setup | No (see section) |
| 25 | [Paperless-ngx](#25-paperless-ngx) | **Feasible with effort** | Medium | OK | 2–3 hours | No (see section) |
| 26 | [ComfyUI](#26-comfyui) | **Feasible with effort** | Medium | OK | 1–2 hours to install; days to build good workflows | No (see section) |
| 27 | [Postiz](#27-postiz) | **Feasible with effort** | Low-Medium | OK | 3–5 hours (OAuth apps per social network) | No (see section) |
| 28 | [DeepTutor](#28-deeptutor) | **Feasible with effort** | Low-Medium | OK | 3–5 hours | No (see section) |
| 29 | [Voice Studio](#29-voice-studio) | **Feasible with effort** | Low | Blocked as described | 3–6 hours (GPU strongly preferred) | No (see section) |
| 30 | [Presenton](#30-presenton) | **Feasible with effort** | Low | OK | 2–3 hours | No (see section) |
| 31 | [Dify](#31-dify) | **Feasible with effort** | Low | Caution (licence) | Half a day | No (see section) |
| 32 | [Traccar](#32-traccar) | **Feasible with effort** | Low | Caution (privacy law) | 2–3 hours | No (see section) |
| 33 | [Frigate](#33-frigate) | **Feasible with effort** | Low | Caution (privacy law) | Half a day plus hardware | No (see section) |
| 34 | [Formbricks](#34-formbricks) | **Feasible with effort** | Low | OK | 2–3 hours | No (see section) |
| 35 | [Documenso](#35-documenso) | **Feasible with effort** | Low | OK | 2–3 hours | No (see section) |
| 36 | [Chatwoot](#36-chatwoot) | **Feasible with effort** | Low | OK | 3–4 hours | No (see section) |
| 37 | [Typebot](#37-typebot) | **Feasible with effort** | Low | Caution (licence) | 2–3 hours | No (see section) |
| 38 | [Dub](#38-dub) | **Not worth it** | Low | OK | Several hours | No (see section) |
| 39 | [Invoice Ninja](#39-invoice-ninja) | **Not worth it** | Low | Caution (licence) | 3 hours | No (see section) |
| 40 | [Knowledge Work Plugins](#40-knowledge-work-plugins) | **Not worth it** | Low | OK | 30 minutes | No (see section) |
| 41 | [Financial Services](#41-financial-services) | **Not worth it** | Low | OK | 1 hour to read | No (see section) |
| 42 | [OpenMausBot](#42-openmausbot) | **Not worth it** | Low | OK | 1–2 hours | No (see section) |
| 43 | [Frappe HR](#43-frappe-hr) | **Not worth it** | Low | OK | A day | No (see section) |

## 3. Cross-cutting findings

### 3.1 Licence traps (the video mostly skips these)

| Repo | What the LICENSE says (I read the file) | Why it matters for the video's model |
|---|---|---|
| Dify | Apache-2.0 plus: no multi-tenant service without written permission (one workspace = one tenant); don't remove the logo/copyright in the web console | One instance per client is fine; one shared instance for many clients is not |
| Invoice Ninja | Elastic License 2.0: no providing it as a hosted/managed service with substantial features; no tampering with licence-key features | Its own FAQ says hosting it for clients and billing them is allowed and reselling it as your own SaaS is not; get that in writing. White-label needs the paid licence ($40/year per the README) |
| Typebot | FSL-1.1: no "Competing Use"; internal use and professional services to a licensee are permitted | Selling a managed Typebot to a client is a gray area; confirm with the vendor |
| Voice Studio | AGPL code, but a hands-on report says the default voice model's weights are CC-BY-NC / commercial inference restricted | Paid dubbing built on non-commercial weights would breach that model's licence (verify for the version you use) |
| Metabase, Dub, Twenty, Formbricks | AGPL core with separate commercial licences for some directories/features | Fine to run internally or for a client; modifying and exposing it as a service triggers source-sharing; embedding/white-label needs a commercial licence |
| Chatwoot, Activepieces | MIT core with commercial `enterprise/` or `ee` directories | Community edition is fine; SSO, audit logs, embedding etc. are paid |
| Firecrawl, Postiz, Listmonk, Documenso, OpenMontage, Voice Studio | AGPL-3.0 | Internal use fine; hosted modified forks must share source |

### 3.2 Security: almost everything with a login page had recent serious bugs

The ones I would flag loudest, all from pages linked in the sections below: Metabase's unauthenticated SQL injection (CVSS 10, patched in 0.63.5), Postiz's three critical takeover bugs (fixed in 2.25.3), Dify Cloud's plugin incident on Dec 8–10 2026 and earlier cross-tenant bugs, Browser Use Cloud's Nov 26–27 incident, the Docling parser advisories, Presenton's auth gaps, DeepTutor's open CORS on its admin API, and an Agent Reach scan the maintainer calls false positives. Rule of thumb: never expose any of these to the internet without a reverse proxy and authentication, run the latest release, and keep each client on a separate instance with separate secrets.

**Supply-chain warning:** two of these repos had impersonation or disappearance events: a fake "OpenMontage/OpenMontage" clone shipped a Windows .exe ([issue #175](https://github.com/calesthio/OpenMontage/issues/175), June 2026), and the original VoiceStudio repo disappeared for a day on Dec 7 2026 and was restored on Dec 8 while a mirror was created. Install only from the exact URLs in the video description, never from a search result.

### 3.3 Canada

- **CASL (email/texts):** implied consent from an existing business relationship expires two years after a purchase/contract or six months after an inquiry; outside that you need express consent and proof of it ([CRTC guidance](https://crtc.gc.ca/eng/com500/guide.htm)). This hits the Listmonk win-back, the "redo your main image for free and email it" ComfyUI hook, the free competitor digest, and any cold outreach built on Treg leads.
- **Calls (WhisperX, Pipecat):** PIPEDA applies to recording customer calls whoever started the call, and the OPC's 2026 [news release](https://www.priv.gc.ca/en/opc-news/news-and-announcements/2026/nr-c_261008/) stresses voiceprints as sensitive biometric data and meaningful consent .
- **Cameras (Frigate):** the OPC's [guidelines for businesses](https://www.priv.gc.ca/en/privacy-topics/surveillance/video-surveillance-by-businesses/gl_vs_080306/) require notice before people enter, a reasonable purpose and retention/disposal procedures.
- **Staff tracking (Traccar, ActivityWatch):** see the OPC's [PIPEDA Case Summary #2009-011](https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2009/pipeda-2009-011/) on GPS in a company vehicle. Provincial rules (Ontario, Quebec) add more; I did not research them.
- **Fake reviews/testimonials (Formbricks, Postiz, "secret shopper"):** Canada's Competition Bureau treats fake or AI-generated reviews as deceptive marketing; I did not open a Bureau page myself, so treat this as a pointer, not a citation.

### 3.4 Where the video's numbers are off

- OpenSEO: the $10/month figure matches the hosted-version price I found; self-hosting still needs a paid DataForSEO key (or Treg account) for all SEO data.
- Security Audit Skill (Cloudflare): video says $20–60 of model spend per audit; Cloudflare's own figure, as I recorded it, is $15–$100.
- Voice Studio "cost $0": true for the software, not if the default model's licence forbids commercial use.
- Dify: the multi-tenant restriction means "one instance per client" is a licence requirement, not just a tip.
- "Free" repos often need a paid key to do anything useful: OpenSEO (DataForSEO), Elmo (Cloro + OpenRouter), Browser Use/Pipecat/Dify/OpenMontage (LLM or media providers).

## 4. Per-repo research

### 1. Text-to-CAD  —  Feasible now

**GitHub:** [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad) · ★ 28,602 · 2,731 forks · 51 open issues+PRs · licence: MIT · created 2026-04-22 · latest release: none published (tags/commits only) · last commit 2026-12-11 · 9 distinct authors in the last 100 commits (top: earthtojake, 86)

*Video chapter:* 1:34:48 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5688s)

- **What the video claims:** Custom CAD files on demand: $300 per part, fabrication at cost; 10 parts a month ≈ $3,000.
- **What it actually is:** A CLI (cad, from PyPI) and agent plugin for generating parts and assemblies as Python (build123d) scripts, with export to STEP, GLB, STL and 3MF, manufacturability checks (FDM printing, sheet metal, CNC), drawings, Blender renders and OrcaSlicer integration. MIT.
- **Requirements:** Python via uv; the first run builds a CAD kernel in a cache folder; no GPU needed for modelling.
- **What I tried on the box:** **Installed `cad` 0.11.25 from PyPI (not the README's curl-pipe-shell installer, which I did not run), started its server, ran a build123d script and exported `bracket.stl` (a 40×25×10 mm block with a hole; volume 9,717 mm³), then `cad stl dfm` returned an FDM printability report: 1 body, 0 mm² of overhangs over 45°, minimum wall 9.5 mm, support ≈ 0 mm³.** Gotchas: telemetry is on by default (I turned it off with `cad telemetry off`); my first script failed because I used an older build123d API (`part.export_stl`); the function form `export_stl(part, path)` works. I wrote the script by hand; the agent-driven prompt-to-part loop was not tested.
- **Known problems:** Young (Apr 2026), one main author (earthtojake, 86 of the last 100 commits), 51 open issues/PRs. [Waxell's skill review](https://waxell.ai/skills/earthtojake/text-to-cad/skills/cad) and the repo's own SECURITY.md are the places to check. Read the README's one-line curl-pipe-shell installer before running it.
- **Legal / security / Canada:** MIT. Parts you design are yours; check the licence of any third-party STEP files you import. If you sell parts, product-liability applies to load-bearing prints.
- **Alternatives (my own knowledge, not researched in depth):** Fusion 360/Onshape (manual), CadQuery/OpenSCAD scripts, other text-to-CAD cloud products.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 1 hour · cost: $0 (an agent subscription helps; the CLI itself is free) · as a paid service: OK
- **First steps:**
   1. `uv venv && uv pip install cad`, `cad telemetry off`, `cad server start`, then `cad run your_part.py`.
   2. Open the exported 3MF/STL in Bambu Studio and print a test part on the X1.
- **Where it plugs into angus-methods:** `interior-layout-planner` could emit simple floor-plan geometry; mostly a personal tool for you, not a pipeline stage.

---

### 2. Scrapling  —  Feasible now

**GitHub:** [D4Vinci/Scrapling](https://github.com/D4Vinci/Scrapling) · ★ 109,176 · 11,511 forks · 20 open issues+PRs · licence: BSD-3-Clause · created 2024-10-13 · latest release: v0.5.3 (2026-12-06) · last commit 2026-12-08 · 22 distinct authors in the last 100 commits (top: D4Vinci, 78)

*Video chapter:* 1:22 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=82s)

- **What the video claims:** A weekly competitor price-and-stock report for Shopify/DTC brands with 50–500 products: $500 setup + $300/month, ~$40/month cost (proxies + small server); 10 clients ≈ $5k setup + ~$3k/month. He says it gets past bot walls and survives site redesigns.
- **What it actually is:** A Python scraping framework: plain HTTP fetcher, stealth/dynamic browser fetchers, an HTML parser with "adaptive" selectors that try to re-find an element after the page layout changes, spiders for crawls, plus an MCP server and an AI extra. BSD-3-Clause.
- **Requirements:** Python ≥ 3.10. The README says `pip install scrapling` is the base; fetchers need `pip install "scrapling[fetchers]"`, and browser fetchers need `scrapling install` to download browsers.
- **What I tried on the box:** **Installed and ran on the box (Python 3.11 venv).** Gotcha: the plain `pip install scrapling` could not import `Fetcher` (missing `curl_cffi`); `scrapling[fetchers]` fixed it. A fetch of a local test page returned the price and stock text. The adaptive feature worked in a toy test: I saved a `#price` element, then changed its id, class and parent in a second HTML snippet, and `adaptive=True` still found the new price. I did not test the Cloudflare/stealth browser path (needs a browser download) or real retail sites.
- **Known problems:** Cloudflare/Turnstile bypass is not reliable: a [Quora discussion #189](https://github.com/D4Vinci/Scrapling/discussions/189) shows a managed Turnstile loop that timed out after 90 s even with residential proxies and cookies. The maintainer's own [issue tracker](https://github.com/D4Vinci/Scrapling/issues?q=is%3Aissue) and the repo's [security advisories page](https://github.com/D4Vinci/Scrapling/security/advisories) are the places to check before relying on it. WIRED reported that Cloudflare had already blocked earlier versions and was working on mitigations for the latest ([WIRED, Feb 25 2026](https://www.wired.com/story/openclaw-users-bypass-anti-bot-systems-cloudflare-scrapling/)).
- **Legal / security / Canada:** Same WIRED piece frames it as a tool "designed to bypass anti-bot systems" and reports downloads of 200,000+ at that time. Scraping public prices is one thing; deliberately defeating a site's anti-bot measures is what raises terms-of-service and possible legal risk. I am not a lawyer; for client work, scrape politely, prefer sites' APIs/feeds, and keep it to public price/stock data.
- **Alternatives (my own knowledge, not researched in depth):** Firecrawl (hosted API, or self-host), Crawl4AI, Scrapy, plain Playwright. A price-intelligence SaaS (e.g. Prisync-style tools) if the client just wants the report.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 1–2 hours · cost: $0 (proxies optional) · as a paid service: Caution (site terms)
- **First steps:**
   1. `uv venv && uv pip install "scrapling[fetchers]"`, then fetch one competitor product page and print price/stock.
   2. Wrap that as a connector for the app (see "Plug-in points").
- **Where it plugs into angus-methods:** Strong fit as a new connector in angus-methods (`@connector` registry) for `competitor-price-research`, `government-bid-arbitrage`, `police-auction-arbitrage`, `ram-resale-arbitrage` and `closed-business-lead-list`, which today only use `fetch_pages`-style plain fetching.

---

### 3. changedetection.io  —  Feasible now

**GitHub:** [dgtlmoon/changedetection.io](https://github.com/dgtlmoon/changedetection.io) · ★ 36,361 · 2,330 forks · 387 open issues+PRs · licence: Apache-2.0 · created 2021-01-27 · latest release: 0.71.3 (2026-12-11) · last commit 2026-12-12 · 10 distinct authors in the last 100 commits (top: dgtlmoon, 86)

*Video chapter:* 1:40:11 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=6011s)

- **What the video claims:** Bid radar: watch government/tender pages and alert on changes; $500 setup + $350/month, ~$10/month of LLM credits per client.
- **What it actually is:** Web page change monitor with visual selector, JSON/XPath filters, notifications, a REST API and optional LLM summarising. Apache-2.0, Python.
- **Requirements:** Python or Docker; Playwright for JavaScript-heavy pages.
- **What I tried on the box:** **Installed 0.71.3 in a venv, started it, created a watch through its REST API, changed the watched page and got a second snapshot flagged as changed (2 history entries).** Notes: it refused to watch my local test page until I set ALLOW_IANA_RESTRICTED_ADDRESSES=true, which shows it has built-in SSRF protection; the dev server listens on all interfaces by default, so firewall it.
- **Known problems:** A steady stream of CSRF/SSRF advisories ([CVE-2026-150446](https://securityonline.info/cve-watchtower/cve-2026-150446/), [SSRF CVE-2026-142280](https://securityonline.info/cve-watchtower/cve-2026-142280/), [VulnCheck advisories](https://www.vulncheck.com/advisories/changedetection-io-before-0.60.3-csrf-via-state-changing-get-endpoints)). 0.71.3 is the current release and the project is effectively one maintainer (dgtlmoon, 86 of the last 100 commits).
- **Legal / security / Canada:** Polling public pages gently is low-risk; respect robots/terms, don't hammer, and don't log into sites you have no rights to.
- **Alternatives (my own knowledge, not researched in depth):** Visualping, Distill, Huginn; a cron job with Scrapling.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 30 minutes · cost: $0 · as a paid service: OK
- **First steps:**
   1. `uv venv && uv pip install changedetection.io`, run it on localhost, add one tender page and one eBay/RAM listing.
   2. Hook notifications to email or Telegram.
- **Where it plugs into angus-methods:** `government-bid-arbitrage`, `police-auction-arbitrage`, `ram-resale-arbitrage`: run it as the always-on watcher and have angus-methods consume its history through the REST API (a `changedetection_diff` connector).

---

### 4. Docling  —  Feasible now

**GitHub:** [docling-project/docling](https://github.com/docling-project/docling) · ★ 71,890 · 5,602 forks · 1,259 open issues+PRs · licence: MIT · created 2024-07-09 · latest release: v2.158.0 (2026-12-10) · last commit 2026-12-12 · 55 distinct authors in the last 100 commits (top: dolfim-ibm, 15)

*Video chapter:* 49:12 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2952s)

- **What the video claims:** Invoice data entry: parse PDFs/scans and push into QuickBooks; $1,500 setup + $300/month for up to 300 documents, $1/document beyond.
- **What it actually is:** Document parser (IBM-originated, now docling-project) that turns PDFs, Office files, images and more into Markdown/JSON with layout and table recovery; runs locally. MIT.
- **Requirements:** Python ≥ 3.10; downloads layout/table models on first use; CPU works, GPU is faster.
- **What I tried on the box:** **Installed and converted a real PDF on the box:** docling in a Python 3.12 venv (CPU torch, 1.6 GB) converted the 9-page arXiv paper behind Docling itself to Markdown in 91.9 s on 8 CPU cores including first-run model download: 32,742 characters out. I did not measure table accuracy against ground truth.
- **Known problems:** Security advisories exist, e.g. [GHSA-r3xg-rg9j-67fv](https://github.com/docling-project/docling/security/advisories/GHSA-r3xg-rg9j-67fv) (unsafe archive extraction and XML parsing in one backend) and a reported RCE covered by [NHIMG](https://nhimg.org/articles/docling-rce-exposes-shadow-vulnerability-risk-in-ai-parsing-flows/); keep it patched and don't parse untrusted files with an old version. Invoice extraction accuracy on messy scans is the real risk; a human check step (as the video suggests) is sensible.
- **Legal / security / Canada:** MIT. Invoices hold supplier bank details and tax numbers: process locally and keep them out of third-party LLM calls where you can.
- **Alternatives (my own knowledge, not researched in depth):** Unstructured, Marker, MinerU, Azure/AWS Textract (paid), LlamaParse.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 30–60 minutes · cost: $0 · as a paid service: OK
- **First steps:**
   1. `uv pip install docling`, convert one PDF you own, then try an invoice.
   2. Add a validation step (totals add up, required fields present) before anything is posted to accounting software.
- **Where it plugs into angus-methods:** Ideal for `sbir-award-research`, `company-lingo-research` and `fact-mining-ad-copy` (long PDFs → clean text). Wrap as a `docling_parse` connector.

---

### 5. WhisperX  —  Feasible now

**GitHub:** [m-bain/whisperX](https://github.com/m-bain/whisperX) · ★ 26,729 · 2,751 forks · 236 open issues+PRs · licence: BSD-2-Clause · created 2022-12-09 · latest release: v3.8.6 (2026-05-25) · last commit 2026-11-21 · 26 distinct authors in the last 100 commits (top: Barabazs, 33)

*Video chapter:* 44:19 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2659s)

- **What the video claims:** Call scorecards: transcribe sales/support calls with speaker labels and score them; $500 setup + $500/month; ~$20/month GPU time; 8 clients ≈ $4k/month for 16 hours.
- **What it actually is:** Fast speech-to-text pipeline (faster-whisper backend) with word-level timestamps via forced alignment and optional speaker diarization via pyannote. BSD-2-Clause.
- **Requirements:** Python; GPU optional (README: large-v2 needs <8 GB GPU memory; CUDA toolkit 12.8 for GPU). Diarization needs a Hugging Face token and acceptance of the pyannote model terms.
- **What I tried on the box:** **Installed whisperx 3.8.6 with CPU torch (venv ≈ 2.6 GB) and transcribed the first 90 seconds of this very video with the small.en model (int8) on 8 CPU cores: 4 segments, about 13.6 s including model load.** The text was correct. The alignment step then failed because whisperx tried to download NLTK's punkt_tab data at run time and this box's network sandbox blocked it (an environment limit, but it shows a hidden runtime download). I did not test diarization (needs a Hugging Face token).
- **Known problems:** Diarization quality complaints are common ([issue #1208](https://www.gitmemories.com/m-bain/whisperX/issues/1208), [slow diarization #274](https://gitmemories.com/m-bain/whisperX/issues/274)); [Acta compares it with plain pyannote](https://acta.ai/blogs/whisperx-vs-pyannote-local-speaker-diarization). The latest release v3.8.6 is from 2026-05-25 while commits continue to 2026-11-21, so releases are infrequent.
- **Legal / security / Canada:** BSD-2. **Canada:** recording and transcribing customer calls is regulated by PIPEDA; the OPC updated its guidance on Oct 8 2026 and highlights voiceprints (which speaker identification can create) as sensitive biometric information that may need meaningful consent ([OPC news release](https://www.priv.gc.ca/en/opc-news/news-and-announcements/2026/nr-c_261008/)).
- **Alternatives (my own knowledge, not researched in depth):** OpenAI Whisper API, Deepgram, AssemblyAI (paid, with diarization built in); faster-whisper alone if you don't need diarization.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 1–2 hours · cost: $0 on CPU (slower) or GPU · as a paid service: Caution (PIPEDA)
- **First steps:**
   1. `uv pip install whisperx` (CPU torch wheels) and transcribe one of your own audio files with small.en.
   2. Add diarization only if you need it: create a Hugging Face token and accept the pyannote model terms.
- **Where it plugs into angus-methods:** Direct fit for `outlier-clip-analysis` and `content-format-arbitrage` (YouTube audio → word-timestamped transcript); wrap as a `whisperx_transcribe` connector.

---

### 6. Agent Reach  —  Feasible now

**GitHub:** [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) · ★ 119,867 · 10,862 forks · 221 open issues+PRs · licence: MIT · created 2026-02-24 · latest release: v1.6.2 (2026-12-12) · last commit 2026-12-12 · 18 distinct authors in the last 100 commits (top: Panniantong, 69)

*Video chapter:* 25:30 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1530s)

- **What the video claims:** An alert service that lets Claude read Reddit, X, YouTube, etc. ($500 setup + $400/month, about $10/month hosting).
- **What it actually is:** A Python CLI/skill layer ('internet access for AI agents') that reads and searches X, Reddit, YouTube, GitHub, Bilibili, Xiaohongshu, LinkedIn and plain web pages. Output is JSON. MIT.
- **Requirements:** Python ≥ 3.10; individual channels install their own tools (`agent-reach add <channel>`); some channels need your login.
- **What I tried on the box:** **Installed from the repo zip in a venv; `agent-reach doctor` works offline and lists 14 channels.** `agent-reach read https://news.ycombinator.com/` returned the front page via a public reader backend (Jina). `agent-reach read https://www.reddit.com/r/selfhosted/` returned JSON with `"ok": true` whose text was Reddit's "You've been blocked by network security" page — exactly the bug in [issue #964](https://github.com/Panniantong/Agent-Reach/issues/964). So Reddit is not reliable without a login.
- **Known problems:** Reading arbitrary URLs through a third-party reader means the URL leaves your machine. A scanner-generated [issue #802](https://github.com/Panniantong/Agent-Reach/issues/802) flagged "malware-class indicators"; the maintainer replied on Nov 8 2026 that all were false positives (blocklists, installer docs) and that browser-cookie reading existed only in the 1.5 module removed in 1.6. Third-party scores differ ([Oathe: CAUTION 78/100](https://oathe.ai/report/Panniantong/Agent-Reach)). I did not audit the code line by line.
- **Legal / security / Canada:** MIT. Reading X/Reddit/LinkedIn/Xiaohongshu through logged-in sessions can violate those platforms' terms of service and puts your personal account at risk of a ban; use public routes or official APIs for anything commercial.
- **Alternatives (my own knowledge, not researched in depth):** Official APIs (YouTube Data API, Reddit API), Firecrawl, `yt-dlp` for YouTube, your own connectors.
- **Verdict for Bobby:** **Feasible now** · value to you: High · effort: 30–60 minutes · cost: $0 (optional paid logins/proxies for some channels) · as a paid service: Caution (site terms)
- **First steps:**
   1. `uv venv && uv pip install https://github.com/Panniantong/Agent-Reach/archive/main.zip`; run `agent-reach doctor`, then `agent-reach read <url>` on a YouTube page.
   2. Use it only for public pages; keep personal logins out of it.
- **Where it plugs into angus-methods:** Good research feeder for `angry-crowd-market-research`, `company-lingo-research`, `review-tone-signal`; could be a connector that shells out to `agent-reach read`.

---

### 7. Impeccable  —  Feasible now

**GitHub:** [pbakaus/impeccable](https://github.com/pbakaus/impeccable) · ★ 125,797 · 7,663 forks · 114 open issues+PRs · licence: Apache-2.0 · created 2025-11-16 · latest release: engine-v0.1.46 (2026-12-12) · last commit 2026-12-12 · 3 distinct authors in the last 100 commits (top: pbakaus, 97)

*Video chapter:* 1:24:51 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5091s)

- **What the video claims:** Make a small business's website look like a $10,000 site: $1,500 one-time fee.
- **What it actually is:** A design skill pack for coding agents (critique, audit, polish commands) plus a rules-based "slop detector" CLI with 63 deterministic checks. Apache-2.0; started from Anthropic's frontend-design skill; mostly one author (97 of the last 100 commits).
- **Requirements:** Node (npx). The detector needs no LLM and no API key (README).
- **What I tried on the box:** **Ran `npx impeccable detect` on a deliberately bad HTML file: 8 findings in about a second** (low contrast on gradients, gray text on colour, overused font, flat type hierarchy, skipped heading level, AI-purple palette). No key, no account.
- **Known problems:** Third-party scans rate it low-risk ([Oathe: SAFE 88/100](https://oathe.ai/report/pbakaus/impeccable), [Waxell](https://waxell.ai/skills/pbakaus/impeccable/.cursor/skills/impeccable)). Rapid release cadence (engine v0.1.46) means behaviour changes. The detector flags known tells; it can't judge whether a design suits the brand.
- **Legal / security / Canada:** Apache-2.0. No special concerns; check client image/font licences on redesigns.
- **Alternatives (my own knowledge, not researched in depth):** Lighthouse and axe for accessibility; Tailwind UI/Figma kits; the Anthropic frontend-design skill it is based on.
- **Verdict for Bobby:** **Feasible now** · value to you: Medium · effort: 15–30 minutes · cost: $0 · as a paid service: OK
- **First steps:**
   1. `npx impeccable detect https://some-local-business-site.example` to see the audit on a real page.
   2. Use the output as evidence in an outreach note about a specific site.
- **Where it plugs into angus-methods:** A natural step in `local-business-site-outreach`: run the detector on a prospect's site and cite concrete findings.

---

### 8. HyperFrames  —  Feasible now

**GitHub:** [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) · ★ 99,167 · 9,516 forks · 274 open issues+PRs · licence: Apache-2.0 · created 2026-03-10 · latest release: v0.10.40 (2026-12-12) · last commit 2026-12-12 · 8 distinct authors in the last 100 commits (top: miguel-heygen, 82)

*Video chapter:* 1:14:19 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=4459s)

- **What the video claims:** Instagram reel templates for real-estate listings: $500 per template + $20 per listing.
- **What it actually is:** HeyGen's open-source framework that renders video from HTML/CSS/GSAP compositions with headless Chrome and FFmpeg; made for coding agents. Apache-2.0.
- **Requirements:** Node 22.19+ and FFmpeg (README).
- **What I tried on the box:** **Ran `npx hyperframes init` then `npm run render` on the box: a 10-second 1080p-template video rendered in 4.1 s of capture (11.8 s wall) with software GPU, no account and no key.** It was the blank starter template, so this only proves the pipeline works, not design quality.
- **Known problems:** A [Nov 2026 review (written by an AI persona)](https://heygalatea.com/reviews/hyperframes-review/) found telemetry on until you switch it off, noisy setup checks, and that the first render goes online for Chrome and fonts; it changes very fast (v0.9.6 was the ninth release in 24 hours). Past SSRF: [CVE-2026-130844](https://app.opencve.io/cve/CVE-2026-130844) (fixed before the current line).
- **Legal / security / Canada:** Apache-2.0. Listing videos use MLS photos/data: confirm licence to reuse. Music/fonts need licences.
- **Alternatives (my own knowledge, not researched in depth):** Remotion (React-based), Motion Canvas, ffmpeg scripts, Canva.
- **Verdict for Bobby:** **Feasible now** · value to you: Medium · effort: 1–2 hours · cost: $0 · as a paid service: OK
- **First steps:**
   1. `npx hyperframes init demo`, `npm run render`, then ask your coding agent to change the template.
   2. Turn telemetry off via the CLI's telemetry command.
- **Where it plugs into angus-methods:** `video-edit-taste-book` could output a HyperFrames composition; it fits your Python/Node comfort zone.

---

### 9. Uptime Kuma  —  Feasible now

**GitHub:** [louislam/uptime-kuma](https://github.com/louislam/uptime-kuma) · ★ 95,475 · 8,942 forks · 889 open issues+PRs · licence: MIT · created 2021-07-03 · latest release: 2.5.13 (2026-12-01) · last commit 2026-12-11 · 28 distinct authors in the last 100 commits (top: louislam, 39)

*Video chapter:* 1:42:37 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=6157s)

- **What the video claims:** 24/7 website, checkout form and booking-form monitoring with a monthly report: $99/month direct, or $300/month wholesale per agency for 50 sites.
- **What it actually is:** Self-hosted uptime and status-page monitor (HTTP, TCP, ping, DNS, Docker, push, keyword, JSON query). MIT; Node.js.
- **Requirements:** Docker (recommended) or Node; SQLite by default; port 3001.
- **What I tried on the box:** **Cloned, checked out the 2.5.13 release tag, ran `npm ci --omit dev` and `npm run download-dist`, started the server: it reached its first-run database setup wizard (HTTP 302 to setup) within about a minute.** Gotcha: the default branch is 3.0.0-beta.4 and needs Node ≥ 26.2 (it crashed on Node 24 with ERR_UNSUPPORTED_DIR_IMPORT); use the release tag, as the project's own `npm run setup` does. I did not create monitors.
- **Known problems:** Frequent security fixes ([2.5.9 RSS cache poisoning](https://sillectus.com/articles/uptime-kuma-2-5-9-rss-cache-poisoning-fix/), [CVE-2026-32230](https://www.sentinelone.com/vulnerability-database/cve-2026-32230/), [a local-file-inclusion bug](https://github.com/advisories/GHSA-2qgm-m29m-cj2h)). A monitor running on the same box as the site goes down with it: run it elsewhere.
- **Legal / security / Canada:** MIT. Monitoring a client's own site with permission is fine.
- **Alternatives (my own knowledge, not researched in depth):** UptimeRobot, Better Stack, Healthchecks.io, Gatus.
- **Verdict for Bobby:** **Feasible now** · value to you: Medium · effort: 30 minutes · cost: $0 · as a paid service: OK
- **First steps:**
   1. Run it on a small VPS or a Pi, add your own sites and a Telegram notifier.
- **Where it plugs into angus-methods:** Could watch your own deployed endpoints and any hosted version of angus-methods.

---

### 10. ActivityWatch  —  Feasible now

**GitHub:** [ActivityWatch/activitywatch](https://github.com/ActivityWatch/activitywatch) · ★ 20,046 · 1,347 forks · 144 open issues+PRs · licence: MPL-2.0 · created 2016-04-27 · latest release: v0.14.3 (2026-11-15) · last commit 2026-12-11 · 9 distinct authors in the last 100 commits (top: TimeToBuildBob, 46)

*Video chapter:* 1:45:38 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=6338s)

- **What the video claims:** A $999 "time leak" assessment: install it on a business's computers for a couple of weeks, then show where time goes.
- **What it actually is:** Open-source automated time tracker storing window titles, app usage and browser activity locally (watchers + local server). MPL-2.0; v0.14.3 (Nov 2026).
- **Requirements:** Desktop app for Windows/macOS/Linux; an Android app exists.
- **What I tried on the box:** Not run on the box (needs a desktop session).
- **Known problems:** [A user note](https://note.chiilabo.jp/2026-12/activitywatch-window-watcher-silent-stop-health-check-launchagent/) on window-title recording stopping silently, fixed with a health-check job. The docs describe a local-only privacy model ([privacy page](https://docs.activitywatch.net/en/latest/privacy.html)).
- **Legal / security / Canada:** For yourself: no issue and a good fit. For employees' computers: this is workplace monitoring. In Canada, the OPC's PIPEDA findings on employee GPS/MDT use say technology can be acceptable if collection is reasonable and tied to a legitimate purpose ([PIPEDA Case Summary #2009-011](https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2009/pipeda-2009-011/)); provincial laws add rules I have not checked. Get written employee notice and consent.
- **Alternatives (my own knowledge, not researched in depth):** RescueTime, Toggl Track, Timing (macOS), WakaTime for coding time.
- **Verdict for Bobby:** **Feasible now** · value to you: Medium · effort: 15 minutes · cost: $0 · as a paid service: Caution (privacy)
- **First steps:**
   1. Install it on your own machine for a week and look at the weekly report.
- **Where it plugs into angus-methods:** `business-blindspot-coach` could take an ActivityWatch export as input.

---

### 11. Security Audit Skill  —  Feasible with effort

**GitHub:** [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) · ★ 86,283 · 6,264 forks · 171 open issues+PRs · licence: MIT · created 2026-06-18 · latest release: none published (tags/commits only) · last commit 2026-12-09 · 4 distinct authors in the last 100 commits (top: literally-dan, 13)

*Video chapter:* 19:33 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1173s)

- **What the video claims:** Sell code security audits: $1,500 per audit + $300/month re-audit retainer; cost $20–60 in Claude usage per audit; 4 audits/month = $6,000.
- **What it actually is:** Cloudflare's open-source skill (really a "harness pretending to be a skill", in their words) that runs a structured multi-phase vulnerability hunt with sub-agents over a codebase. MIT.
- **Requirements:** A coding agent with sub-agents (Claude Code, Codex, OpenCode, or Pi), Node 18+, git (README).
- **What I tried on the box:** Not run: needs a paid frontier model; I was told not to use paid model APIs.
- **Known problems:** Cloudflare's [Dec 9 2026 post](https://blog.cloudflare.com/new-security-audit-skill/) says a full audit of a typical service costs roughly $15–$100 in model spend, and that this is a rebuilt version of the June release; independent write-ups discuss its limits ([Sanfy Tech](https://www.sanfytech.com/en/blog/cloudflare-security-audit-skill-ai-code-audit), [ProvenLabs vs a $5K pentest](https://provenlabs.ai/journal/cloudflare-security-audit-skill)). Treat its findings as leads that a human verifies. Note the repo is only 6 months old with 4 authors in the last 100 commits.
- **Legal / security / Canada:** Auditing someone's code needs written authorization and scope. Selling it as a paid professional service creates liability (missed bugs, handling client source code): get a contract, E&O/cyber insurance and clear "not a penetration test" language.
- **Alternatives (my own knowledge, not researched in depth):** Semgrep, CodeQL, Snyk (static tools); Claude Code `/security-review`; hiring a pentest firm.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium-High · effort: 1–2 hours per first audit · cost: Cloudflare says $15–$100 of model spend per full service audit (the video says $20–60); you need a frontier-model coding agent · as a paid service: Caution (liability)
- **First steps:**
   1. Run it on your own repos (angus-methods) first and see how many findings are real.
   2. Read the README's "Requirements and dependencies" section before giving an agent access to a client's code.
- **Where it plugs into angus-methods:** Run it on angus-methods itself, which handles API keys and fetches URLs.

---

### 12. Elmo  —  Feasible with effort

**GitHub:** [elmohq/elmo](https://github.com/elmohq/elmo) · ★ 857 · 253 forks · 149 open issues+PRs · licence: MIT · created 2025-08-29 · latest release: v0.8.2 (2026-12-10) · last commit 2026-12-11 · 36 distinct authors in the last 100 commits (top: jrhizor, 44)

*Video chapter:* 1:48:46 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=6526s)

- **What the video claims:** A $999 AI-visibility assessment (how often ChatGPT/Gemini/AI Overviews mention a brand vs competitors), then $300/month monitoring.
- **What it actually is:** Open-source Answer Engine Optimization (AEO/GEO) tracker: runs a prompt set against AI answer engines on a schedule, stores raw responses in Postgres, and judges mentions/sentiment. TypeScript, MIT.
- **Requirements:** Docker Compose via its CLI (npm i -g @elmohq/cli); the README's recommended setup uses two paid API keys: Cloro (scrapes the real ChatGPT/AI Mode/AI Overviews/Gemini apps) and OpenRouter (the judging model).
- **What I tried on the box:** Not run (needs the paid keys).
- **Known problems:** The repo has 857 stars now versus the 615 the video cites, so it is small (created Aug 2025) though active, with 36 distinct authors in the last 100 commits; one open [issue about calling out refusals](http://www.gitmemories.com/elmohq/elmo/issues/30). A consultancy press release carried by AP ([Dec 9 2026](https://apnews.com/press-release/access-newswire/press-release-dc338fa1ab09bfaa111f1dedb0882e1d)) claims, from 9,000 AI answers, that four in five brand recommendations carry no link: treat any AI-visibility score as noisy.
- **Legal / security / Canada:** MIT. Scraping the consumer ChatGPT/Gemini apps (what Cloro does) is likely against those services' terms, so a vendor sits in the middle of that risk.
- **Alternatives (my own knowledge, not researched in depth):** Peec, Profound, Otterly (paid); querying model APIs directly; OpenSEO's AI-visibility feature.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 3–4 hours · cost: Software free (MIT); the README's setup needs a Cloro key and an OpenRouter key; Elmo Cloud from $29/month · as a paid service: Caution (scraping terms)
- **First steps:**
   1. Compare cost per 100 prompts with calling model APIs directly before adopting Cloro.
- **Where it plugs into angus-methods:** Direct fit for `ai-search-visibility`: Elmo is the persistent tracker, angus-methods the analysis/reporting layer.

---

### 13. Firecrawl  —  Feasible with effort

**GitHub:** [firecrawl/firecrawl](https://github.com/firecrawl/firecrawl) · ★ 219,767 · 11,585 forks · 926 open issues+PRs · licence: AGPL-3.0 · created 2024-04-15 · latest release: v2.11.0 (2026-06-19) · last commit 2026-12-11 · 13 distinct authors in the last 100 commits (top: abimaelmartell, 33)

*Video chapter:* 59:34 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=3574s)

- **What the video claims:** Weekly competitor digest delivered as a $199/month service, using Firecrawl's free tier plus Treg for lead data.
- **What it actually is:** Web scraping/crawling API that returns clean Markdown, with an MCP server; three modes (Firecrawl Local binary, self-hosted server, Cloud). AGPL-3.0.
- **Requirements:** Docker for the server; the README says Firecrawl Local needs no signup or API key.
- **What I tried on the box:** Not run (no Docker; I did not try the Local binary).
- **Known problems:** Firecrawl's own docs say the open-source stack leaves you to run authentication, TLS, persistence and upgrades, and that several capabilities (Agent, Browser, enhanced proxies) are Cloud-only; their recommendation is to start with Cloud ([docs](https://docs.firecrawl.dev/contributing/open-source-or-cloud)). Past advisory: [SSRF via malicious webhook](https://github.com/firecrawl/firecrawl/security/advisories/GHSA-p2wg-prhf-jx79). Reddit scraping is limited ([Hayka Pacha test](https://hayka-pacha.io/en/blog/firecrawl-reddit-claude-code-skill/)).
- **Legal / security / Canada:** AGPL-3.0: modifying and offering it as a service triggers source-sharing; plain internal use is fine. Scraping competitor sites is subject to their terms.
- **Alternatives (my own knowledge, not researched in depth):** Scrapling, Crawl4AI, Jina Reader, your own `fetch_pages` connector.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 30 minutes (cloud/local) to a day (self-host) · cost: Cloud has a free tier (video says tiers start at $16/month); self-host is free but AGPL · as a paid service: OK
- **First steps:**
   1. Use the free cloud tier or the Local binary for one competitor page; compare output with your `fetch_pages` connector.
- **Where it plugs into angus-methods:** Could replace/augment `fetch_pages` in angus-methods for JavaScript-heavy pages.

---

### 14. Browser Use  —  Feasible with effort

**GitHub:** [browser-use/browser-use](https://github.com/browser-use/browser-use) · ★ 123,323 · 13,817 forks · 577 open issues+PRs · licence: MIT · created 2024-10-31 · latest release: 1.0.12 (2026-12-08) · last commit 2026-12-12 · 5 distinct authors in the last 100 commits (top: gregpr07, 66)

*Video chapter:* 54:20 and 1:51:29 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=3260s)

- **What the video claims:** (1) Permit tracker: an agent logs into municipal/permit sites with no API and reports status; $1,500 setup + $250/month, ~$30/month. (2) "Secret shopper": test how fast a prospect's site answers a lead and use that as a $999 assessment.
- **What it actually is:** Python library (Python ≥ 3.11) that lets an LLM drive a real browser; there is also a paid Browser Use Cloud. MIT.
- **Requirements:** An LLM (README defaults to a Browser Use Cloud key; other providers are supported); a Chromium browser.
- **What I tried on the box:** **`pip install browser-use==1.0.12` installs in a clean venv (with anthropic and openai clients).** Not run end-to-end: it needs an LLM key and I was told not to use paid APIs; I have no local LLM on the box.
- **Known problems:** Browser Use Cloud had a [security incident on Nov 26–27 2026](https://browser-use.com/posts/security-incident-nov-2026): an unauthorized party reached an internal metrics tool, then connected to and controlled some live cloud browsers looking for LLM API keys; the company says under 0.1% of cloud customers were affected and the open-source library was not. Also see [Kudelski's RCE research on the separate browser-use/web-ui project](https://kudelskisecurity.com/research/getting-rce-on-browser-use-web-ui-ai-agent-instances). Agents that log in to sites are exposed to prompt injection from page content.
- **Legal / security / Canada:** Automating a client's own portal logins with their permission is fine; the "secret shopper" plan means submitting fake enquiries to businesses that haven't agreed to it, which may breach their terms and wastes their time. Under CASL, using what you find to cold-pitch them is still a commercial electronic message. Never store client credentials in plain text.
- **Alternatives (my own knowledge, not researched in depth):** Playwright scripts (more reliable for stable portals), Skyvern, Stagehand, OpenAI/Anthropic computer-use tools.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–4 hours · cost: Library free (MIT); LLM calls cost money (or run a local model with lower reliability) · as a paid service: Caution (secret-shopper idea)
- **First steps:**
   1. Write the same task as a plain Playwright script first; only use an agent where the site changes too often for scripts.
   2. Give any agent a dedicated low-privilege account and no access to your main browser profile.
- **Where it plugs into angus-methods:** Could automate sources with no API (some council/bid portals) for `government-bid-arbitrage`; heavier than Scrapling.

---

### 15. Open Notebook  —  Feasible with effort

**GitHub:** [lfnovo/open-notebook](https://github.com/lfnovo/open-notebook) · ★ 42,797 · 4,923 forks · 145 open issues+PRs · licence: MIT · created 2024-10-21 · latest release: v1.16.0 (2026-11-29) · last commit 2026-12-12 · 24 distinct authors in the last 100 commits (top: claude, 43)

*Video chapter:* 1:37:44 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5864s)

- **What the video claims:** A private NotebookLM: monthly briefing podcasts for a client from their documents; $1,000 setup + $600/month for four episodes.
- **What it actually is:** Self-hosted multi-model alternative to NotebookLM (research notebooks, chat over sources, podcast generation); MIT; Docker; 20+ providers including Ollama.
- **Requirements:** Docker; an LLM/embedding provider.
- **What I tried on the box:** Not run.
- **Known problems:** A [VulnCheck advisory](https://www.vulncheck.com/advisories/open-notebook-before-1.11.0-server-side-request-forgery-via-link-source) covers SSRF in link-source handling before 1.11.0 (the current release is v1.16.0). In the last 100 commits the top author is the account named "claude" (43) ahead of the maintainer (18), meaning a lot of AI-written code; see also [a hands-on scan](https://www.mrtechking.com/open-notebook-github/).
- **Legal / security / Canada:** MIT. Podcast audio built from a client's documents is fine; using other people's copyrighted source material is not.
- **Alternatives (my own knowledge, not researched in depth):** Google NotebookLM (free), AnythingLLM, Khoj.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–3 hours · cost: $0 + model/embedding usage (can run on Ollama) · as a paid service: OK
- **First steps:**
   1. Run the Docker setup with Ollama or a small API budget, add 3 PDFs, ask questions.
- **Where it plugs into angus-methods:** A reading layer over `sbir-award-research` / `company-lingo-research` outputs.

---

### 16. InvenTree  —  Feasible with effort

**GitHub:** [inventree/InvenTree](https://github.com/inventree/InvenTree) · ★ 8,172 · 1,689 forks · 139 open issues+PRs · licence: MIT · created 2017-03-23 · latest release: 1.7.6 (2026-12-10) · last commit 2026-12-12 · 16 distinct authors in the last 100 commits (top: SchrodingersGat, 59)

*Video chapter:* 1:57:42 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=7062s)

- **What the video claims:** Inventory and parts tracking (barcodes, stock, suppliers, purchase orders): $1,500 setup + $250/month.
- **What it actually is:** Open-source inventory/BOM/purchase-order system (Python/Django) with a plugin system. MIT.
- **Requirements:** Docker Compose or bare install; database; barcode scanner optional.
- **What I tried on the box:** Not run.
- **Known problems:** InvenTree published an "action required" [security release notice (Nov 3 2026)](https://inventree.org/blog/2026/11/03/security-release/); recent CVEs include [CVE-2026-61744](https://cvetodo.com/cve/CVE-2026-61744) and [CVE-2026-61748](https://www.sentinelone.com/vulnerability-database/cve-2026-61748/). Stay on a supported version (1.7.6 is the latest tag).
- **Legal / security / Canada:** MIT; low legal exposure.
- **Alternatives (my own knowledge, not researched in depth):** Snipe-IT (assets), Odoo Inventory, Grocy, a spreadsheet.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–3 hours · cost: $0 · as a paid service: OK
- **First steps:**
   1. Run it for your own filament, fasteners and SDR/electronics parts; import a CSV of what you own.
- **Where it plugs into angus-methods:** None.

---

### 17. Metabase  —  Feasible with effort

**GitHub:** [metabase/metabase](https://github.com/metabase/metabase) · ★ 50,904 · 7,132 forks · 4,603 open issues+PRs · licence: AGPL-3.0 + commercial (enterprise/) · created 2015-02-02 · latest release: v0.65.9 (2026-12-08) · last commit 2026-12-12 · 24 distinct authors in the last 100 commits (top: crisptrutski, 23)

*Video chapter:* 28:07 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1687s)

- **What the video claims:** Owner dashboards for $2–20M/year firms: $2,500 setup + $400/month; ~$20/month hosting.
- **What it actually is:** Mature business-intelligence/dashboard tool in Clojure; connects to SQL databases and many data sources. AGPL for most code; `enterprise/` is under a commercial licence (LICENSE.txt).
- **Requirements:** Java (JAR) or Docker; its own application database.
- **What I tried on the box:** Not run (no Docker/Java on the box).
- **Known problems:** **Critical vulnerability to know about:** [CVE-2026-72898](https://sploitus.com/exploit?id=KITPLOIT:TOOLS-GITHUB-RIFTWELD-METABASE-CVE-2026-72898), an unauthenticated SQL injection in the password-reset endpoint (CVSS 10.0, listed as exploited and added to CISA's KEV catalogue on 2026-08-11 per the PoC page); fixed in 0.63.5. The current release is v0.65.9 (GitHub), so anything running a current build is past it. Other reports: [CVE list](https://releasealert.dev/dockerhub/metabase/metabase/cves).
- **Legal / security / Canada:** AGPL: if you modify it and let others use it over a network you must offer them the source. Embedding in a client product or white-labelling needs Metabase's commercial licence. Connecting it to a client's database means holding credentials: use read-only DB users.
- **Alternatives (my own knowledge, not researched in depth):** Apache Superset, Grafana, Looker Studio (free), Power BI.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 1 hour (Docker or JAR) · cost: $0 self-hosted (AGPL) · as a paid service: OK (not embedded)
- **First steps:**
   1. Run the Docker image against a sample Postgres/SQLite dataset; build one dashboard.
   2. Always run the latest minor and keep it off the public internet.
- **Where it plugs into angus-methods:** `decision-outcome-engine` could write its decision log to SQLite and Metabase could chart it.

---

### 18. Pipecat  —  Feasible with effort

**GitHub:** [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat) · ★ 17,760 · 3,329 forks · 656 open issues+PRs · licence: BSD-2-Clause · created 2023-12-27 · latest release: v1.18.0 (2026-12-05) · last commit 2026-12-12 · 12 distinct authors in the last 100 commits (top: aconchillo, 49)

*Video chapter:* 46:47 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2807s)

- **What the video claims:** After-hours AI receptionist: $1,500 setup + $400/month, a free alternative to Vapi/Bland.
- **What it actually is:** Python framework for real-time voice and multimodal agents (BSD-2), maintained by Daily and the community; plugs into many STT/LLM/TTS and transport providers.
- **Requirements:** Python 3.11–3.14; provider keys; telephony (Twilio/Daily) for phone use.
- **What I tried on the box:** **`pip install pipecat-ai` (v1.18.0) installs and imports on the box (226 MB venv).** I did not build a live agent (needs provider keys and a phone line).
- **Known problems:** [GHSA-hqm2-cfx2-2vgh](https://psirt.com/advisory/GHSA-hqm2-cfx2-2vgh) (Oct 2026): exposing the development runner publicly could allow unauthenticated bot-session creation. Practical pain points are latency and pipeline failures ([TestDevLab](https://www.testdevlab.com/blog/voice-ai-testing-latency-context-pipeline)); see also a [Pipecat vs LiveKit comparison](https://dev.to/osamamalik/pipecat-vs-livekit-agents-which-to-pick-for-a-voice-ai-agent-5b37).
- **Legal / security / Canada:** Recording/consent as for WhisperX; the agent should say it is an AI and disclose recording. An agent that books appointments or quotes prices needs guard-rails so it cannot promise things the business can't do.
- **Alternatives (my own knowledge, not researched in depth):** LiveKit Agents (open source), Vapi/Retell/Bland (hosted), Twilio + a prompt.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 1 day for a demo; weeks for production · cost: Framework free; STT/LLM/TTS/telephony are paid per minute · as a paid service: Caution (PIPEDA)
- **First steps:**
   1. Run the Pipecat quickstart with a browser (WebRTC) transport before touching phones.
   2. Budget per-minute costs for STT + LLM + TTS.
- **Where it plugs into angus-methods:** Not needed by the current 29 tools.

---

### 19. OpenSEO  —  Feasible with effort

**GitHub:** [every-app/open-seo](https://github.com/every-app/open-seo) · ★ 30,458 · 4,432 forks · 90 open issues+PRs · licence: MIT · created 2026-02-27 · latest release: v0.1.35 (2026-12-09) · last commit 2026-12-09 · 2 distinct authors in the last 100 commits (top: carterwsmith, 88)

*Video chapter:* 8:11 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=491s)

- **What the video claims:** "Replaces Semrush ($250/month) for about $10/month in hosting"; sell a $499 audit, then a monthly 2-page scorecard (30 keyword rankings, clicks, top 3 competitors, Google Business Profile audit, 3 fixes).
- **What it actually is:** An open-source SEO suite (keywords, rank tracking, competitors, backlinks, site audit, AI-visibility checks) that also works as an MCP server. Runs via Docker or on your own Cloudflare account.
- **Requirements:** Needs a **DataForSEO API key** (or a Treg account) for all SEO data; other optional keys (OpenRouter, Google OAuth, Google Maps) per RepoPicks. Docker or a Cloudflare account.
- **What I tried on the box:** Not run: needs a paid DataForSEO key.
- **Known problems:** The "$10/month" in the video is the hosted subscription price quoted in the README, not hosting cost for self-hosting; the data itself is billed by DataForSEO per call ([RepoPicks review](https://repopicks.com/p/every-app__open-seo/)). Maintained by a small team (2 authors in the last 100 commits, 88 from one). [ARR Club](https://www.arr.club/signal/everyapp-hit-1-12m-arr-with-openseo-at-25000-github-stars) reports the company behind it (EveryApp) at $1.12M ARR — a vendor-backed project, not a hobby.
- **Legal / security / Canada:** MIT. DataForSEO terms apply to resold reports; check them before reselling data to clients.
- **Alternatives (my own knowledge, not researched in depth):** DataForSEO directly + a script; Semrush/Ahrefs (paid); Google Search Console (free) for a small local business.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–4 hours · cost: Software free (MIT); SEO data from DataForSEO is pay-per-request; hosted version $10/month · as a paid service: OK
- **First steps:**
   1. Create a DataForSEO account with a small prepaid balance, then run OpenSEO's Docker route locally.
   2. Run one keyword report for a real local business and compare with Google Search Console.
- **Where it plugs into angus-methods:** Pairs with `ai-search-visibility` and `local-business-site-outreach` (rank/keyword evidence for outreach).

---

### 20. OpenMontage  —  Feasible with effort

**GitHub:** [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) · ★ 87,212 · 11,961 forks · 380 open issues+PRs · licence: AGPL-3.0 · created 2026-03-29 · latest release: none published (tags/commits only) · last commit 2026-12-11 · 11 distinct authors in the last 100 commits (top: calesthio, 69)

*Video chapter:* 1:27:22 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5242s)

- **What the video claims:** Four short product ads/month built from a brand's product photos and modelled on winning ads in their niche: $500 setup + $1,000/month for Shopify/DTC brands.
- **What it actually is:** An "agentic video production studio": your coding agent researches, scripts, generates or sources assets, edits with Remotion, and renders. AGPL-3.0; Python 3.10+, Node/Remotion, FFmpeg.
- **Requirements:** Python 3.10+, Node, FFmpeg; every provider key is optional, more keys unlock more tools (README).
- **What I tried on the box:** Not run: needs a coding agent session and provider keys.
- **Known problems:** **Typosquat warning:** a June 2026 [issue](https://github.com/calesthio/OpenMontage/issues/175) reports a fake "OpenMontage/OpenMontage" clone that shipped a Windows .exe self-identified as an unrelated licensed product, found by people who searched instead of using the official link. GitHub now redirects the old calesthio/OpenMontage name to OpenMontageInc/OpenMontage (the repo the video links), with 87k stars. Always install from that exact URL. Other reviews: [Wavect on budget limits](https://wavect.io/blog/openmontage-ai-video-production-review/).
- **Legal / security / Canada:** AGPL-3.0. Copying the structure of competitors' ads is common; copying their footage, music, voices or trademarks is not. Use licensed stock/music only.
- **Alternatives (my own knowledge, not researched in depth):** Remotion + HyperFrames directly, CapCut, Descript, Runway/Pika for generation.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 3–6 hours · cost: $0 base; image/video/voice provider keys optional and paid (README's example production shows a $1.33 total cost) · as a paid service: OK
- **First steps:**
   1. Clone only from github.com/OpenMontageInc/OpenMontage; follow the README with free stock sources only.
   2. Make one 20-second ad for something of your own (e.g., a Bambu print timelapse).
- **Where it plugs into angus-methods:** `video-edit-taste-book` and `content-format-arbitrage` could emit a brief that OpenMontage executes.

---

### 21. OpenShorts  —  Feasible with effort

**GitHub:** [mutonby/openshorts](https://github.com/mutonby/openshorts) · ★ 10,496 · 2,248 forks · 45 open issues+PRs · licence: MIT · created 2025-12-19 · latest release: none published (tags/commits only) · last commit 2026-12-10 · 10 distinct authors in the last 100 commits (top: juancarlos.cavero, 43)

*Video chapter:* 11:31 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=691s)

- **What the video claims:** Open-source Opus Clip: 30–40 shorts/month from four episodes, $400/month; Opus Clip costs $29/month.
- **What it actually is:** Dockerised app that cuts long videos into 9:16 clips with captions, AI restyle and dubbing. MIT.
- **Requirements:** README: Docker, 8 GB+ RAM, model downloads; 5–8 min per 8-min video on CPU; bring your own Gemini, ElevenLabs, fal.ai keys.
- **What I tried on the box:** Not run: no Docker on the box and needs a Gemini key.
- **Known problems:** Young repo (created Dec 2025) with 45 open issues/PRs; [issue #38](https://github.com/mutonby/openshorts/issues/38) and [#37](https://github.com/mutonby/openshorts/issues/37) show unfinished error handling and job-locking. Two main authors (juancarlos.cavero 43 and victorcavero14 40 of the last 100 commits).
- **Legal / security / Canada:** MIT. Re-cutting a client's own recorded content is fine; clipping other people's videos (the "outlier clip" use) raises copyright questions. Gemini/ElevenLabs terms apply.
- **Alternatives (my own knowledge, not researched in depth):** Opus Clip / Vizard (paid); your own pipeline of WhisperX + ffmpeg + an LLM that picks timestamps (which you can already run).
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 3–5 hours · cost: $0 software + Gemini/ElevenLabs/fal.ai keys (bring your own) · as a paid service: OK
- **First steps:**
   1. Try the hosted version first to judge clip quality.
   2. If quality is good, run the Docker version on a machine with 8 GB+ RAM.
- **Where it plugs into angus-methods:** `outlier-clip-analysis` and `content-format-arbitrage` could call WhisperX (below) for transcripts and an LLM for clip picking; OpenShorts adds rendering.

---

### 22. Activepieces  —  Feasible with effort

**GitHub:** [activepieces/activepieces](https://github.com/activepieces/activepieces) · ★ 26,045 · 4,664 forks · 909 open issues+PRs · licence: MIT + commercial (ee dirs) · created 2022-12-03 · latest release: 0.94.0-hotfix.1 (2026-12-01) · last commit 2026-12-12 · 14 distinct authors in the last 100 commits (top: Talaljaber, 24)

*Video chapter:* 1:10:18 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=4218s)

- **What the video claims:** Speed-to-lead automation for home-service firms: $1,000 setup + $150/month; Zapier charges per task.
- **What it actually is:** Open-source workflow automation (Zapier/Make alternative) with TypeScript "pieces" and an MCP server. MIT outside the `ee` directories (LICENSE read).
- **Requirements:** Docker/Node stack; Postgres and Redis.
- **What I tried on the box:** Not run.
- **Known problems:** Activepieces' own [licence explainer](https://www.activepieces.com/blog/activepieces-open-source-license-what-is-free-2026) says SSO, audit logs and embedding need paid plans and quotes embedding at $36,000/year and SSO from $200/month. It has [CVE-2026-73082](https://cvetodo.com/cve/CVE-2026-73082) and notices to self-hosters ([announcement](https://community.activepieces.com/t/security-update-action-required-for-self-hosted-users/12476)).
- **Legal / security / Canada:** The video's use (running flows for clients) is community-edition use; embedding it inside your own product is not free. Compare with n8n's fair-code licence (explained on the same vendor's [blog](https://www.activepieces.com/blog/n8n-license-fair-code-community-enterprise-2026)).
- **Alternatives (my own knowledge, not researched in depth):** n8n (you asked about n8n earlier), Make, Zapier, Windmill.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–4 hours · cost: $0 community edition; paid tiers for SSO/audit/embedding · as a paid service: OK
- **First steps:**
   1. If you do build n8n flows, try Activepieces' MIT community edition as an alternative before deciding.
- **Where it plugs into angus-methods:** Triggers a `angus-methods run <tool>` call from a webhook, which is how the earlier n8n idea would work in either tool.

---

### 23. Twenty  —  Feasible with effort

**GitHub:** [twentyhq/twenty](https://github.com/twentyhq/twenty) · ★ 62,190 · 10,405 forks · 174 open issues+PRs · licence: AGPL-3.0 + commercial files (+ some MIT packages) · created 2022-12-01 · latest release: twenty/v2.70.0 (2026-12-07) · last commit 2026-12-12 · 15 distinct authors in the last 100 commits (top: twenty-pr[bot], 28)

*Video chapter:* 1:06:47 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=4007s)

- **What the video claims:** CRM migration for 3–10 person teams to save Pipedrive seat costs: $1,500 setup + $150/month including hosting/backups.
- **What it actually is:** Open-source CRM with custom objects, GraphQL/REST APIs and workflows (TypeScript). "Mostly AGPLv3", with files marked Enterprise under a commercial licence and some packages MIT (LICENSE read).
- **Requirements:** Docker Compose per the README; Postgres/Redis; email/calendar sync setup.
- **What I tried on the box:** Not run.
- **Known problems:** [An 18-month production review](https://brainplusai.com/en/blog/crm/twenty-crm-in-production/) says it holds up for small/mid teams but operating it, backups included, falls on you and it is not an ERP. Security: [CVE-2026-105763](https://www.sentinelone.com/vulnerability-database/cve-2026-105763/) (GraphQL flaw exposing plaintext external-service credentials) and [an SSRF](https://www.sentinelone.com/vulnerability-database/cve-2026-33975/). Releases are very frequent, so plan regular updates.
- **Legal / security / Canada:** AGPL: offering a modified Twenty to clients as a hosted service means offering them the source of your modifications. Customer data = PIPEDA; set up backups and access logs.
- **Alternatives (my own knowledge, not researched in depth):** HubSpot free CRM, Odoo, EspoCRM, SuiteCRM; a Notion/Airtable base for tiny teams.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 3–6 hours · cost: $0 self-hosted; a third-party review cites a 2 GB-RAM minimum for the host · as a paid service: OK
- **First steps:**
   1. Run it with Docker Compose, import a CSV of 50 contacts, and test its API from Python.
- **Where it plugs into angus-methods:** A CRM destination for `value-based-followup` and `website-visitor-followup` (create/update contacts and tasks through its API).

---

### 24. Listmonk  —  Feasible with effort

**GitHub:** [knadh/listmonk](https://github.com/knadh/listmonk) · ★ 24,673 · 2,886 forks · 73 open issues+PRs · licence: AGPL-3.0 · created 2019-06-26 · latest release: v7.0.0-beta.3 (2026-11-28) · last commit 2026-12-05 · 23 distinct authors in the last 100 commits (top: knadh, 71)

*Video chapter:* 38:17 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2297s)

- **What the video claims:** Open-source Mailchimp: a 3-email win-back sequence plus 2 campaigns/month; $750 setup + $400/month.
- **What it actually is:** Single-binary (Go) newsletter and mailing-list manager with a PostgreSQL store. AGPL-3.0. v7.0.0-beta.3 is the latest release tag (a beta).
- **Requirements:** PostgreSQL; an SMTP service (SES, Postmark, etc.); a domain with SPF/DKIM/DMARC.
- **What I tried on the box:** Not run (needs Postgres/SMTP; I did not want to send mail).
- **Known problems:** Good reviews from self-hosters ([Joe Karlsson](https://www.joekarlsson.com/newsletter/why-i-self-host-my-newsletter/), [Yash Agarwal](https://yashagarwal.in/notes/self-hosting-newsletter-listmonk/)); the real difficulty is deliverability, not software. Security notes: [the project's security reports page](https://listmonk.app/docs/security-reports/).
- **Legal / security / Canada:** **CASL applies to every commercial email you send to Canadians.** The CRTC's guidance says implied consent from an existing business relationship lasts two years after a purchase/contract or six months after an inquiry ([CRTC](https://crtc.gc.ca/eng/com500/guide.htm)); a win-back campaign to customers older than that needs express consent, and you must keep proof and include a working unsubscribe. AGPL is fine for internal use.
- **Alternatives (my own knowledge, not researched in depth):** Mailchimp, Brevo, Buttondown; Postal/Mautic for more features.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–3 hours + deliverability setup · cost: $0 software + SMTP/email-sending provider fees · as a paid service: Caution (CASL)
- **First steps:**
   1. Don't send to any purchased list. For a first test, run it locally and send to yourself via an SMTP provider.
   2. Write the CASL consent check into your outreach tools (the app already has a CASL rule type).
- **Where it plugs into angus-methods:** `referral-outreach`, `value-based-followup`, `website-visitor-followup` could export lists/templates to Listmonk instead of sending themselves.

---

### 25. Paperless-ngx  —  Feasible with effort

**GitHub:** [paperless-ngx/paperless-ngx](https://github.com/paperless-ngx/paperless-ngx) · ★ 49,224 · 3,522 forks · 3 open issues+PRs · licence: GPL-3.0 · created 2022-02-12 · latest release: v3.6.0 (2026-12-11) · last commit 2026-12-12 · 7 distinct authors in the last 100 commits (top: stumpylog, 31)

*Video chapter:* 30:35 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1835s)

- **What the video claims:** Turn paper-heavy offices (CPAs, law firms, property managers) paperless: $2,000 setup + $200/month; ~$15/month hosting.
- **What it actually is:** A very established document management system: OCR, tagging, search, consumption folder, email import. GPL-3.0. Python/Django.
- **Requirements:** Docker Compose is the recommended path; needs scanner/ingest workflow and backups.
- **What I tried on the box:** Not run (no Docker).
- **Known problems:** Recent advisories include [CVE-2026-71244](https://app.opencve.io/cve/CVE-2026-71244) (credential disclosure in the mail-account API) and a [cross-user information disclosure in AI classification](https://github.com/paperless-ngx/paperless-ngx/security/advisories/GHSA-c8f3-pqr2-rr24); the README itself says the safest way to run it is on a local server in your own home with backups.
- **Legal / security / Canada:** GPL-3.0: fine to run and charge for setup/support. Holding clients' legal/financial records makes you a processor of sensitive data (PIPEDA); encrypted backups and an access policy are required, not optional.
- **Alternatives (my own knowledge, not researched in depth):** Docspell, Mayan EDMS, a plain OCR folder with `ocrmypdf` + search.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 2–3 hours · cost: $0 + a small server · as a paid service: OK
- **First steps:**
   1. Run the compose file locally, drop 20 of your own scanned receipts in, and judge OCR quality.
   2. Set up an off-site encrypted backup before putting real documents in.
- **Where it plugs into angus-methods:** Could feed Docling/Paperless outputs into `sbir-award-research` style document analysis; low priority.

---

### 26. ComfyUI  —  Feasible with effort

**GitHub:** [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI) · ★ 151,060 · 18,139 forks · 5,833 open issues+PRs · licence: GPL-3.0 · created 2023-01-17 · latest release: v0.48.0 (2026-12-09) · last commit 2026-12-12 · 17 distinct authors in the last 100 commits (top: bigcat88, 26)

*Video chapter:* 51:48 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=3108s)

- **What the video claims:** Product listing images for Amazon/Shopify: $750 per listing set; hook = redo their main image for free and email it.
- **What it actually is:** The dominant node-based local image/video generation engine, with a desktop app, portable Windows build, a local API and cloud option. GPL-3.0; 151k stars and 5,833 open issues+PRs.
- **Requirements:** A GPU machine (Nvidia/AMD/Apple Silicon). The box has no GPU, so I did not run it.
- **What I tried on the box:** Not run (no GPU on the box).
- **Known problems:** The ecosystem risk is custom nodes: a [r/comfyui thread on vibe-coded custom nodes](https://reddit.com/r/comfyui/comments/1yb0148/the_slop_coding_plague_how_vibecoded_custom_nodes/) and [Truffle Security's finding that API keys leak in PNG metadata of AI images](https://trufflesecurity.com/blog/api-keys-leaking-in-png-metadata-of-ai-images) are worth reading; the project publishes [security advisories](https://github.com/Comfy-Org/ComfyUI/security/advisories). Only install custom nodes you have read.
- **Legal / security / Canada:** GPL-3.0 for ComfyUI itself; every model checkpoint has its own licence and some forbid commercial use. Using AI to "improve" a product photo must not misrepresent the product (Competition Bureau deceptive marketing). The free-sample cold email hook is itself a commercial electronic message under CASL.
- **Alternatives (my own knowledge, not researched in depth):** Hosted tools (Photoroom, Flair), Invoke, Fooocus; Bambu-style product renders with Blender if the product is a 3D-printed item.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Medium · effort: 1–2 hours to install; days to build good workflows · cost: $0 software; needs a GPU (README: as low as 4 GB VRAM + 8 GB RAM with weight streaming) · as a paid service: OK
- **First steps:**
   1. Install ComfyUI Desktop on whatever GPU machine you own and run the default workflow.
   2. Check each model's licence before using output for a paying client.
- **Where it plugs into angus-methods:** Low.

---

### 27. Postiz  —  Feasible with effort

**GitHub:** [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app) · ★ 43,650 · 8,442 forks · 230 open issues+PRs · licence: AGPL-3.0 · created 2023-07-08 · latest release: v2.26.4 (2026-12-11) · last commit 2026-12-11 · 3 distinct authors in the last 100 commits (top: giladresisi, 48)

*Video chapter:* 42:02 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2522s)

- **What the video claims:** Open-source Buffer: 12–16 Claude-written posts a month for a client + monthly report; $250 setup + $500/month; ~$10/month server for all clients.
- **What it actually is:** Open-source social scheduler supporting many networks, AI helpers and analytics. AGPL-3.0.
- **Requirements:** Docker/Postgres/Redis/storage; each network needs a developer app/credentials (README table says analytics need your own app credentials).
- **What I tried on the box:** Not run.
- **Known problems:** **Serious, recent:** [Ostorlab, Oct 26 2026](https://blog.ostorlab.co/postiz-full-takeover-any-registered-user-cve-2026-115931.html) reports three critical flaws (CVSS 9.6–9.9) letting any registered user read server files, forge tokens and take over other organizations in 2.15.0–2.25.2; self-registration is open by default; fixed in 2.25.3. The latest release is v2.26.4, so a current install is past it, but rotate secrets if you ever ran an older one. Also see [Postiz Security Review](https://filipkonecny.com/blog/postiz-security/).
- **Legal / security / Canada:** AGPL. Posting for clients means holding their OAuth tokens. Never auto-generate fake reviews or testimonials: Canada's Competition Bureau treats fake/AI-generated reviews as deceptive marketing.
- **Alternatives (my own knowledge, not researched in depth):** Buffer, Metricool, Mixpost (self-hosted), or publish via official APIs from a script.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low-Medium · effort: 3–5 hours (OAuth apps per social network) · cost: $0 + a server; AI features need your own keys · as a paid service: OK
- **First steps:**
   1. Only deploy 2.26.x+, disable open registration, and put it behind auth.
   2. Connect one test account first.
- **Where it plugs into angus-methods:** `platform-piggyback-growth` / `celebrity-guest-pitch` could draft content; Postiz would only be the publishing step.

---

### 28. DeepTutor  —  Feasible with effort

**GitHub:** [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) · ★ 67,070 · 8,079 forks · 381 open issues+PRs · licence: Apache-2.0 · created 2025-12-28 · latest release: v1.7.6 (2026-12-10) · last commit 2026-12-10 · 28 distinct authors in the last 100 commits (top: pancacake, 32)

*Video chapter:* 1:29:33 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5373s)

- **What the video claims:** An AI tutor trained on a school's course material, with quizzes and question banks: $2,000 setup + $500/month; anecdote of a barber school that wanted to pay $7,000 for a textbook chatbot.
- **What it actually is:** University of Hong Kong open-source AI tutoring platform (Python). Apache-2.0; 28 distinct authors in the last 100 commits and an open call for maintainers.
- **Requirements:** Docker or local install; LLM and embedding providers.
- **What I tried on the box:** Not run.
- **Known problems:** A user report ([issue #1973, still open](https://github.com/HKUDS/DeepTutor/issues/1973)) says repeated failures made it impractical for studying; a [teardown](https://blog.go5.si/posts/deeptutor-teardown/) argues its core idea fits in a single skill. Security: [any-origin CORS opened the admin API in the default no-auth mode](https://www.aeon.fun/security/advisories/deeptutor-cors-wildcard-admin-api-cross-origin), [CVE-2026-142227](https://cve.report/CVE-2026-142227) and [CVE-2026-58168](https://cvetodo.com/cve/CVE-2026-58168).
- **Legal / security / Canada:** Apache-2.0. Uploading a textbook into a tutor requires the school to own or have licence rights to that material; students' questions are personal information.
- **Alternatives (my own knowledge, not researched in depth):** Open Notebook, NotebookLM, a plain RAG script; Anki for spaced repetition.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low-Medium · effort: 3–5 hours · cost: $0 + model usage (video: ~$30/month) · as a paid service: OK
- **First steps:**
   1. Try Open Notebook first; come back to DeepTutor only if you want its quiz/question-bank features.
- **Where it plugs into angus-methods:** `mastery-learning-curriculum` could emit quizzes in a format DeepTutor (or Anki) imports; the README mentions Anki exports.

---

### 29. Voice Studio  —  Feasible with effort

**GitHub:** [debpalash/VoiceStudio](https://github.com/debpalash/VoiceStudio) · ★ 126,460 · 14,224 forks · 44 open issues+PRs · licence: AGPL-3.0 · created 2026-04-09 · latest release: v0.6.1 (2026-12-12) · last commit 2026-12-12 · 5 distinct authors in the last 100 commits (top: velixio, 59)

*Video chapter:* 16:46 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1006s)

- **What the video claims:** Free local ElevenLabs alternative: dub a creator's videos into other languages; $1,000 setup + $750/month for 8 videos; cost "literally $0" because it runs locally.
- **What it actually is:** A desktop/Docker voice studio (voice cloning, TTS, dubbing, transcription) on a FastAPI backend with an Electron shell; AGPL-3.0 code; default engine k2-fsa/OmniVoice.
- **Requirements:** Docker image or desktop installer; GPU recommended (README mentions NVIDIA, Apple Silicon/MPS and experimental AMD ROCm paths).
- **What I tried on the box:** Not run: no Docker or GPU on the box.
- **Known problems:** A Japanese hands-on write-up ([Zenn, Nov 12 2026](https://zenn.dev/matsushima_a/articles/day-044-voicestudio-voice-clone-brotli-bug)) tested v0.5.7 in Docker and hit a dependency bug before it could generate audio, and found the default model's weights flagged as CC-BY-NC / "commercial inference: restricted" and a second model asset with no licence stated. I could not re-check whether v0.6.1 changed this, so treat it as a must-verify. Supply-chain event: on Dec 7 2026 the maintainer reported the original repo had vanished from GitHub ([announcement](https://voicestudio.sh/blog/repo-mirror)) and pointed users to a mirror; the original was restored on Dec 8 ([update](https://voicestudio.sh/blog/github-repo-restored)). GitHub shows the mirror (VoiceStudio-Labs/VoiceStudio) was created 2026-12-07 with 470 stars. If you installed during that window, re-clone from the restored repo. The OwnLife write-up is labelled AI-generated, so I only use it for context.
- **Legal / security / Canada:** The code is AGPL-3.0 (LICENSE read). The weights are the issue: if the default model really is non-commercial, selling dubbing built on it breaks the model's licence. Cloning a real person's voice also needs their consent; the project publishes an [acceptable-use policy](https://voicestudio.sh/acceptable-use). Canada: voice is biometric-adjacent personal information (see OPC call-recording guidance below).
- **Alternatives (my own knowledge, not researched in depth):** ElevenLabs/HeyGen dubbing (paid, licensed for commercial use); Coqui/XTTS-style or other models whose licences permit commercial use (check each).
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 3–6 hours (GPU strongly preferred) · cost: $0 software; the default voice model's licence is the problem for paid work · as a paid service: Blocked as described
- **First steps:**
   1. Do not build a paid service on it until you confirm the licence of the exact model you would ship.
   2. For a personal test, use the Docker image on a GPU machine and read the model-licence prompts yourself.
- **Where it plugs into angus-methods:** None needed.

---

### 30. Presenton  —  Feasible with effort

**GitHub:** [presenton/presenton](https://github.com/presenton/presenton) · ★ 12,271 · 1,849 forks · 32 open issues+PRs · licence: Apache-2.0 · created 2025-05-10 · latest release: electron-v0.9.12-beta (2026-10-26) · last commit 2026-12-11 · 11 distinct authors in the last 100 commits (top: ShivaRajBadu, 53)

*Video chapter:* 14:19 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=859s)

- **What the video claims:** Open-source Gamma: proposal decks built while the sales rep is on the call; $2,500 setup + $200/month; Gamma costs $400/month for 10 seats.
- **What it actually is:** Open-source AI presentation generator (Docker or Electron desktop), editable PPTX/PDF export, works with Ollama, OpenAI, Gemini, Claude and others. Apache-2.0.
- **Requirements:** Docker or desktop installer; an LLM provider key or local Ollama.
- **What I tried on the box:** Not run (no Docker).
- **Known problems:** Several security reports: [CVE-2026-58446](https://nvd.nist.gov/vuln/detail/CVE-2026-58446) (unauthenticated MCP endpoint on Docker deployments before 0.8.8-beta), [an issue reporting the 0.9.11-beta desktop build shipped with auth disabled](https://www.gitmemories.com/presenton/presenton/issues/972), and [CVE-2026-120192](https://app.opencve.io/cve/CVE-2026-120192). Template conversion bugs are reported as well ([issue #550](https://gitmemories.com/presenton/presenton/issues/550)).
- **Legal / security / Canada:** Apache-2.0, no obvious restrictions.
- **Alternatives (my own knowledge, not researched in depth):** Gamma, Beautiful.ai (paid); Slidev or python-pptx scripts if you want full control.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 2–3 hours · cost: $0 + model costs (or free with Ollama) · as a paid service: OK
- **First steps:**
   1. Run the Docker image with Ollama or your own key and generate one deck.
   2. Do not expose it to the internet without a reverse proxy and auth.
- **Where it plugs into angus-methods:** Low; could be an output sink for the report-style tools if you ever want slides.

---

### 31. Dify  —  Feasible with effort

**GitHub:** [langgenius/dify](https://github.com/langgenius/dify) · ★ 162,921 · 25,780 forks · 1,495 open issues+PRs · licence: Apache-2.0 + extra conditions (multi-tenant ban, keep logo) · created 2023-04-12 · latest release: 1.21.0 (2026-12-11) · last commit 2026-12-12 · 32 distinct authors in the last 100 commits (top: lyzno1, 28)

*Video chapter:* 4:45 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=285s)

- **What the video claims:** A private "handbook bot" trained on a company's SOPs/price sheets: $1,500 setup + $250/month, one Dify instance per client, optionally billing them for Dify Cloud ($59/month). Target: service firms with 20–100 staff.
- **What it actually is:** A large LLM-app platform (workflows, RAG, agents, plugins). Python backend, Docker Compose deployment.
- **Requirements:** Docker with Compose v2.35+, OpenSSL, RAM ≥ 4 GiB (README). You must supply an LLM key or local model.
- **What I tried on the box:** Not run here: the box has no Docker. README-based only.
- **Known problems:** [Zafran disclosed four vulnerabilities (June 2026)](https://securitybrief.news/story/dify-flaws-expose-cross-tenant-ai-data-zafran-says), three of which could expose data across tenants in Dify's cloud; a very recent [Dify Cloud plugin incident, Dec 8–10 2026](https://dify.ai/blog/dify-cloud-model-plugins-security-update) where model plugins on Dify Cloud were modified with a risk of model-provider API key exposure. That matters because the video suggests Dify Cloud for clients.
- **Legal / security / Canada:** **License is not plain Apache-2.0.** The LICENSE (read in the repo) is Apache-2.0 plus two conditions: you may not operate a multi-tenant environment (one tenant = one workspace) without written authorization, and you may not remove the logo/copyright in the web console. One instance per client, as the video suggests, stays on the permitted side; a shared multi-client instance would not. Client documents sent to an LLM API are personal/business data: tell clients which model vendor sees it (PIPEDA).
- **Alternatives (my own knowledge, not researched in depth):** n8n and Activepieces for workflows; Open Notebook or a simple RAG script for a document Q&A bot; ChatGPT/Claude Projects (the video's own comparison point).
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: Half a day · cost: $0 self-hosted (Docker, ≥4 GiB RAM) + LLM usage; or Dify Cloud (the video says $59/month) · as a paid service: Caution (licence)
- **First steps:**
   1. Skip unless a client asks for it; for your own docs, Open Notebook or a 50-line RAG script is lighter.
   2. If you do try it: `git clone` the repo, `cd docker`, follow the README's `.env` steps, `docker compose up -d` on a machine with Docker.
- **Where it plugs into angus-methods:** Low. The app already does its own prompt pipeline. Only relevant if you want a no-code front end for non-technical clients.

---

### 32. Traccar  —  Feasible with effort

**GitHub:** [traccar/traccar](https://github.com/traccar/traccar) · ★ 8,310 · 3,543 forks · 408 open issues+PRs · licence: Apache-2.0 · created 2012-04-16 · latest release: v6.18.1 (2026-12-03) · last commit 2026-12-11 · 19 distinct authors in the last 100 commits (top: tananaev, 74)

*Video chapter:* 2:03:47 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=7427s)

- **What the video claims:** Fleet/crew GPS tracking for field businesses: $1.5–3k setup + $25–35 per vehicle per month.
- **What it actually is:** Long-running open-source GPS tracking server with 200+ device protocols (Java). Apache-2.0.
- **Requirements:** Java; Docker with MySQL per the README; trackers or the phone client.
- **What I tried on the box:** Not run.
- **Known problems:** [A forum thread on stale/incorrect locations from heartbeat behaviour](https://www.traccar.org/forums/topic/heartbeat-behavior-causes-staleincorrect-location-significant-user-impact/); security items such as [missing origin validation in WebSockets](https://github.com/traccar/traccar/security/advisories/GHSA-69x6-wcx2-vghp) and [a roundup of critical flaws](https://www.itechguides.com/critical-flaws-in-traccar-gps-system-expose-users-to-remote-attacks/).
- **Legal / security / Canada:** Tracking employees is regulated: the OPC's [PIPEDA Case Summary #2009-011](https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2009/pipeda-2009-011/) deals with an employee objecting to GPS on a company vehicle and sets out the reasonableness tests organizations must meet. Tell staff, limit tracking to work hours/vehicles, set retention.
- **Alternatives (my own knowledge, not researched in depth):** Hosted fleet trackers; for personal use, Find My/Life360.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 2–3 hours · cost: $0 (Apache-2.0); GPS trackers/SIMs cost money · as a paid service: Caution (privacy law)
- **First steps:**
   1. Only for your own vehicle or equipment: run the Docker Compose file and add a phone as a test device.
- **Where it plugs into angus-methods:** None.

---

### 33. Frigate  —  Feasible with effort

**GitHub:** [blakeblackshear/frigate](https://github.com/blakeblackshear/frigate) · ★ 38,540 · 4,023 forks · 94 open issues+PRs · licence: MIT · created 2019-01-26 · latest release: v0.18.4 (2026-12-06) · last commit 2026-12-11 · 12 distinct authors in the last 100 commits (top: hawkeye217, 35)

*Video chapter:* 1:55:31 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=6931s)

- **What the video claims:** After-hours camera alerts for businesses (e.g., a car lot): $1–2k setup + up to $150/month.
- **What it actually is:** Local NVR with real-time AI object detection for IP cameras, built to pair with Home Assistant. MIT code (the Frigate name/logo are trademarks).
- **Requirements:** Docker; RTSP cameras; the README says a GPU or AI accelerator is highly recommended.
- **What I tried on the box:** Not run: no cameras or Docker.
- **Known problems:** [0.18.2 security fixes](https://sillectus.com/articles/frigate-0-18-2-security-fixes/) and [CVE-2026-33469 (broken access control)](https://securityvulnerability.io/vulnerability/CVE-2026-33469); the [XDA write-up of weeks fighting camera setup](https://www.xda-developers.com/frigate-is-an-absolute-pain-to-troubleshoot-with-security-cams/) is typical of the effort.
- **Legal / security / Canada:** In Canada, businesses recording people must follow PIPEDA: the OPC's [video-surveillance guidelines](https://www.priv.gc.ca/en/privacy-topics/surveillance/video-surveillance-by-businesses/gl_vs_080306/) call for a clear notice before people enter, a defined reasonable purpose and retention/disposal procedures. Most of the legal explainers I found about Frigate itself are US-focused.
- **Alternatives (my own knowledge, not researched in depth):** Scrypted, Blue Iris, Synology Surveillance, or a cloud camera system.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: Half a day plus hardware · cost: $0 software; cameras (RTSP) and ideally an accelerator (Coral/GPU) · as a paid service: Caution (privacy law)
- **First steps:**
   1. Only if you own cameras: run it with one camera and a CPU detector to see false-alert rates.
- **Where it plugs into angus-methods:** None.

---

### 34. Formbricks  —  Feasible with effort

**GitHub:** [formbricks/formbricks](https://github.com/formbricks/formbricks) · ★ 13,368 · 2,659 forks · 149 open issues+PRs · licence: AGPL-3.0 + commercial (ee) + MIT packages · created 2022-06-06 · latest release: 6.2.10 (2026-12-10) · last commit 2026-12-11 · 7 distinct authors in the last 100 commits (top: Dhruwang, 40)

*Video chapter:* 1:18:02 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=4682s)

- **What the video claims:** Customer-feedback pop-up surveys + monthly report for service firms with Google rating under 4.5: $500 setup + $100/month.
- **What it actually is:** Open-source survey/feedback platform (Qualtrics/Delighted alternative). AGPL core; `apps/web/modules/ee` under an enterprise licence; some packages MIT (LICENSE read).
- **Requirements:** Docker; a third-party summary says v5 needs six containers.
- **What I tried on the box:** Not run.
- **Known problems:** [Use Apify's self-hosting note](https://use-apify.com/docs/self-hosted/crm-and-gtm/formbricks) on the container count; an emailed notice about a [critical Next.js security update](https://f5938.r.sp1-brevo.net/mk/mr/sh/1t6AVsd2XFnIGFBW9ANZmXk28aVCPo/zTlYB_4Z2kM6).
- **Legal / security / Canada:** Surveys that ask for names/emails = personal information; CASL applies if you email survey invitations to people who haven't agreed. Do not gate or buy reviews (Competition Bureau).
- **Alternatives (my own knowledge, not researched in depth):** Google Forms, Tally, Typeform, LimeSurvey.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 2–3 hours · cost: $0 self-hosted; free cloud plan with response limits (video says 250 free responses/month) · as a paid service: OK
- **First steps:**
   1. Skip unless you need in-app surveys.
- **Where it plugs into angus-methods:** Input for `review-tone-signal`.

---

### 35. Documenso  —  Feasible with effort

**GitHub:** [documenso/documenso](https://github.com/documenso/documenso) · ★ 16,083 · 3,603 forks · 270 open issues+PRs · licence: AGPL-3.0 · created 2023-03-12 · latest release: v2.23.0 (2026-12-11) · last commit 2026-12-11 · 14 distinct authors in the last 100 commits (top: Mythie, 33)

*Video chapter:* 1:21:12 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=4872s)

- **What the video claims:** Open-source DocuSign: $750 setup + $100/month; the video notes the $40/month for five users is Documenso's hosted price.
- **What it actually is:** Open-source e-signature platform (TypeScript). AGPL-3.0 core with enterprise features under a commercial licence.
- **Requirements:** Docker/Postgres/storage; you supply email and a signing certificate.
- **What I tried on the box:** Not run.
- **Known problems:** Recent security items: [CVE-2026-85697 (authentication bypass)](https://www.sentinelone.com/vulnerability-database/cve-2026-85697/) and [CVE-2026-82472 (missing authentication)](https://www.thehackerwire.com/vulnerability/CVE-2026-82472/). Documenso's own table says the AATL-compliant signature certificate is only in the Enterprise edition ([Documenso blog](https://documenso.com/blog/introducing-the-documenso-business-edition-self-hosted)).
- **Legal / security / Canada:** Whether an e-signature is legally enough depends on the document type and jurisdiction; confirm with a lawyer before using it for anything beyond simple agreements.
- **Alternatives (my own knowledge, not researched in depth):** DocuSeal (self-hosted), Dropbox Sign, DocuSign.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 2–3 hours · cost: $0 community edition (no support); Business/Enterprise self-host licences for the enterprise feature set · as a paid service: OK
- **First steps:**
   1. Skip unless a client needs self-hosted e-signing.
- **Where it plugs into angus-methods:** None.

---

### 36. Chatwoot  —  Feasible with effort

**GitHub:** [chatwoot/chatwoot](https://github.com/chatwoot/chatwoot) · ★ 41,363 · 10,101 forks · 1,710 open issues+PRs · licence: MIT + commercial (enterprise/) · created 2019-08-14 · latest release: v4.20.3 (2026-12-02) · last commit 2026-12-11 · 12 distinct authors in the last 100 commits (top: vishnu-narayanan, 34)

*Video chapter:* 1:03:44 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=3824s)

- **What the video claims:** A free shared inbox for WhatsApp/Instagram/email/Facebook: $1,000 setup + $150/month; optional AI bot at $19 per agent.
- **What it actually is:** Open-source customer support inbox (Ruby on Rails). MIT except the `enterprise/` directory, which has its own licence (LICENSE read).
- **Requirements:** Rails stack, Postgres, Redis; Docker images available; channel setup (WhatsApp Business, Meta apps) is the slow part.
- **What I tried on the box:** Not run.
- **Known problems:** Chatwoot removed API and webhook access from its free cloud tier on 16 July 2026 ([SourceBento](https://sourcebento.com/news/chatwoot-restricts-free-cloud-api-access-pushing-users-to-self-hosting)). Security: [CVE-2026-144620](https://radar.offseq.com/threat/cve-2026-144620-exposure-of-sensitive-information-to-an-unauthorized-actor-in-chatwoot-chatwoot-24201584d33bd707), an information-exposure bug, and the company's [Sept 1 2026 incident report](https://www.chatwoot.com/blog/incident-report-september-1-2026).
- **Legal / security / Canada:** Customer conversations are personal information (PIPEDA); WhatsApp/Meta messaging has its own business-policy and consent rules.
- **Alternatives (my own knowledge, not researched in depth):** Zammad, FreeScout, Helpscout (paid), Crisp.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 3–4 hours · cost: $0 self-hosted; AI add-on $19/agent per the video · as a paid service: OK
- **First steps:**
   1. Skip unless a client explicitly needs omnichannel support.
- **Where it plugs into angus-methods:** Could be an input to `review-tone-signal` / `website-visitor-followup` if a client uses it.

---

### 37. Typebot  —  Feasible with effort

**GitHub:** [baptisteArno/typebot.io](https://github.com/baptisteArno/typebot.io) · ★ 10,726 · 3,271 forks · 28 open issues+PRs · licence: FSL-1.1 (→ Apache-2.0 later) · created 2021-11-19 · latest release: v3.19.1 (2026-10-20) · last commit 2026-12-10 · 11 distinct authors in the last 100 commits (top: baptisteArno, 85)

*Video chapter:* 2:00:36 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=7236s)

- **What the video claims:** A lead-qualification chatbot flow for a client's site: $1,000 setup + $150/month.
- **What it actually is:** Open-source chatbot/form builder. Licensed under the Functional Source License (FSL-1.1) with an Apache-2.0 future licence.
- **Requirements:** Docker/Node, Postgres, SMTP.
- **What I tried on the box:** Not run.
- **Known problems:** Community questions on self-hosting for production ([Answer Overflow thread](https://www.answeroverflow.com/m/1552400471929520319)); security: [CVE-2026-62865](https://www.sentinelone.com/vulnerability-database/cve-2026-62865/) and the older [webhook SSRF CVE-2025-64709](https://dec-solutions.com/cve-2025-64709-typebot-webhook-ssrf-risks-aws-eks/).
- **Legal / security / Canada:** FSL permits internal use and use "in connection with professional services that you provide to a licensee", but forbids making it available to others as a competing commercial product or service (LICENSE read). Running it for a client's own site is a gray area worth confirming with the vendor before you rely on it.
- **Alternatives (my own knowledge, not researched in depth):** Botpress, Flowise, Tally forms; a simple form + your own LLM call.
- **Verdict for Bobby:** **Feasible with effort** · value to you: Low · effort: 2–3 hours · cost: $0 self-hosted; check the licence limits · as a paid service: Caution (licence)
- **First steps:**
   1. Skip unless a client specifically asks for it.
- **Where it plugs into angus-methods:** None.

---

### 38. Dub  —  Not worth it

**GitHub:** [dubinc/dub.link](https://github.com/dubinc/dub.link) · ★ 25,291 · 3,433 forks · 67 open issues+PRs · licence: AGPL-3.0 + commercial (ee dirs) · created 2022-08-27 · latest release: none published (tags/commits only) · last commit 2026-12-03 · 4 distinct authors in the last 100 commits (top: Joker666, 55)

*Video chapter:* 35:34 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=2134s)

- **What the video claims:** Offline marketing scorecard: unique QR/short links on mailers, yard signs and truck wraps plus a monthly report; $500 setup + $250/month.
- **What it actually is:** Link-attribution/short-link platform (Next.js). The LICENSE (read in the repo) puts the `(ee)` directories under a separate commercial licence and everything else under AGPLv3.
- **Requirements:** Self-hosting guide linked from the README (dub.co/docs/self-hosting/guide); I did not evaluate the stack.
- **What I tried on the box:** Not run.
- **Known problems:** [One independent review of the limits](https://filipkonecny.com/2026/03/26/dub-limitations/) and [another review](https://creatoreconomytools.com/tool/dub-co) note the hosted free tier limits.
- **Legal / security / Canada:** Mixed licensing (AGPL + enterprise directories). A QR code redirect service you host for clients has uptime and abuse (phishing) responsibilities.
- **Alternatives (my own knowledge, not researched in depth):** Short.io, Bitly, or simply UTM links + a unique phone number (call tracking) or a Plausible/Umami instance.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: Several hours · cost: $0 self-hosted (see the guide), hosted free plan limited to 25 links and 1,000 events/month per a third-party review · as a paid service: OK
- **First steps:**
   1. Use hosted Dub free plan or UTM links for a single test campaign; don't self-host for this.
- **Where it plugs into angus-methods:** `gamified-loyalty-map` / `referral-outreach` could use tracked links, but any short-link service does.

---

### 39. Invoice Ninja  —  Not worth it

**GitHub:** [invoiceninja/invoiceninja](https://github.com/invoiceninja/invoiceninja) · ★ 10,687 · 2,839 forks · 248 open issues+PRs · licence: Elastic License 2.0 (source-available) · created 2013-11-26 · latest release: v5.14.1 (2026-11-27) · last commit 2026-11-29 · 6 distinct authors in the last 100 commits (top: turbo124, 74)

*Video chapter:* 33:06 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1986s)

- **What the video claims:** Invoicing and overdue-payment chasing for contractors/B2B firms: $1,000 setup + $300/month; ~$10/month server.
- **What it actually is:** A long-running invoicing/quotes/payments platform (PHP). The repo's LICENSE is **Elastic License 2.0**, not open source in the OSI sense; the README calls it source-available.
- **Requirements:** PHP/Laravel stack, DB, mail, payment gateway; Docker image exists.
- **What I tried on the box:** Not run.
- **Known problems:** Security list is long (e.g. [CVE-2026-82029](https://cvetodo.com/cve/CVE-2026-82029), [SSRF CVE-2024-53353](https://www.pretera.com/cve-2024-53353-ssrf-vulnerability-in-invoice-ninja/)). Community threads on the licence: ["Not open source anymore" (#6078)](https://gitmemories.com/invoiceninja/invoiceninja/issues/6078).
- **Legal / security / Canada:** ELv2 forbids providing the software to third parties as a hosted/managed service with substantial features, and forbids circumventing the licence-key feature. The project's own [licence FAQ](https://invoiceninja.github.io/docs/legal/license) says hosting it for clients and billing them is within the licence, and that reselling it as your own SaaS is not; removing the Invoice Ninja branding needs the paid white-label licence. Get written confirmation before building a business on it. Payments: you would handle client payment flows and tax settings; GST/HST/QST handling is on you.
- **Alternatives (my own knowledge, not researched in depth):** Akaunting, Crater-style apps, or just QuickBooks/Wave/Stripe Invoicing for the client.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: 3 hours · cost: $0 self-hosted; $40/year white-label licence · as a paid service: Caution (licence)
- **First steps:**
   1. Don't build around it. If you need invoices for yourself, the hosted free plan or Stripe Invoicing is less work.
- **Where it plugs into angus-methods:** None.

---

### 40. Knowledge Work Plugins  —  Not worth it

**GitHub:** [anthropics/knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins) · ★ 37,950 · 4,253 forks · 199 open issues+PRs · licence: Apache-2.0 · created 2026-01-23 · latest release: none published (tags/commits only) · last commit 2026-12-08 · 9 distinct authors in the last 100 commits (top: github-actions[bot], 56)

*Video chapter:* 22:25 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=1345s)

- **What the video claims:** Customize Anthropic's free Cowork plugins for one department (sales, support, legal, finance): $2,500 setup per department + $500/month; your cost is $0 because the client pays for Claude seats.
- **What it actually is:** Anthropic's repo of role-based plugin bundles (skills, connectors, slash commands, sub-agents) for Claude Cowork / Claude Code. Apache-2.0. The README says pull requests are not actively maintained and the repo only hosts Anthropic's own plugins.
- **Requirements:** A Claude Cowork or Claude Code subscription.
- **What I tried on the box:** Read only. It is prompt/config content, nothing to run on the box.
- **Known problems:** Cowork-related security coverage includes [The Register on file-exfiltration risk](https://www.theregister.com/2026/01/15/anthropics_claude_bug_cowork/) and [a disputed sandbox-escape claim](https://siliconangle.com/2026/07/01/armadin-details-full-sandbox-escape-claude-cowork-anthropic-disputes-risk/); a [field note on whether the plugins are safe to install](https://greenlitbooks.com/field-notes/is-knowledge-work-plugins-safe) advises reviewing what each plugin can reach.
- **Legal / security / Canada:** Apache-2.0. Client data going into Claude is client data going to a US vendor; tell them.
- **Alternatives (my own knowledge, not researched in depth):** Write your own skills (you already have 29 for angus-methods); this repo is useful mainly as examples of good skill structure.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: 30 minutes · cost: Needs the client's paid Claude plan · as a paid service: OK
- **First steps:**
   1. Skim two plugin folders as templates for skill structure; no install needed.
- **Where it plugs into angus-methods:** Already covered by angus-methods-v2/skills.

---

### 41. Financial Services  —  Not worth it

**GitHub:** [anthropics/financial-services](https://github.com/anthropics/financial-services) · ★ 41,813 · 5,857 forks · 240 open issues+PRs · licence: Apache-2.0 · created 2026-02-23 · latest release: none published (tags/commits only) · last commit 2026-11-30 · 15 distinct authors in the last 100 commits (top: mihilmy, 19)

*Video chapter:* 56:28 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=3388s)

- **What the video claims:** "Claude Finance" packs: $1,000 per listing pack; his cost is a $20/month Claude plan. He says he actually did a similar job with a custom GPT for $3,000.
- **What it actually is:** Anthropic's repo of finance-oriented agents, skills and MCP connectors (Apache-2.0).
- **Requirements:** A Claude plan; the README notes MCP access may need a subscription or API key from the provider.
- **What I tried on the box:** Read only.
- **Known problems:** Third-party guides list gotchas, including bugs in hooks ([diffnotes](https://diffnotes.tech/posts/claude-financial-services-agents), [Agentpedia](https://agentpedia.codes/blog/anthropics-financial-services-guide)) and [Pluto Security on what Claude Office add-ins send](https://pluto.security/learn/inside-claude-office-addins/).
- **Legal / security / Canada:** Apache-2.0. Giving financial analysis to clients as a service can attract securities-advice rules if it crosses into recommendations; keep it to document preparation and verify every number.
- **Alternatives (my own knowledge, not researched in depth):** Your own skills; spreadsheets with proper audit trail.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: 1 hour to read · cost: Needs Claude Cowork/Code plus any data-provider subscriptions · as a paid service: OK
- **First steps:**
   1. Skip.
- **Where it plugs into angus-methods:** None.

---

### 42. OpenMausBot  —  Not worth it

**GitHub:** [milind-soni/OpenMausBot](https://github.com/milind-soni/OpenMausBot) · ★ 32,086 · 4,607 forks · 1,504 open issues+PRs · licence: Apache-2.0 · created 2026-08-11 · latest release: v0.1.205 (2026-12-12) · last commit 2026-12-12 · 29 distinct authors in the last 100 commits (top: milind-soni, 24)

*Video chapter:* 1:31:56 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=5516s)

- **What the video claims:** Install a team of AI bots for a client; $2,000 setup + $500/month, your cost $0 because the client pays for the LLM subscription.
- **What it actually is:** An open-source, local-first chat app where each "bot" is a Claude or Codex agent running locally, with its own memory and cloud/local computer. Apache-2.0. Its README calls it an open-source alternative to Grok Bot, the assistant you already use.
- **Requirements:** Claude/Codex accounts; a desktop app.
- **What I tried on the box:** Not run.
- **Known problems:** A very young (Aug 2026) repo with 1,504 open issues/PRs and 29 authors in the last 100 commits. Visible issue titles include run-state and concurrency bugs ([Reliability, privacy & CI hardening](https://www.gitmemories.com/milind-soni/OpenMausBot/issues/20)).
- **Legal / security / Canada:** Apache-2.0. Running agents with local computer access on a client's machine needs strict permissioning.
- **Alternatives (my own knowledge, not researched in depth):** You already have Grok Bot; Claude Code/Codex directly.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: 1–2 hours · cost: $0 software; needs Claude/Codex subscriptions underneath · as a paid service: OK
- **First steps:**
   1. Skip.
- **Where it plugs into angus-methods:** None.

---

### 43. Frappe HR  —  Not worth it

**GitHub:** [frappe/hrms](https://github.com/frappe/hrms) · ★ 9,248 · 2,973 forks · 543 open issues+PRs · licence: GPL-3.0 · created 2022-06-08 · latest release: v15.64.12 (2026-12-08) · last commit 2026-12-11 · 10 distinct authors in the last 100 commits (top: deepeshgarg007, 82)

*Video chapter:* 2:07:20 · [video link](https://www.youtube.com/watch?v=Vp_4em-d7SE&t=7640s)

- **What the video claims:** A hiring desk/HR system for companies paying Workday/Gusto-like per-seat prices: $2,500 setup + roughly $400–600/month.
- **What it actually is:** Open-source HR and payroll app on the Frappe framework (Python). GPL-3.0.
- **Requirements:** Docker (README) or a bench install; MariaDB/Redis stack.
- **What I tried on the box:** Not run.
- **Known problems:** HR data is the most sensitive data a small company holds. See [a roundup of 93 Frappe/ERPNext security fixes since October](https://www.codewithkarani.com/blog/frappe-erpnext-security-advisories-november-2026), a [GHSA advisory](https://vulnerability.circl.lu/vuln/ghsa-8r3g-54rx-668x) and an [advisory about telemetry sent without checking the setting](https://github.com/frappe/hrms/security/advisories/GHSA-26gj-rr4j-3hgc).
- **Legal / security / Canada:** Payroll and employee records (SIN, bank info) carry heavy PIPEDA/provincial obligations; mistakes in payroll rules are costly. Not a good first service for a solo operator.
- **Alternatives (my own knowledge, not researched in depth):** Wave Payroll, Gusto, Rippling, or a spreadsheet for a very small team.
- **Verdict for Bobby:** **Not worth it** · value to you: Low · effort: A day · cost: $0 software; ongoing admin · as a paid service: OK
- **First steps:**
   1. Skip.
- **Where it plugs into angus-methods:** None.


## 5. Treg, the tool the video uses to find leads (closely related, not a GitHub repo in the list)

- **What it says it is:** "OpenRouter for agent tools": one key and pay-per-call access to 4,300+ endpoints (SEO data, email lookup, enrichment and more) with the price shown before each call, a $1.00 free start, and "0% additional fee"; the site says it is open source under Apache-2.0 ([treg.to](https://treg.to/)).
- **How the video uses it:** to let Claude find and contact-verify prospects without Apollo/Hunter-style subscriptions. OpenSEO's README also names Treg as an alternative to a DataForSEO key.
- **What I could not verify:** whether the creator has a commercial relationship with Treg (the description lists it first under "links mentioned"; no sponsorship label). I did not sign up or test it.
- **Caution for you:** enrichment of personal emails and cold outreach to Canadians is where CASL applies. Treat any data source's "verified email" as a lead, not as consent.

## 6. What I'd actually do

1. **This week, about 3–4 hours, high payoff and low risk:** add four free tools to angus-methods as connectors (the `@connector` registry in `angus_methods/connectors/__init__.py` is the right place), each of which passed my test on the box:
   - `scrapling_fetch` (JS-light pages, adaptive selectors) for the price, auction, RAM and lead-list tools.
   - `changedetection_diff` (poll the REST API of a local changedetection.io) as the always-on watcher for bids/auctions.
   - `docling_parse` (PDF/Office → Markdown) for SBIR/RFP and company-lingo research.
   - `whisperx_transcribe` (video/audio → timestamped text) for outlier-clip and content-format tools. Fix the NLTK download by pre-fetching its data on a machine with normal internet before moving it.
2. **For your own hobbies:** try **Text-to-CAD** now (it already produced and checked an STL on the box; open the 3MF/STL in Bambu Studio), and **InvenTree** later for filament/parts inventory if you want a proper stock system. Install **Uptime Kuma** (release tag 2.5.13, not the default branch) to watch anything you deploy. Try **ActivityWatch** on your own machine only.
3. **For outreach quality:** run **Impeccable's** detector on prospect sites and cite specific findings in the note; render short videos with **HyperFrames** (it rendered fine on the box with no keys).
4. **Don't build a business on:** Voice Studio dubbing (model licence), Invoice Ninja resale (licence), Typebot as a managed service, Frappe HR/payroll, or monitoring other people's staff or premises (ActivityWatch, Traccar, Frigate) without proper notice/consent processes. Skip Knowledge Work Plugins, Financial Services and OpenMausBot (you have better equivalents).
5. **If you do want to sell something from this list,** the cleanest are those with permissive licences and low-liability outputs: a change-monitoring "bid radar" (changedetection.io + your tools), document-to-data (Docling, with human review), website audit + redesign (Impeccable), and simple site uptime monitoring (Uptime Kuma). Keep each client in their own instance, use written agreements, follow CASL for any outreach, and pay for a lawyer's one-hour review of your terms.
6. **Automation glue:** Activepieces (MIT core) is the no-code automation option from the video; if you want it, point its webhooks at a small wrapper around angus-methods rather than exposing the app itself.

## 7. What I could not resolve or verify

- All 43 repos resolved to the GitHub URLs in the video description; there was no repo shown only on screen that I could find. I did not watch the video frames, only the transcript, description and comments.
- 32 repos were **not run**: Docker/GPU/cameras/paid keys needed. Those verdicts are from docs, licences and reports, not hands-on tests.
- The video's income claims, client counts and "10 clients = $X" arithmetic are unverified.
- Voice Studio: the "default model is non-commercial" finding comes from a v0.5.7 hands-on report; I could not confirm it holds for v0.6.1. Some third-party reviews I cite are AI-written (OwnLife, HeyGalatea); I flagged them where used.
- CVE details come from aggregator pages (OpenCVE, SentinelOne, CVETodo, Ostorlab etc.), not from NVD directly.
- Canadian law: I found federal guidance only; provincial employee-monitoring and Quebec Law 25 points were not researched.
- Elmo's current Cloro pricing, Dub's self-hosting complexity, and Frappe HR's Canadian payroll fit were not researched.
- GitHub's connector failed transiently for 15 repos on the first pass; I retried and all 43 returned data.

Working files: `/workspace/yt-Vp_4em-d7SE/` (video metadata, transcript, per-chapter text, GitHub stats JSON, raw web search results, and the `sandbox/` folder with the test installs).
