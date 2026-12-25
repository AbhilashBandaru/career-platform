# Everyday use: builds the web page once, then serves everything at http://127.0.0.1:8000
. "$PSScriptRoot\common.ps1"
Set-Location $Root
docker compose up -d --wait db; Assert-Ok "Starting the database"
if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    throw "Port 8000 is already in use. Close the old backend and worker windows first."
}
Set-Location "$Root\frontend"
npm run build; Assert-Ok "Building the web page"

Start-Process powershell -WorkingDirectory "$Root\backend" -ArgumentList @(
    "-NoExit", "-Command", "& '..\.venv\Scripts\python.exe' -m app.worker"
)
Write-Host "Open http://127.0.0.1:8000 . Press Ctrl+C to stop, then close the worker window."
Set-Location "$Root\backend"
& $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
