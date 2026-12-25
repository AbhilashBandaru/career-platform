# Replaces ALL current data with a backup. Stop the app first.
param([Parameter(Mandatory = $true)][string]$Path, [switch]$Force)
$full = (Resolve-Path $Path).Path
. "$PSScriptRoot\db-common.ps1"

if ((Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) -and
    (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
    throw "The app is running. Stop it and close its windows first."
}
if (-not $Force -and (Read-Host "This replaces all current data. Type YES to continue") -cne "YES") {
    throw "Cancelled. Nothing was changed."
}
docker compose up -d --wait db; Assert-Ok "Starting the database"
$folder = Expand-Backup $full
try {
    Write-Host "Saving the current data first..."
    & (Join-Path $PSScriptRoot "backup.ps1")
    Set-Location $Root

    # Load into a separate database first, so a bad backup leaves your data as it was.
    Import-Dump $folder "career_restore"
    Invoke-Db dropdb -U career --force career
    Invoke-Db psql -U career -d postgres -c "ALTER DATABASE career_restore RENAME TO career"

    $data = Join-Path $Root "data"
    $uploads = Join-Path $data "uploads"
    if (Test-Path $uploads) { Remove-Item $uploads -Recurse -Force }
    New-Item -ItemType Directory -Path $data -Force | Out-Null
    $saved = Join-Path $folder "uploads"
    if (Test-Path $saved) { Copy-Item $saved $uploads -Recurse }

    Set-Location (Join-Path $Root "backend")
    & $Python -m alembic upgrade head; Assert-Ok "Database migration"
    Write-Host "Restore finished." -ForegroundColor Green
} finally {
    Remove-Item $folder -Recurse -Force
}
