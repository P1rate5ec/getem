# getem integrations (optional)

Two self-hosted helpers that pair well with getem. Neither is required, and getem
never starts them for you.

| Service | What it is for | UI (this machine only) | Licence |
|---|---|---|---|
| changedetection.io | Watches pages (tenders, auctions, listings) and keeps a change history. getem reads it with the `changedetection_diff` connector. | http://127.0.0.1:5000 | Apache-2.0 |
| Activepieces (community edition) | No-code flows that call getem's webhook on a schedule or on an event. | http://127.0.0.1:8080 | MIT outside its `ee` folders |

Postgres and Redis run only for Activepieces and publish no port at all.

Status: the compose file was checked with `docker compose config` and by reading it
against both projects' own compose files. It has not been started on the build machine.

## Start and stop

```bash
# 1. One-time: make a private settings file outside the repository.
cp integrations/env.example ~/.config/getem-integrations.env
chmod 600 ~/.config/getem-integrations.env
# Fill in the three values (the file tells you how to generate them).

# 2. Start
docker compose --env-file ~/.config/getem-integrations.env -f integrations/docker-compose.yml up -d

# Only one of them
docker compose --env-file ~/.config/getem-integrations.env -f integrations/docker-compose.yml up -d changedetection

# Status, logs
docker compose --env-file ~/.config/getem-integrations.env -f integrations/docker-compose.yml ps
docker compose --env-file ~/.config/getem-integrations.env -f integrations/docker-compose.yml logs -f activepieces

# Stop (data is kept in the named volumes)
docker compose --env-file ~/.config/getem-integrations.env -f integrations/docker-compose.yml down
```

`down -v` also deletes the volumes: your watches, flows and stored connections.

Needs Docker Compose v2. Activepieces wants about 2 vCPU and 4 GB RAM.
The first account you create in Activepieces becomes its administrator; there is no
default login. changedetection.io has no password until you set one under
Settings > General, so set one.

Pinned images (checked on Docker Hub on 2026-12-19): `dgtlmoon/changedetection.io:0.71.4`,
`activepieces/activepieces:0.95.0`, `pgvector/pgvector:0.8.0-pg14` and `redis:7.0.7`
(the last two are what Activepieces 0.95.0 pins in its own compose file). Both projects
ship security fixes often: read their release notes and raise the tags yourself.

## getem reads changedetection.io

getem runs on the host, so it reaches the watcher on loopback directly:

```bash
export GETEM_CHANGEDETECTION_URL=http://127.0.0.1:5000
export GETEM_CHANGEDETECTION_KEY=...   # changedetection.io: Settings > API
```

`getem doctor` lists the `changedetection_diff` connector. Without the URL the
connector reports itself unavailable and the step that wanted it is marked missing.

## Flows call getem

Start the API with `getem serve` (port 8765, 127.0.0.1 only). A flow sends:

```
POST http://127.0.0.1:8765/webhook/<method>
Authorization: Bearer <token>          # the token is in <GETEM_HOME>/api_token
Content-Type: application/json

{ ...the method's input... }           # or {"input": {...}, "offline": true, "dry_run": false}
```

The answer is always getem's result envelope. HTTP 200 means ok or partial, 400
invalid input, 403 blocked by a compliance check, 404 unknown method. Treat 403 as a
result to show a person, not as an error to retry.

Ready-made examples are in [`webhooks/`](webhooks/).

## Reaching getem from a container

getem listens on 127.0.0.1 only and refuses requests whose `Host` header is not a
loopback name. A container has its own loopback, so `http://127.0.0.1:8765` from
inside Activepieces does not reach the host. Do not "fix" this by binding getem to
0.0.0.0: that would put a tool that runs research and holds drafts on your network.
The safe choices, simplest first:

1. **Run the automation tool on the host, not in Docker.** For example n8n started
   with `npx n8n` and `N8N_LISTEN_ADDRESS=127.0.0.1`. Flows then call
   `http://127.0.0.1:8765` with nothing else to set up.
2. **Linux only: give the automation container the host's network**
   (`network_mode: host`). Its loopback is then the host's loopback. Published ports
   no longer apply, so the tool itself must be told to listen on 127.0.0.1 (n8n:
   `N8N_LISTEN_ADDRESS=127.0.0.1`). Do not do this with a tool that can only listen
   on every interface. This is why the bundled Activepieces is not set up this way.
3. **Keep the container on its bridge network and add a narrow forward on the host**
   that listens on the Docker bridge address only and passes to getem's loopback:

   ```bash
   GW=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')   # usually 172.17.0.1
   socat TCP-LISTEN:8765,bind=$GW,fork,reuseaddr TCP:127.0.0.1:8765
   # or, without socat:  ssh -N -L $GW:8765:127.0.0.1:8765 localhost
   ```

   The flow then calls `http://host.docker.internal:8765/webhook/<method>` and must
   also send the header `Host: 127.0.0.1:8765`, because getem rejects any other host
   name. Be clear about what this does: every container on that Docker bridge can now
   reach the port, and the bearer token is what stands between them and getem. Stop
   the forward when you are not using it. On Docker Desktop (macOS, Windows)
   `host.docker.internal` already reaches host loopback services, so only the `Host`
   header is needed.

Not verified here: whether Activepieces' HTTP step lets you override the `Host`
header, and whether it blocks private addresses by default. If it does not allow it,
use option 1 or 2 with n8n, or run flows on the host.
