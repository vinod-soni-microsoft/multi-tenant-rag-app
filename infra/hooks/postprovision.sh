#!/bin/bash
# ---------------------------------------------------------------------------
# postprovision.sh – runs after `azd provision` completes
# Sets environment variables that downstream services need.
# ---------------------------------------------------------------------------
set -euo pipefail

echo "==> Post-provision: storing backend URL for frontend build..."

# azd provision populates these from Bicep outputs
BACKEND_URI=$(azd env get-value BACKEND_URI 2>/dev/null || echo "")
if [ -n "$BACKEND_URI" ]; then
    azd env set VITE_API_BASE_URL "$BACKEND_URI"
    echo "    VITE_API_BASE_URL = $BACKEND_URI"
else
    echo "    WARNING: BACKEND_URI not found in azd env. Frontend API calls may fail."
fi

echo "==> Post-provision complete."
