# Starts database, backend and worker (new windows) and frontend (this window).
. "$PSScriptRoot\common.ps1"
Set-Location $Root
docker compose up -d --wait db; Assert-Ok "Starting the database"
if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    throw "Port 8000 is already in use. Close the old backend and worker windows first."
}

Start-Process powershell -WorkingDirectory "$Root\backend" -ArgumentList @(
    "-NoExit", "-Command",
    "& '..\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
)

Start-Process powershell -WorkingDirectory "$Root\backend" -ArgumentList @(
    "-NoExit", "-Command", "& '..\.venv\Scripts\python.exe' -m app.worker"
)

Write-Host "Open http://127.0.0.1:5173 . Press Ctrl+C here to stop the frontend."
Set-Location "$Root\frontend"
npm run dev
