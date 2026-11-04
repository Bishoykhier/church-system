# Restores a backup into a separate throwaway database. The main database is never touched.
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile
)

# Failures are caught through $LASTEXITCODE, because Docker writes normal progress to stderr.
$ErrorActionPreference = "Continue"
$BackupPath = (Resolve-Path $BackupFile -ErrorAction Stop).Path
Push-Location (Split-Path $PSScriptRoot)
try {
    docker compose cp $BackupPath db:/tmp/restore.dump
    if ($LASTEXITCODE -ne 0) { throw "Copying the backup into the container failed." }

    docker compose exec -T db sh -c 'dropdb -U $POSTGRES_USER --if-exists church_restore_test && createdb -U $POSTGRES_USER church_restore_test && pg_restore -U $POSTGRES_USER -d church_restore_test --no-owner /tmp/restore.dump'
    if ($LASTEXITCODE -ne 0) { throw "Restore failed." }
    docker compose exec -T db rm /tmp/restore.dump

    Write-Output "Restored into the throwaway database church_restore_test."
}
finally {
    Pop-Location
}
