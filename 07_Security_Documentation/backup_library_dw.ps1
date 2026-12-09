param(
    [string]$BackupDirectory = (Join-Path $PSScriptRoot 'backups')
)

$ErrorActionPreference = 'Stop'
$Dump = 'C:\xampp\mysql\bin\mysqldump.exe'
if (-not (Test-Path -LiteralPath $Dump)) {
    throw "XAMPP mysqldump not found at $Dump. Set the correct XAMPP path in this script."
}
if (-not (Test-Path -LiteralPath $BackupDirectory)) {
    New-Item -ItemType Directory -Path $BackupDirectory | Out-Null
}
$ResolvedBackupDirectory = (Resolve-Path -LiteralPath $BackupDirectory).Path
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$OutputFile = Join-Path $ResolvedBackupDirectory "library_dw_$Stamp.sql"
Write-Host "Creating logical backup: $OutputFile"
& $Dump --user=root --host=127.0.0.1 --single-transaction --routines --triggers library_dw --result-file=$OutputFile
if ($LASTEXITCODE -ne 0) {
    Remove-Item -LiteralPath $OutputFile -ErrorAction SilentlyContinue
    throw "mysqldump failed with exit code $LASTEXITCODE"
}
Write-Host 'Backup complete. Protect this file and store an encrypted copy separately from this computer.'
