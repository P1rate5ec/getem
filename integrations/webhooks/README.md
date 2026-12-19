# Webhook examples

All of them call the same route: `POST http://127.0.0.1:8765/webhook/<method>` with
`Authorization: Bearer <token>`. Start the API first with `getem serve`. The token is
the content of `<GETEM_HOME>/api_token` (default `~/.local/share/getem/api_token`).

| File | What it is |
|---|---|
| `curl-example.sh` | The call from a shell. Start here to check the API answers. |
| `payload-plain-input.json` | Body form 1: the method input itself (`government-bid-arbitrage`). |
| `payload-with-options.json` | Body form 2: `{"input": ..., "offline": true, "dry_run": true}`. |
| `n8n-getem-webhook.json` | n8n workflow: daily schedule, HTTP Request to getem, branch on the result status. |
| `activepieces-http-step.json` | Settings for an Activepieces "HTTP: Send request" step, with notes. |

Rules that hold for every flow:

- Keep the token in the tool's credential store (n8n "Header Auth" credential,
  Activepieces connection or flow variable). Do not paste it into a flow you export or share.
- HTTP 403 means a compliance check blocked the run. That is an answer for a person
  to read. Do not retry it and do not route around it.
- getem never sends anything. Outreach methods leave drafts in getem's approval
  queue; a flow may notify you that drafts are waiting, nothing more.
- From inside Docker, read "Reaching getem from a container" in `../README.md` first.

These files were written against the documented getem API and the tools' public
formats. They were not imported into a running n8n or Activepieces on the build machine.
