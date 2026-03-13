# ---------------------------------------------------------------------------
# postprovision.ps1 – runs after `azd provision` on Windows
# Sets environment variables that downstream services need.
# ---------------------------------------------------------------------------

Write-Host "==> Post-provision: storing backend URL for frontend build..."

$backendUri = azd env get-value BACKEND_URI 2>$null
if ($backendUri) {
    azd env set VITE_API_BASE_URL $backendUri
    Write-Host "    VITE_API_BASE_URL = $backendUri"
} else {
    Write-Host "    WARNING: BACKEND_URI not found in azd env. Frontend API calls may fail."
}

Write-Host "==> Post-provision complete."
