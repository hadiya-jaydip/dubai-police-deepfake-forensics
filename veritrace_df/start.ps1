# One-command launcher for VeriTrace DF on Windows PowerShell
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
}

$Py = Join-Path $Root ".venv\Scripts\python.exe"
Write-Host "Installing VeriTrace DF dependencies..." -ForegroundColor Cyan
& $Py -m pip install --upgrade pip
& $Py -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")

Write-Host "Starting VeriTrace DF Web Dashboard at http://127.0.0.1:5000 ..." -ForegroundColor Green
& $Py -m veritrace_df.api.app
