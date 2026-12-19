# The daily Roll-Up Radar run, from a fresh machine

This guide takes you from a computer that has never seen getem to a radar that runs on its
own every day, keeps its record honest, and tells you when something is wrong. You do not
need to be a developer. You need a terminal, about 20 minutes, and an internet connection.

**Read this first, honestly:** getem was built in a sandbox that could not reach the live
sources (WhoisDS, RDAP, SEC EDGAR, Cert Spotter). Every part of the daily job is tested
against stand-in servers that copy the public formats, but **nothing has run against the
real sources yet**. Your first live run is that test. The
[first live run checklist](#9-first-live-run-checklist) at the end says exactly what to look
at.

The radar is a research aid. It is not financial or investment advice, it never contacts
anyone, and it never tries to find out who is behind a domain.

Contents

1. [Install](#1-install)
2. [Tell the SEC who you are: GETEM_CONTACT](#2-tell-the-sec-who-you-are-getem_contact)
3. [First live run](#3-first-live-run)
4. [Healthy and unhealthy runs](#4-healthy-and-unhealthy-runs)
5. [Run it every day: cron, systemd or launchd](#5-run-it-every-day)
6. [Where everything is kept, and backups](#6-where-everything-is-kept-and-backups)
7. [Missed days, catch-up and replay](#7-missed-days-catch-up-and-replay)
8. [Recording outcomes, the scoreboard and the weekly brief](#8-recording-outcomes-the-scoreboard-and-the-weekly-brief)
9. [First live run checklist](#9-first-live-run-checklist)

---

## 1. Install

You need Python 3.10 or newer (`python3 --version`). On macOS, install it from python.org
or with Homebrew (`brew install python`). On Linux it is usually already there.

```bash
cd ~                                   # the guide assumes the checkout is ~/getem
git clone <your copy of the getem repository> getem
cd ~/getem
python3 -m venv .venv
. .venv/bin/activate                   # do this in every new terminal before using getem
pip install -e .
getem doctor
```

`getem doctor` starts with a short **Roll-Up Radar readiness** block. On a fresh machine it
looks like this (`[ok]` good, `[!!]` needs attention, `[--]` nothing yet):

```text
Roll-Up Radar (pe-rollup-radar) readiness
  [!!] GETEM_CONTACT is not set: Form D lookups and the filing-first search are skipped ("not checked"), so scores stay low
  [--] no live feed day captured yet (the first real run is: getem watch pe-rollup-radar)
  [--] no radar run stored yet
  [ok] data folder permissions: owner-only
  [--] Ollama is not running: the scan and scores are unaffected; only the optional summary is a placeholder (mock)
  data folder: /home/you/.local/share/getem
  next: export GETEM_CONTACT="Your Name you@example.com"  then  getem watch pe-rollup-radar
```

**Ollama is optional.** The radar's scan, its public-record checks and its 1-10 score are
plain code and need no AI model. A model only writes one optional summary paragraph. With
Ollama not running, that paragraph is a placeholder and the report says "DRY RUN" about the
summary; everything else is real. If you want the paragraph: install
[Ollama](https://ollama.com), then `ollama serve` and `ollama pull qwen3`.

Want to see what a run looks like before going live? This uses a 198-line sample list that
ships with getem, needs no network, and is clearly marked **SAMPLE DATA**:

```bash
getem watch pe-rollup-radar --offline
```

Its one flagged name scores low because nothing was checked offline. That is expected.

## 2. Tell the SEC who you are: GETEM_CONTACT

The SEC asks every automated client for a real name and email in its User-Agent. getem
sends this only to `sec.gov` and `efts.sec.gov`, never to any other site. Without it,
getem does not call the SEC at all: the Form D column says "not checked" and scores stay low.

For your terminal:

```bash
export GETEM_CONTACT="Your Name you@example.com"
```

For the scheduled job (section 5), put it in a private settings file instead:

```bash
mkdir -p ~/.config/getem
cp ~/getem/integrations/schedule/daily.env.example ~/.config/getem/daily.env
chmod 600 ~/.config/getem/daily.env
nano ~/.config/getem/daily.env          # put your real name and email on the GETEM_CONTACT line
```

## 3. First live run

```bash
cd ~/getem && . .venv/bin/activate
export GETEM_CONTACT="Your Name you@example.com"
getem watch pe-rollup-radar
echo "exit code: $?"
```

What it does, in order:

1. Works out which feed days are missing (yesterday, UTC, and up to 7 days back) and
   downloads each from WhoisDS, oldest first, one polite download per day. Each day's raw
   list is kept in the archive (section 6).
2. Keeps `.com` names where a trade word meets a platform word ("...roofing group",
   "...home services") and lists every near miss with the reason.
3. Checks up to 25 flagged names a day against RDAP (registration date and registrar only),
   the website (live? parked?), certificate logs, and SEC Form D filings. Also searches
   recent Form D filings by trade words ("filing-first").
4. Scores each name 1-10 in code with a reason per point, and stores everything.

Then run the Form D re-check, which looks for a Form D filed *after* a name was first seen
(this is how lead time is measured):

```bash
getem recheck pe-rollup-radar
```

The first live run can take a few minutes. Then look at what it found:

```bash
getem history pe-rollup-radar            # runs, top signals, trades by week
getem signals pe-rollup-radar --min-score 5
getem watch pe-rollup-radar --gaps       # the feed ledger: every day captured, or a gap and why
```

Or in the browser: `getem serve`, open the one-time login link it prints, and go to
**Roll-Up Radar**. That page also has a short **Run today's radar** form.

Now go through the [first live run checklist](#9-first-live-run-checklist).

## 4. Healthy and unhealthy runs

Every command ends with an exit code. The scheduled job (section 5) passes on the worst one.

| Exit | Meaning | What you do |
|---|---|---|
| **0** | Healthy. The feed was read and every required source answered. | Nothing. |
| **5** | Partial. It ran and stored what it could, but a feed day is a **gap** or a source was down. | Read the lines in capitals (below). Usually it fixes itself on the next run. If the same gap stays for 2-3 days, follow the checklist. |
| **1** | Error. Something failed or could not be saved (disk full, unreadable data folder...). | Read the `error:` line. Fix it and run again. |
| 2 | Setup problem (unknown command, bad setting). | Read the `error:` line. |
| 3 / 4 | Blocked by a safety check / invalid input. Not expected from the daily job. | Read the message; do not work around a block. |

A healthy run looks like this (the numbers here are made up for the example):

```text
[ok] pe-rollup-radar run run_… at 2026-12-20T08:31:02+00:00: 2 signal(s) stored
day 2026-12-19: captured — run run_… [ok], 2 signal(s), downloaded
feed: nrd_feed for 2026-12-19, 14873 names scanned, 2 flagged
SCORE  KEY                         TRADE    FIRST SEEN
6      …                           roofing  2026-12-19
```

The words that mean "look at me":

- **`LIVE FEED FAILED`** — the day's list could not be downloaded. Nothing is scanned for
  that day, the bundled sample is *never* used in its place, and the day is recorded as a
  **GAP**. The next run tries it again while the free list still has it.
- **`GAP` / `GAPS (unrecovered, last 7 day(s))`** — feed days with no captured list. A gap
  that is later fetched becomes `recovered`. A gap older than the free list's window stays
  a permanent gap in the record, visibly.
- **`SOURCES DOWN`** / **`SOURCE DOWN: …`** — RDAP, the website check or the SEC did not
  answer. Those checks say "not checked" (0 points, never a guess). A later run with real
  answers fills them in; a run with missing answers never lowers a stored score.
- **`SAMPLE DATA`** — the run used the bundled sample, not the live feed. Fine for a demo,
  wrong for the daily job (it means `--offline` is set somewhere).
- **`REPLAY`** — an old, kept list scanned again on purpose (section 7). Labelled so it is
  never mistaken for a live capture.
- **`RAW LIST NOT ARCHIVED`** / **`NEAR MISSES NOT ARCHIVED`** — the scan ran, but the
  day's list could not be kept (disk full? permissions?). That day cannot be replayed later.
- **`DRY RUN`** — only the optional summary paragraph is a placeholder because no local
  model is running. Not a problem for the radar.

An unhealthy run, for comparison:

```text
note: step 'feed' is missing: LIVE FEED FAILED (…)
[partial] pe-rollup-radar run run_… : 0 signal(s) stored
day 2026-12-19: GAP — run run_… [partial], 0 signal(s) — LIVE FEED FAILED (…)
GAPS (unrecovered, last 7 day(s)): 2026-12-19
feed: MISSING — LIVE FEED FAILED (…)
```

`getem doctor` sums it up at any time: last captured day, gaps, whether GETEM_CONTACT is set,
and file permissions.

## 5. Run it every day

The daily job is two commands: `getem watch pe-rollup-radar` (feed, with catch-up) and then
`getem recheck pe-rollup-radar` (Form D filed later). The script
`integrations/schedule/getem-daily.sh` runs both, reads `~/.config/getem/daily.env`, writes a
log per day to `<data folder>/logs/daily-YYYY-MM-DD.log`, and exits with the worst of the
two codes (0, 5 or 1). Pick **one** of the three schedulers below.

Which time? WhoisDS publishes each day's list some time after that UTC day ends; the exact
time was not verified. The examples run at 08:30 machine time. If a run is too early, the
day becomes a gap and the next day's run fetches it, so the time is not critical.

Try the script by hand first:

```bash
~/getem/integrations/schedule/getem-daily.sh; echo "exit code: $?"
```

### Linux or macOS: cron

```bash
crontab -e
```

Add this line (change the path if your checkout is not `~/getem`):

```cron
30 8 * * * $HOME/getem/integrations/schedule/getem-daily.sh >/dev/null 2>&1
```

cron does not run while the computer is off. getem's catch-up fetches the missed days on the
next run, as long as the free list still has them (it keeps only a few days).

### Linux: systemd user timer (recommended on Linux)

Runs as you, no `sudo`. `Persistent=true` runs a missed job after the next boot.

```bash
mkdir -p ~/.config/systemd/user
cp ~/getem/integrations/schedule/getem-daily.service ~/getem/integrations/schedule/getem-daily.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now getem-daily.timer
loginctl enable-linger "$USER"            # keep running when you are logged out
systemctl --user list-timers getem-daily.timer
```

`~/.config/systemd/user/getem-daily.service` (as shipped; change the `ExecStart` path if
your checkout is not `~/getem`):

```ini
[Unit]
Description=getem daily Roll-Up Radar (feed run with catch-up, then Form D re-check)
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=%h/getem/integrations/schedule/getem-daily.sh
Nice=10
TimeoutStartSec=2h
```

`~/.config/systemd/user/getem-daily.timer`:

```ini
[Unit]
Description=Run the getem daily Roll-Up Radar job every day

[Timer]
OnCalendar=*-*-* 08:30:00
Persistent=true
RandomizedDelaySec=10min

[Install]
WantedBy=timers.target
```

Check on it: `journalctl --user -u getem-daily -n 50`. Exit 5 shows the unit as
**failed** on purpose, so `systemctl --user --failed` tells you to look.

### macOS: launchd

```bash
cp ~/getem/integrations/schedule/com.getem.daily.plist ~/Library/LaunchAgents/
nano ~/Library/LaunchAgents/com.getem.daily.plist      # replace YOUR_USER (three places)
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.getem.daily.plist
launchctl kickstart gui/$(id -u)/com.getem.daily        # run it once now
tail -n 40 ~/Library/Logs/getem-daily.log
```

The file, as shipped:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.getem.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>/Users/YOUR_USER/getem/integrations/schedule/getem-daily.sh</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>8</integer>
    <key>Minute</key>
    <integer>30</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/Users/YOUR_USER/Library/Logs/getem-daily.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/YOUR_USER/Library/Logs/getem-daily.log</string>
  <key>ProcessType</key>
  <string>Background</string>
</dict>
</plist>
```

If the Mac is asleep at 08:30 the job runs when it wakes. To remove it:
`launchctl bootout gui/$(id -u)/com.getem.daily`.

### Or keep one process running

`getem watch pe-rollup-radar --every 24` repeats every 24 hours in the foreground and
survives a failed run. It does not run the re-check; a scheduler is the better choice.

## 6. Where everything is kept, and backups

Everything lives in one data folder, readable only by you (folders 0700, files 0600;
`getem doctor` warns when that is not so):

| What | Where (default) |
|---|---|
| Data folder (`GETEM_HOME`) | `~/.local/share/getem` (also on macOS) |
| Database: runs, signals, evidence, score history, outcomes | `<data folder>/getem.db` (SQLite; `GETEM_DB` moves it) |
| Feed archive: each day's raw list | `<data folder>/feeds/nrd/<YYYY-MM-DD>.txt.gz` |
| Each day's full near-miss list with reasons | `<data folder>/feeds/nrd/<YYYY-MM-DD>.near.json.gz` |
| Archive index (count and checksum per day) | `<data folder>/feeds/nrd/manifest.json` |
| Gap ledger (every expected day) | `<data folder>/feeds/nrd/ledger.json` |
| Daily job logs | `<data folder>/logs/daily-<YYYY-MM-DD>.log` |
| API token for scripts and webhooks | `<data folder>/api_token` (keep it private) |
| Download and model cache (safe to delete) | `~/.cache/getem` |

**Back up** the database and the feed archive. The archive matters: the free list keeps
only a few days, so a kept day is the only copy you will ever have. A safe copy of the
database while the job may be running uses SQLite's own backup (no extra tools):

```bash
D="${GETEM_HOME:-$HOME/.local/share/getem}"; B=~/getem-backup/$(date +%F); mkdir -p "$B"
python3 -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close()" "$D/getem.db" "$B/getem.db"
cp -a "$D/feeds" "$B/"
chmod -R go-rwx ~/getem-backup
```

Put that in the same scheduler once a week if you like. Restore = stop the job, copy the
files back, run `getem doctor`.

## 7. Missed days, catch-up and replay

- **Catch-up is automatic.** Each `getem watch pe-rollup-radar` looks back 7 days
  (`--lookback N` or `GETEM_NRD_LOOKBACK_DAYS`, at most 30) and fetches every day that is
  not captured yet, oldest first. The free list keeps only a few days (how many was not
  verified), so a computer that was off for longer than that leaves permanent gaps. They
  stay visible in the ledger; they are never filled with made-up data.
- **See the record:** `getem watch pe-rollup-radar --gaps` (add `--json` for scripts). Exit
  5 while a recent day is an unrecovered gap.
- **Replay** scans kept or old dated lists again, fully offline, each as its own stored run
  dated with its feed day and labelled REPLAY. Use it after the keyword lists change, or to
  backtest a list you got elsewhere:

  ```bash
  getem watch pe-rollup-radar --replay 2026-12-17                 # one kept day
  getem watch pe-rollup-radar --replay 2026-12-01..2026-12-07     # a range of kept days
  getem watch pe-rollup-radar --replay all                        # every kept day
  getem watch pe-rollup-radar --replay ~/lists/nrd.txt.gz --feed-date 2026-11-30 [--keep]
  ```

  A replay never moves a signal's first-seen date later, never lowers a score without real
  checked evidence, and never changes a recorded outcome.

## 8. Recording outcomes, the scoreboard and the weekly brief

A signal is only useful if you later learn whether it was real. When a roll-up is
announced (press release, news, a deal database), record it with the date of the first
public announcement and a link that proves it:

```bash
getem signals pe-rollup-radar --min-score 5            # find the SIGNAL id
getem outcome sig_0123456789abcdef confirmed --date 2027-02-03 --proof https://example.com/press-release --note "platform launch"
getem outcome sig_0123456789abcdef false --note "a single shop"
getem signals --history sig_0123456789abcdef           # score history and outcome history (JSON)
```

getem works out the **lead time**: days from when the radar first saw the name to the
announcement. "Confirmed" without a proof link is allowed but marked unproven.

> **TO VERIFY AFTER MERGE (lead):** the commands in this box were being built by another
> worker at the same time as this guide and are described from their brief, not from
> running them. Check the flags against `getem brief --help`, `getem scoreboard --help` and
> `getem signals --help` and fix this box.
>
> - `getem scoreboard [--json]` — counts of pending, confirmed and false signals, lead times
>   (median and range), broken down by score and filter version. The **hit rate** (confirmed
>   ÷ decided) is **not shown until at least 20 signals are decided**; until then it says so
>   ("too few decided signals to show a rate (n of 20)"). That is on purpose: a rate from five
>   signals means nothing.
> - `getem brief [--week 2026-W51] [--format md|json] [-o FILE]` — the one-page weekly brief
>   in Markdown, built from the store without any model: which feed days of the week were
>   captured and which are gaps (so a thin week looks thin), new names ranked by score with
>   their reasons, what changed on older names (score up or down, a Form D filed later, an
>   outcome), filing-first finds, trades heating up against the previous ISO week, the
>   scoreboard, and the limits. Missing data shows as "—". An empty week is an honest
>   "nothing flagged" brief.
> - `getem signals --export csv|json [-o FILE]` — every signal in the fixed, versioned
>   export layout, for a spreadsheet.
> - In the browser: **Brief** and **Scoreboard** pages, gaps on the radar page, and outcome
>   recording with date and proof link on each signal.

How to read them: a high score is a lead to check, not a fact. Most flagged names are
ordinary single shops; the score and its reasons say why a name ranks where it does, and
"not checked" means a source did not answer, not that the answer was no.

## 9. First live run checklist

None of these could be checked in the build sandbox. Do them once, on the first day, and
note what you find (the owner wants to hear about anything that differs).

| # | What | How to check | What good looks like / what to do if not |
|---|---|---|---|
| 1 | **WhoisDS download address** | `getem watch pe-rollup-radar`, then `getem watch pe-rollup-radar --gaps` | Yesterday is `captured` with a name count in the thousands (one test day had about 15,000 new `.com` names). `LIVE FEED FAILED` with HTTP 404 or a page that is not a zip means the address scheme changed. getem uses `https://www.whoisds.com/whois-database/newly-registered-domains/<base64 of "YYYY-MM-DD.zip">/nrd`. Open https://www.whoisds.com/newly-registered-domains in a browser, copy a download link, and set `GETEM_NRD_URL` to a template with `{token}` (that base64 name) or `{date}` (YYYY-MM-DD). |
| 2 | **How many days WhoisDS keeps** | `getem watch pe-rollup-radar --lookback 10` once, then `--gaps` | Days older than the free window show as gaps with an HTTP error. Note how many days back were captured: that is your real catch-up limit. If the computer is off longer than that, those days are lost. |
| 3 | **RDAP (rdap.verisign.com)** | `getem signals pe-rollup-radar --format json` and look at a flagged name's evidence | A registration date and a registrar name, never a person. `SOURCE DOWN: rdap…` on every name means it is blocked or rate-limited. |
| 4 | **Website check** | Same evidence | Live / parked / no answer per name. A very new domain often has no site: that scores 0, not minus. |
| 5 | **SEC EDGAR full-text search** (`efts.sec.gov/LATEST/search-index`, form D) | `getem recheck pe-rollup-radar` and the run report's filings section | No `SOURCE DOWN: edgar…`. HTTP 403 from the SEC almost always means `GETEM_CONTACT` is missing or not a real name and email. Check that the answer still has `hits.hits[]._source` with `display_names`, `file_date`, `ciks` and `adsh`; if a query is refused as too long, report the query (getem keeps each name lookup to at most 6 short queries and the filing-first search to a capped number per run). |
| 6 | **Cert Spotter** (`api.certspotter.com`) | Run report, evidence step | Optional: its free tier is rate-limited. A failure here does not make the run partial. |
| 7 | **Ollama** (optional) | `ollama serve`, `ollama pull qwen3`, then `getem doctor` | `[ok] Ollama is running`. The next run's summary paragraph is real text, no DRY RUN tag. Not needed for the radar. |
| 8 | **Docker stack** (optional: changedetection.io, Activepieces) | `docker compose --env-file … -f integrations/docker-compose.yml up -d` (see `integrations/README.md`) | Not needed for the radar. It was only checked with `docker compose config`, never started. |
| 9 | **Browser login** | `getem serve`, open the printed link; later `getem login-link` for a new one | The link works once, within 5 minutes, and leaves you logged in for 12 hours. Every page needs the login; only `/api/health` is open. |
| 10 | **The schedule itself** | The day after you install it: `getem doctor` | `last captured feed day` is yesterday and there are no gaps. |

If something on this list fails and you cannot fix it with the hint, the run still stores
everything it could, says exactly what is missing, and tries again tomorrow.
