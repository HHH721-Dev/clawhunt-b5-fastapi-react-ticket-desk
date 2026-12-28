#!/usr/bin/env bash
# Low-level verifier runner. Expects APP_ROOT to point at an already-built
# candidate workspace (frontend/dist/index.html must exist).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${APP_ROOT:?set APP_ROOT to a candidate workspace}"
PYTHON="${VERIFY_PYTHON:-${VERIFIER_PYTHON:-python3}}"

cd "$HERE"
exec "$PYTHON" -m pytest tests -q "$@"
