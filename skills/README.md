# getem skills

30 self-contained skills, one folder per method: the flagship #30 Roll-Up Radar (`pe-rollup-radar`)
plus 29 earlier methods from the source videos. Each folder has a `SKILL.md` (YAML frontmatter with `name` and `description`,
then goal, hard rules, quick path, inputs, manual path, output, caveats and references),
`references/` (evidence with sources, the exact prompts, the 2025-2026 landscape) and
`assets/example-input.json` (the same input as `examples/<slug>.json`). They need no code: any agent
or person can follow the manual path. The `getem` app in this repository automates the same
workflows (`getem run <slug> -i in.json`); by default it uses local Ollama if it is running and
otherwise a mock dry run, and it never needs a cloud key. `getem mcp` serves each `SKILL.md` to
agents through the `get_playbook` tool.

| Slug | Method | Verdict | Risk |
|---|---|---|---|
| `aerial-driveway-direct-mail` | Find dirty driveways from space | Useful with caveats | medium |
| `ai-search-visibility` | Get ChatGPT to recommend your product | Useful with caveats | medium |
| `angry-crowd-market-research` | The 'Black Rifle method': launch a brand off an angry crowd | Risky | high |
| `business-blindspot-coach` | Replace a $15K coaching programme with AI | Useful with caveats | medium |
| `celebrity-guest-pitch` | Bounty pages to book celebrities | Useful with caveats | medium |
| `closed-business-lead-list` | A closed Starbucks is a lead list | Useful with caveats | medium |
| `company-lingo-research` | Learn a company's internal lingo before you reach out | Useful with caveats | medium |
| `competitor-price-research` | Have a robot call competitors to learn their prices | Risky | high |
| `content-format-arbitrage` | Format arbitrage: predict the next content trend | Solid | low |
| `decision-outcome-engine` | Build a 'Palantir-lite' decision engine | Solid | low |
| `dying-app-replacement` | The 'foreclosure method': replace dying apps | Solid | low |
| `fact-mining-ad-copy` | The 'Mad Men method' for ads | Solid | low |
| `gamified-loyalty-map` | Gamified loyalty: the Prime 'treasure map' | Useful with caveats | medium |
| `government-bid-arbitrage` | Sell boring products to the government via SAM.gov | Overhyped | medium |
| `interior-layout-planner` | Copy an interior designer's taste with ElevenCreative (paid ad) | Useful with caveats | low |
| `jet-tracking-ma-signals` | Track CEOs' private jets to spot mergers | Overhyped | high |
| `local-business-site-outreach` | An agent that builds websites for local businesses | Overhyped | medium |
| `mastery-learning-curriculum` | Turn your saved videos into a mastery-learning course | Useful with caveats | low |
| `outlier-clip-analysis` | AI clipping that 'steals taste' | Overhyped | medium |
| `partner-ecosystem-targeting` | Partner your way into another company's customer list | Solid | low |
| `pe-rollup-radar` | Roll-Up Radar: spot private-equity roll-ups from new trade domain names | Useful with caveats | high |
| `platform-piggyback-growth` | Borrow another platform's users (the Airbnb–Craigslist play) | Solid | medium |
| `police-auction-arbitrage` | Flip police-auction goods using Marketplace demand data | Useful with caveats | medium |
| `ram-resale-arbitrage` | An AI 'RAM dealer' | Useful with caveats | low |
| `referral-outreach` | Vibe-code your job referrals | Solid | medium |
| `review-tone-signal` | Predict a brand's slump from review tone | Useful with caveats | medium |
| `sbir-award-research` | Use AI to win government seed funding (SBIR) | Useful with caveats | low |
| `value-based-followup` | Ryan Serhant's 'keep sending value' follow-up | Solid | medium |
| `video-edit-taste-book` | Give your AI video editor a 'taste book' | Useful with caveats | low |
| `website-visitor-followup` | Identify website visitors and email them automatically | Risky | high |

Verdict and risk are the values in each skill's frontmatter and in `getem list`.

Research aid only; not legal, tax or financial advice.
