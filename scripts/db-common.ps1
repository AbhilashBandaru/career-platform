# Helpers for backup and restore. Database tools run inside the Docker container, and files
# are copied with "docker compose cp": piping binary data through PowerShell can corrupt it.
. "$PSScriptRoot\common.ps1"
Set-Location $Root

function Invoke-Db {
    docker compose exec -T db @args
    Assert-Ok "Database command '$($args[0])'"
}

function Expand-Backup([string]$Path) {
    if (-not (Test-Path $Path)) { throw "Backup not found: $Path" }
    $folder = Join-Path ([IO.Path]::GetTempPath()) "career-restore-$([guid]::NewGuid().ToString('N'))"
    Expand-Archive -Path $Path -DestinationPath $folder
    if (-not (Test-Path (Join-Path $folder "database.dump"))) { throw "This is not a career platform backup." }
    return $folder
}

# Loads a dump into a new, empty database.
function Import-Dump([string]$Folder, [string]$Name) {
    docker compose cp (Join-Path $Folder "database.dump") db:/tmp/restore.dump; Assert-Ok "Copying the dump"
    Invoke-Db dropdb -U career --force --if-exists $Name
    Invoke-Db createdb -U career $Name
    Invoke-Db pg_restore -U career -d $Name --no-owner --exit-on-error /tmp/restore.dump
}
