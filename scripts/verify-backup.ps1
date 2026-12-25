# Proves a backup can be restored, using a temporary database. Your data is not touched.
param([Parameter(Mandatory = $true)][string]$Path)
$full = (Resolve-Path $Path).Path
. "$PSScriptRoot\db-common.ps1"
docker compose up -d --wait db; Assert-Ok "Starting the database"
$folder = Expand-Backup $full
try {
    Import-Dump $folder "career_verify"
    $users = Invoke-Db psql -U career -d career_verify -tAc "SELECT count(*) FROM users"
    $files = Invoke-Db psql -U career -d career_verify -tAc "SELECT count(*) FROM files"
    $stored = @(Get-ChildItem (Join-Path $folder "uploads") -Recurse -File -ErrorAction SilentlyContinue).Count
    Write-Host "Accounts: $users. File records: $files. Files in the zip: $stored."
    if ([int]$stored -lt [int]$files) { throw "Some uploaded files are missing from the backup." }
    Write-Host "This backup can be restored." -ForegroundColor Green
} finally {
    Invoke-Db dropdb -U career --force --if-exists career_verify
    Remove-Item $folder -Recurse -Force
}
