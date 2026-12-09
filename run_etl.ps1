param(
    [ValidateSet('full','incremental')]
    [string]$Mode = 'incremental'
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Project Python environment not found. Run .\setup_windows.ps1 first."
}

$env:DB_HOST = if ($env:DB_HOST) { $env:DB_HOST } else { '127.0.0.1' }
$env:DB_PORT = if ($env:DB_PORT) { $env:DB_PORT } else { '3306' }
$env:DB_USER = if ($env:DB_USER) { $env:DB_USER } else { 'root' }
$env:DB_NAME = if ($env:DB_NAME) { $env:DB_NAME } else { 'library_dw' }
if (-not $env:DB_PASS) { $env:DB_PASS = '' }

Push-Location $ProjectRoot
try {
    & $Python '.\04_ETL_Files\etl_script.py' --mode $Mode
    if ($LASTEXITCODE -ne 0) { throw "ETL exited with code $LASTEXITCODE" }
}
finally { Pop-Location }
