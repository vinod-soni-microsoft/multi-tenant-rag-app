#!/bin/bash
# ---------------------------------------------------------------------------
# predeploy.sh – runs before `azd deploy`
# Ensures the frontend build picks up the backend URL.
# ---------------------------------------------------------------------------
set -euo pipefail

echo "==> Pre-deploy: injecting VITE_API_BASE_URL into frontend build..."

BACKEND_URI=$(azd env get-value BACKEND_URI 2>/dev/null || echo "")
if [ -n "$BACKEND_URI" ]; then
    export VITE_API_BASE_URL="$BACKEND_URI"
    echo "    VITE_API_BASE_URL = $VITE_API_BASE_URL"
fi

echo "==> Pre-deploy complete."
