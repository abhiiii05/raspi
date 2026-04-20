# run_simulation.ps1
# BLE Presence Simulation Runner for Windows PowerShell

$ScriptDir = $PSScriptRoot
if (-not $ScriptDir) {
    $ScriptDir = Get-Location
}
Set-Location $ScriptDir

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  BLE BEACON PRESENCE SYSTEM - WINDOWS MODE" -ForegroundColor Cyan
Write-Host "  Real Bluetooth scanning via Windows BLE APIs (bleak)" -ForegroundColor Cyan
Write-Host "  SIMULATION_MODE controls fake vs real BLE" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

$EnvPath = Join-Path $ScriptDir ".env"
if (-not (Test-Path $EnvPath)) {
    Write-Host "[*] Creating .env from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" $EnvPath
    $envContent = Get-Content ".env.example" -Raw
    $envContent = $envContent -replace 'RESCAN_INTERVAL=60', 'RESCAN_INTERVAL=10'
    Set-Content $EnvPath -Value $envContent
    Write-Host "[*] .env created with simulation defaults" -ForegroundColor Green
} else {
    Write-Host "[*] .env already exists" -ForegroundColor Green
}

$PythonCmd = $null
try {
    $null = python --version 2>&1
    if ($LASTEXITCODE -eq 0) { $PythonCmd = "python" }
} catch {}
if (-not $PythonCmd) {
    try {
        $null = python3 --version 2>&1
        if ($LASTEXITCODE -eq 0) { $PythonCmd = "python3" }
    } catch {}
}
if (-not $PythonCmd) {
    Write-Host "[ERROR] Python not found. Install from python.org" -ForegroundColor Red
    exit 1
}

$pythonVer = & $PythonCmd --version 2>&1
Write-Host "[*] Using Python: $pythonVer" -ForegroundColor Green

$VenvDir = Join-Path $ScriptDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvDir)) {
    Write-Host "[*] Creating virtual environment..." -ForegroundColor Yellow
    & $PythonCmd -m venv $VenvDir
    Write-Host "[*] Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "[*] Virtual environment already exists" -ForegroundColor Green
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Venv Python not found at $VenvPython" -ForegroundColor Red
    exit 1
}

$RequirementsPath = Join-Path $ScriptDir "requirements.txt"
if (-not (Test-Path $RequirementsPath)) {
    Write-Host "[ERROR] requirements.txt not found" -ForegroundColor Red
    exit 1
}

Write-Host "[*] Checking dependencies..." -ForegroundColor Yellow
$checkPackages = & $VenvPython -m pip list 2>&1 | Out-String
if ($checkPackages -notlike "*fastapi*") {
    Write-Host "[*] Installing dependencies..." -ForegroundColor Yellow
    Write-Host ""
    & $VenvPython -m pip install -r $RequirementsPath 2>&1 | ForEach-Object { Write-Host $_ }
    Write-Host ""
}
Write-Host "[*] Dependencies ready" -ForegroundColor Green

$envContent = ""
if (Test-Path $EnvPath) {
    $envContent = Get-Content $EnvPath -Raw
}

if ($envContent -match 'SIMULATION_MODE\s*=\s*false') {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Yellow
    Write-Host "  REAL BLUETOOTH MODE ACTIVE" -ForegroundColor Yellow
    Write-Host "  Make sure:" -ForegroundColor Yellow
    Write-Host "  - Your phone has a BLE beacon app running" -ForegroundColor Yellow
    Write-Host "  - Beacon name starts with htp (e.g. htpABHI)" -ForegroundColor Yellow
    Write-Host "  - Phone Bluetooth is ON" -ForegroundColor Yellow
    Write-Host "  - Phone is within ~10 metres of this laptop" -ForegroundColor Yellow
    Write-Host "  Recommended app: Beacon Simulator on Play Store" -ForegroundColor Yellow
    Write-Host "  Set beacon name to: htpYOURNAME" -ForegroundColor Yellow
    Write-Host "============================================================" -ForegroundColor Yellow
    Write-Host ""
}

Write-Host "[*] Starting mock backend on port 8000..." -ForegroundColor Yellow

$BackendJob = Start-Job -ScriptBlock {
    param($VenvPython, $ScriptDir)
    Set-Location $ScriptDir
    & $VenvPython mock_backend.py
} -ArgumentList $VenvPython, $ScriptDir

Write-Host "[*] Waiting for mock backend to be ready..." -ForegroundColor Yellow
$BackendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $Health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction SilentlyContinue
        if ($Health.status -eq "healthy") {
            $BackendReady = $true
            break
        }
    } catch {}
    Start-Sleep -Milliseconds 500
}

if (-not $BackendReady) {
    Write-Host "[ERROR] Mock backend failed to start" -ForegroundColor Red
    exit 1
}

Write-Host "[*] Mock backend is ready!" -ForegroundColor Green

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  BLE Presence Detection System - Windows Mode" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Dashboard:    http://127.0.0.1:8000/dashboard" -ForegroundColor Green
Write-Host "  Event log:  http://127.0.0.1:8000/log" -ForegroundColor Green
Write-Host "  Sim status: http://127.0.0.1:8000/sim/status" -ForegroundColor Green
Write-Host ""
Write-Host "  Press Ctrl+C to stop the scanner." -ForegroundColor Yellow
Write-Host "  To stop the backend, close this terminal or press Ctrl+C again." -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

& $VenvPython scanner.py

Write-Host ""
Write-Host "[*] Scanner stopped" -ForegroundColor Green