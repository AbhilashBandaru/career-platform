# Saves the database and uploaded files into one zip in the "backups" folder.
# The zip holds your personal data: keep it private.
. "$PSScriptRoot\db-common.ps1"
docker compose up -d --wait db; Assert-Ok "Starting the database"

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$work = Join-Path ([IO.Path]::GetTempPath()) "career-backup-$stamp-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $work | Out-Null
try {
    Invoke-Db pg_dump -U career -d career -Fc -f /tmp/backup.dump
    docker compose cp db:/tmp/backup.dump (Join-Path $work "database.dump"); Assert-Ok "Copying the dump"
    $uploads = Join-Path (Join-Path $Root "data") "uploads"
    if (Test-Path $uploads) { Copy-Item $uploads (Join-Path $work "uploads") -Recurse }
    $backups = Join-Path $Root "backups"
    New-Item -ItemType Directory -Path $backups -Force | Out-Null
    $zip = Join-Path $backups "career-$stamp.zip"
    Compress-Archive -Path (Join-Path $work "*") -DestinationPath $zip
    Write-Host "Backup saved: $zip" -ForegroundColor Green
} finally {
    Remove-Item $work -Recurse -Force
}
