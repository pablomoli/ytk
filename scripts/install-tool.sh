#!/bin/sh
# Install the ytk tool at exactly the versions in uv.lock. `uv tool install`
# resolves fresh and ignores the lock, so without the constraints the hub runs
# libraries no test has run (PyAV 19, uvicorn 0.56).
set -e
cd "$(dirname "$0")/.."
constraints=$(mktemp -t ytk-lock)
trap 'rm -f "$constraints"' EXIT
uv export --frozen --no-hashes --no-dev --no-emit-project --no-header -q -o "$constraints"
uv tool install --reinstall-package ytk --constraints "$constraints" . "$@"
