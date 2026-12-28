#!/usr/bin/env bash
# Build a candidate workspace and run the black-box verifier against it.
#
#   ./verify.sh [candidate-workspace-dir] [pytest args...]
#
# Default candidate: ./workspace (the starter, which is expected to FAIL).
# The candidate directory is copied nowhere: build artifacts (node_modules,
# dist, __pycache__) are written into it. The verifier itself only reads the
# candidate through HTTP and the browser.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$ROOT/workspace}"
shift || true

if [ ! -d "$TARGET" ]; then
  echo "candidate workspace not found: $TARGET" >&2
  exit 2
fi
TARGET="$(cd "$TARGET" && pwd)"
PYTHON="${VERIFY_PYTHON:-${VERIFIER_PYTHON:-python3}}"

echo "[verify] candidate: $TARGET"
(
  cd "$TARGET/frontend"
  if [ ! -d node_modules ]; then
    npm ci --no-audit --no-fund
  fi
  npm run build
)

export APP_ROOT="$TARGET"
export VERIFY_PYTHON="$PYTHON"
exec "$ROOT/verifier/run.sh" "$@"
