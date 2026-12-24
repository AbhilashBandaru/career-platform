# First-time setup. Safe to run again.
. "$PSScriptRoot\common.ps1"
Set-Location $Root

if (-not (Test-Path ".env")) {
    $password = [guid]::NewGuid().ToString("N")
    (Get-Content ".env.example") -replace "change-me", $password |
        Set-Content ".env" -Encoding ascii
    Write-Host "Created .env with a random database password."
}

Write-Host "Starting the database..."
docker compose up -d --wait db; Assert-Ok "Starting the database"

if (-not (Test-Path $Python)) { py -3.12 -m venv .venv; Assert-Ok "Creating the virtual environment" }
& $Python -m pip install -r backend\requirements.txt; Assert-Ok "Installing Python packages"

Set-Location "$Root\backend"
& $Python -m alembic upgrade head; Assert-Ok "Database migration"

Set-Location "$Root\frontend"
npm ci; Assert-Ok "Installing frontend packages"

Set-Location "$Root\backend"
& $Python -m app.ai.embeddings; Assert-Ok "Downloading the search models"

Set-Location $Root
$model = ((Get-Content ".env") -match "^OLLAMA_MODEL=")[0].Split("=", 2)[1]
ollama pull $model; Assert-Ok "Downloading the AI model"
Write-Host "Setup finished." -ForegroundColor Green
