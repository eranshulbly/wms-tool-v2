# ============================================================
#  Ebco Distribution WMS — local start script (Windows)
#  Right-click this file > "Run with PowerShell", or from a
#  terminal in this folder run:  .\start.ps1
# ============================================================
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# Make sure the Docker CLI is reachable even in a fresh terminal.
$dockerBin = "C:\Program Files\Docker\Docker\resources\bin"
if (Test-Path $dockerBin) { $env:Path += ";$dockerBin" }

Write-Host ""
Write-Host "  Ebco WMS — starting up" -ForegroundColor Cyan
Write-Host "  ---------------------------------------------" -ForegroundColor DarkGray

# 1) Database (PostgreSQL in Docker)
Write-Host "  [1/3] Starting PostgreSQL (Docker)..." -ForegroundColor Cyan
try {
    docker compose up -d --wait db | Out-Null
} catch {
    Write-Host ""
    Write-Host "  X  Could not reach Docker." -ForegroundColor Red
    Write-Host "     Open 'Docker Desktop' from the Start menu, wait for the whale" -ForegroundColor Yellow
    Write-Host "     icon to say 'running', then run this script again." -ForegroundColor Yellow
    Write-Host ""
    Read-Host "  Press Enter to exit"
    exit 1
}

# 2) Apply any pending database migrations (safe to run every time)
Write-Host "  [2/3] Applying database migrations..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m alembic upgrade head

# 3) Start the web app
Write-Host "  [3/3] Starting the app..." -ForegroundColor Cyan
Write-Host ""
Write-Host "  ✔  Ready!  Open your browser to:  http://localhost:8000" -ForegroundColor Green
Write-Host "     Log in with the admin account from your .env file." -ForegroundColor DarkGray
Write-Host "     (Leave this window open. Press Ctrl+C here to stop the app.)" -ForegroundColor DarkGray
Write-Host ""
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
