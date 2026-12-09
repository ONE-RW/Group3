$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'

Write-Host 'Creating project Python environment...'
if (-not (Test-Path -LiteralPath $Python)) {
    python -m venv (Join-Path $ProjectRoot '.venv')
}
& $Python -m pip install --upgrade pip
& $Python -m pip install -r (Join-Path $ProjectRoot 'requirements_project.txt')

Write-Host ''
Write-Host 'Python dependencies installed.'
Write-Host 'Install/start MySQL 8+ or MariaDB 10.5+ separately if it is not already available.'
Write-Host 'Then follow 03_Database_Files\README.md to create the schema and run the ETL.'
