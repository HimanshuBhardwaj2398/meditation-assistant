#!/usr/bin/env bash
# Only publish a public build after the deployed API passes browser-origin checks.
set -euo pipefail
: "${API_IP:?Set API_IP to the Oracle instance public IPv4 address}"
export VITE_API_URL="https://$API_IP"
python3 - "$API_IP" <<'PY'
import ipaddress
import json
import sys
from urllib.request import Request, urlopen

ip = ipaddress.IPv4Address(sys.argv[1])
assert ip.is_global
origin = "https://meditation-assistant.pages.dev"
for path in ["/healthz", "/v1/stats", "/v1/documents?limit=1"]:
    with urlopen(Request(f"https://{ip}{path}", headers={"Origin":origin}), timeout=30) as r:
        assert r.headers["Access-Control-Allow-Origin"] == origin
        result = json.load(r)
        assert result.get("status") == "ok" or result.get("by_status") or result.get("items")
PY
cd console
npm test
npm run build:pages
npx --yes wrangler@4.151.0 pages deploy dist-pages --project-name meditation-assistant --branch main
