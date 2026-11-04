# Saves a copy of the local development database to backups\.
# Failures are caught through $LASTEXITCODE, because Docker writes normal progress to stderr.
$ErrorActionPreference = "Continue"
Push-Location (Split-Path $PSScriptRoot)
try {
    New-Item -ItemType Directory -Force "backups" | Out-Null
    $target = "backups\church-$(Get-Date -Format 'yyyyMMdd-HHmmss').dump"

    docker compose exec -T db sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc -f /tmp/backup.dump'
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed." }
    docker compose cp db:/tmp/backup.dump $target
    if ($LASTEXITCODE -ne 0) { throw "Copying the backup out of the container failed." }
    docker compose exec -T db rm /tmp/backup.dump

    Write-Output "Backup saved to $target"
}
finally {
    Pop-Location
}
