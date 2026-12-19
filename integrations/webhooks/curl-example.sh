#!/usr/bin/env sh
# Call getem's loopback webhook from a shell. Needs `getem serve` running.
#   sh integrations/webhooks/curl-example.sh [method] [payload.json]
set -eu

METHOD="${1:-government-bid-arbitrage}"
PAYLOAD="${2:-$(dirname "$0")/payload-with-options.json}"
GETEM_HOME="${GETEM_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/getem}"
TOKEN="$(cat "$GETEM_HOME/api_token")"

# -w prints the HTTP status: 200 ok/partial, 400 invalid, 403 blocked, 404 unknown method.
curl -sS -X POST "http://127.0.0.1:8765/webhook/$METHOD" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary "@$PAYLOAD" \
  -w '\nHTTP %{http_code}\n'
