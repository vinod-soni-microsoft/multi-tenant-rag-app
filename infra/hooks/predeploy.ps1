# ---------------------------------------------------------------------------
# predeploy.ps1 – runs before `azd deploy` on Windows
# Ensures the frontend build picks up the backend URL.
# ---------------------------------------------------------------------------

Write-Host "==> Pre-deploy: injecting VITE_API_BASE_URL into frontend build..."

$backendUri = azd env get-value BACKEND_URI 2>$null
if ($backendUri) {
    $env:VITE_API_BASE_URL = $backendUri
    Write-Host "    VITE_API_BASE_URL = $env:VITE_API_BASE_URL"
}

Write-Host "==> Pre-deploy complete."
