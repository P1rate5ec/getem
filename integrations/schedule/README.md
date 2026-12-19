# Scheduling the daily Roll-Up Radar

Files for running `getem watch pe-rollup-radar` and then `getem recheck pe-rollup-radar`
once a day without you. The step-by-step guide, with what healthy and unhealthy runs look
like, is [docs/DAILY_RUN.md](../../docs/DAILY_RUN.md).

| File | What it is |
|---|---|
| `getem-daily.sh` | The job: watch (with catch-up of missed days), then the Form D re-check. Reads `~/.config/getem/daily.env`, logs to `<GETEM_HOME>/logs/daily-<date>.log`, exits 0 (healthy), 5 (a gap or a source down) or 1 (error). |
| `daily.env.example` | Settings for the job. Copy to `~/.config/getem/daily.env`, `chmod 600`, set `GETEM_CONTACT`. |
| `crontab.example` | One cron line (Linux or macOS). |
| `getem-daily.service`, `getem-daily.timer` | systemd user service and timer (Linux). |
| `com.getem.daily.plist` | launchd agent (macOS). |

All of them assume the checkout is `~/getem` with its virtualenv in `~/getem/.venv`. Change
the paths if yours differ, or set `GETEM_BIN` in `daily.env`.

Status: the script was run by hand in the build sandbox against a temporary data folder
with the network switched off (it reported the gap and exited 5, as it should). The cron,
systemd and launchd files were written from each tool's documentation and were not
installed on a real machine.
