#!/usr/bin/env bash
# Publish the public app to Cloudflare Pages, but only after the deployed API passes
# the checks a browser on the Pages origin would make. Run from the repository root.
set -euo pipefail
: "${API_URL:?Set API_URL to the API origin, e.g. https://meditation-api-e2m6.onrender.com}"
export VITE_API_URL="${API_URL%/}"
python3 - "$VITE_API_URL" <<'PY'
import json
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

url = sys.argv[1]
parts = urlsplit(url)
assert parts.scheme == "https" and parts.hostname and not parts.path.strip("/"), (
    "API_URL must be an HTTPS origin with no path"
)
origin = "https://meditation-assistant.pages.dev"
for path in ["/healthz", "/v1/stats", "/v1/documents?limit=1"]:
    # The first call may wake a sleeping free instance: 72 s measured on 2026-12-18.
    with urlopen(Request(url + path, headers={"Origin": origin}), timeout=150) as r:
        assert r.headers["Access-Control-Allow-Origin"] == origin, path
        result = json.load(r)
        assert result.get("status") == "ok" or result.get("by_status") or result.get("items"), path
print("API checks passed for", origin)
PY
cd console
npm test
npm run build:pages
npx --yes wrangler@4.151.0 pages deploy dist-pages --project-name meditation-assistant --branch main
