#!/usr/bin/env bash
# Publish the static Sutta Reader to its own Pages project. It bundles a snapshot of the
# public translations, so it loads instantly even while the API sleeps. Refresh the
# snapshot first with `poetry run python scripts/export_reader.py` (reads Neon).
set -euo pipefail
cd console
test -s .generated/reader.bin || { echo "Run scripts/export_reader.py first" >&2; exit 1; }
npm test
npm run build:reader
npx --yes wrangler@4.151.0 pages deploy dist-reader --project-name meditation-reader --branch main
