# Runs every automated test. The database must be available.
. "$PSScriptRoot\common.ps1"
Set-Location $Root
docker compose up -d --wait db; Assert-Ok "Starting the database"

Set-Location "$Root\backend"
& $Python -m pytest -v --cov=app --cov-report=term-missing --cov-fail-under=85
Assert-Ok "Backend tests"

Set-Location "$Root\frontend"
npm test; Assert-Ok "Frontend tests"
npm run build; Assert-Ok "Frontend build"
Write-Host "All checks passed." -ForegroundColor Green
