# windows_setup.ps1
# One-time Windows setup for BLE Presence Detection System

$ScriptDir = $PSScriptRoot
if (-not $ScriptDir) {
    $ScriptDir = Get-Location
}
Set-Location $ScriptDir

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  BLE Presence System - Windows Setup" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Check Python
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
    Write-Host "[ERROR] Python not found" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please install Python 3.9+ from https://www.python.org/downloads" -ForegroundColor Yellow
    Write-Host "Download from python.org, NOT Microsoft Store"
    try { Start-Process "https://www.python.org/downloads" } catch {}
    exit 1
}

$pythonVer = & $PythonCmd --version 2>&1
Write-Host "[*] Python found: $pythonVer" -ForegroundColor Green

Write-Host "[*] Checking pip..."
try {
    $null = & $PythonCmd -m pip --version 2>&1
    Write-Host "[*] pip available" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] pip not available" -ForegroundColor Red
    exit 1
}

# Check execution policy
$Policy = Get-ExecutionPolicy -Scope CurrentUser -ErrorAction SilentlyContinue
if ($Policy -eq "Restricted" -or $Policy -eq "AllSigned") {
    Write-Host ""
    Write-Host "[WARNING] Script execution is restricted" -ForegroundColor Yellow
    Write-Host "Run this command to allow scripts:" -ForegroundColor Yellow
    Write-Host "Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser" -ForegroundColor Cyan
    Write-Host ""
    $response = Read-Host "Run this command now? (y/n)"
    if ($response -eq "y" -or $response -eq "Y") {
        Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force
        Write-Host "[*] Execution policy updated" -ForegroundColor Green
    }
}

# Create .venv
$VenvDir = Join-Path $ScriptDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvDir)) {
    Write-Host "[*] Creating virtual environment..." -ForegroundColor Yellow
    & $PythonCmd -m venv $VenvDir
    Write-Host "[*] Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "[*] Virtual environment already exists" -ForegroundColor Green
}

# Check venv Python exists
if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Venv Python not found at $VenvPython" -ForegroundColor Red
    Write-Host "Delete the .venv folder and run this script again."
    exit 1
}

# Check requirements.txt
$RequirementsPath = Join-Path $ScriptDir "requirements.txt"
if (-not (Test-Path $RequirementsPath)) {
    Write-Host "[ERROR] requirements.txt not found at $RequirementsPath" -ForegroundColor Red
    exit 1
}

# Install dependencies - show all output, no suppression
Write-Host "[*] Installing dependencies..." -ForegroundColor Yellow
Write-Host ""

& $VenvPython -m pip install -r $RequirementsPath 2>&1 | ForEach-Object { Write-Host $_ }

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "[ERROR] pip install failed with exit code $LASTEXITCODE" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[*] Dependencies installed successfully" -ForegroundColor Green

# Create .env
$EnvPath = Join-Path $ScriptDir ".env"
if (-not (Test-Path $EnvPath)) {
    Write-Host "[*] Creating .env from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" $EnvPath
    $envContent = Get-Content ".env.example" -Raw
    $envContent = $envContent -replace 'JWT_TOKEN=.*', 'JWT_TOKEN=test_token'
    $envContent = $envContent -replace 'RESCAN_INTERVAL=.*', 'RESCAN_INTERVAL=10'
    $envContent = $envContent -replace 'SIMULATION_MODE=.*', 'SIMULATION_MODE=true'
    $envContent = $envContent -replace 'BACKEND_URL=.*', 'BACKEND_URL=http://127.0.0.1:8000/checkin'
    $envContent = $envContent -replace 'MOCK_BACKEND_HOST=.*', 'MOCK_BACKEND_HOST=127.0.0.1'
    Set-Content $EnvPath -Value $envContent
    Write-Host "[*] .env created with simulation defaults" -ForegroundColor Green
} else {
    Write-Host "[*] .env already exists" -ForegroundColor Green
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  Setup complete" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host ""
Write-Host "To run the simulation:" -ForegroundColor Yellow
Write-Host "  .\run_simulation.ps1" -ForegroundColor Cyan
Write-Host ""
Write-Host "To run with REAL Bluetooth (phone as beacon):" -ForegroundColor Yellow
Write-Host "  1. Set SIMULATION_MODE=false in .env" -ForegroundColor Yellow
Write-Host "  2. Turn on beacon app on your phone (name starting with htp)" -ForegroundColor Yellow
Write-Host "  3. Run .\run_simulation.ps1" -ForegroundColor Yellow
Write-Host ""