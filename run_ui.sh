#!/bin/bash
set -e
cd "$(dirname "$0")"

# Install from the lockfile on a new checkout or when upgrading an older environment.
if ! poetry run python -c 'import itsdangerous; from streamlit.starlette import App' >/dev/null 2>&1; then
    poetry install
fi

if [[ ! -x console/node_modules/.bin/vite || console/package-lock.json -nt console/node_modules/.package-lock.json ]]; then
    npm --prefix console ci --no-audit --no-fund
fi
npm --prefix console run build

exec poetry run streamlit run app.py "$@"
