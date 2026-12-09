$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Project Python environment not found. Run .\setup_windows.ps1 first."
}

$env:DB_HOST = if ($env:DB_HOST) { $env:DB_HOST } else { '127.0.0.1' }
$env:DB_PORT = if ($env:DB_PORT) { $env:DB_PORT } else { '3306' }
$env:DB_USER = if ($env:DB_USER) { $env:DB_USER } else { 'library_dashboard' }
$env:DB_NAME = if ($env:DB_NAME) { $env:DB_NAME } else { 'library_dw' }
$LocalEnvFile = Join-Path $ProjectRoot '.env.local'
if (Test-Path -LiteralPath $LocalEnvFile) {
    Get-Content -LiteralPath $LocalEnvFile | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') {
            [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
        }
    }
}
if (-not $env:DB_PASS) { throw 'DB_PASS is not set. Provision the local read-only account and save DB_* values in .env.local.' }

$DashboardPort = 8501
$TcpClient = [System.Net.Sockets.TcpClient]::new()
$PortInUse = $false
try {
    $ConnectAttempt = $TcpClient.BeginConnect('127.0.0.1', $DashboardPort, $null, $null)
    if ($ConnectAttempt.AsyncWaitHandle.WaitOne(500)) {
        try {
            $TcpClient.EndConnect($ConnectAttempt)
            $PortInUse = $true
        }
        catch { }
    }
}
finally { $TcpClient.Dispose() }

if ($PortInUse) {
    try {
        $HealthRequest = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$DashboardPort/_stcore/health")
        $HealthRequest.Timeout = 3000
        $HealthResponse = $HealthRequest.GetResponse()
        $HealthReader = [System.IO.StreamReader]::new($HealthResponse.GetResponseStream())
        $HealthContent = $HealthReader.ReadToEnd().Trim()
        $HealthReader.Dispose()
        $HealthResponse.Dispose()
        if ($HealthContent -eq 'ok') {
            Write-Host "University Library Analytics is already running at http://localhost:$DashboardPort"
            return
        }
    }
    catch { }
    throw "Port $DashboardPort is occupied by another application. Stop it or change the dashboard port in start_dashboard.ps1."
}

Write-Host 'Starting University Library Analytics locally at http://localhost:8501'
Write-Host 'Press Ctrl+C in this window to stop the dashboard.'
Push-Location $ProjectRoot
try {
    & $Python -m streamlit run '.\06_Dashboards\app.py' --server.address 127.0.0.1 --server.port $DashboardPort --browser.gatherUsageStats false
}
finally { Pop-Location }
