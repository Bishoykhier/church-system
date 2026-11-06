# Saves a copy of the local development database, and any post photos, to backups\.
# Failures are caught through $LASTEXITCODE, because Docker writes normal progress to stderr.
$ErrorActionPreference = "Continue"
Push-Location (Split-Path $PSScriptRoot)
try {
    New-Item -ItemType Directory -Force "backups" | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $target = "backups\church-$stamp.dump"

    docker compose exec -T db sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc -f /tmp/backup.dump'
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed." }
    docker compose cp db:/tmp/backup.dump $target
    if ($LASTEXITCODE -ne 0) { throw "Copying the backup out of the container failed." }
    docker compose exec -T db rm /tmp/backup.dump

    Write-Output "Backup saved to $target"

    $photos = "backend\private_media"
    if ((Test-Path $photos) -and (Get-ChildItem $photos -File -Recurse)) {
        $photoTarget = "backups\church-$stamp.photos.zip"
        Compress-Archive -Path "$photos\*" -DestinationPath $photoTarget -ErrorAction Stop
        Write-Output "Photos saved to $photoTarget"
    }
}
finally {
    Pop-Location
}
