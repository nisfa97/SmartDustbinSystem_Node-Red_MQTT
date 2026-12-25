<#
.SYNOPSIS
Creates a safe, consistent timestamped backup of the Smart Dustbin SQLite database.

.EXAMPLE
.\backup.ps1
.\backup.ps1 -DbPath .\smartdustbin.db -BackupDir .\backups -KeepDays 14
#>
param(
    [string]$DbPath = (Join-Path $PSScriptRoot "smartdustbin.db"),
    [string]$BackupDir = (Join-Path $PSScriptRoot "backups"),
    [int]$KeepDays = 14
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $DbPath)) {
    Write-Error "Database file not found: $DbPath"
    exit 1
}

if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupFile = Join-Path $BackupDir "smartdustbin-$timestamp.db"

$sqlite = Get-Command sqlite3 -ErrorAction SilentlyContinue
if ($sqlite) {
    $escaped = $backupFile.Replace("'", "''")
    & sqlite3 $DbPath "VACUUM INTO '$escaped';"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "sqlite3 VACUUM INTO failed with exit code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
    Write-Host "Backup created via sqlite3 VACUUM INTO: $backupFile"
} else {
    Write-Warning "sqlite3 CLI not found; falling back to file copy. For live WAL databases, install sqlite3 or stop Node-RED before copying."
    Copy-Item -Path $DbPath -Destination $backupFile -Force
    foreach ($suffix in @("-wal", "-shm")) {
        $sidecar = "$DbPath$suffix"
        if (Test-Path $sidecar) {
            Copy-Item -Path $sidecar -Destination "$backupFile$suffix" -Force
        }
    }
    Write-Host "File backup created: $backupFile"
}

# Prune backups older than $KeepDays
if ($KeepDays -gt 0) {
    $cutoff = (Get-Date).AddDays(-$KeepDays)
    Get-ChildItem -Path $BackupDir -Filter "smartdustbin-*.db*" |
        Where-Object { $_.LastWriteTime -lt $cutoff } |
        ForEach-Object {
            Remove-Item $_.FullName -Force
            Write-Host "Pruned old backup: $($_.Name)"
        }
}
