#!/usr/bin/env bash
# run_simulation.sh - BLE Presence Simulation Runner
# Creates venv, installs deps, starts mock backend + scanner

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

MOCK_BACKEND_PID=""

cleanup() {
    echo ""
    echo "[*] Shutting down..."
    if [ -n "$MOCK_BACKEND_PID" ] && kill -0 "$MOCK_BACKEND_PID" 2>/dev/null; then
        echo "[*] Stopping mock backend (PID: $MOCK_BACKEND_PID)..."
        kill "$MOCK_BACKEND_PID" 2>/dev/null || true
        wait "$MOCK_BACKEND_PID" 2>/dev/null || true
    fi
    echo "[*] Done. Goodbye!"
    exit 0
}

trap cleanup SIGINT SIGTERM EXIT

# ---------------------------------------------------------------------------
# Print explanation header
# ---------------------------------------------------------------------------
echo ""
echo "============================================================"
echo "  BLE BEACON PRESENCE SYSTEM — SIMULATION MODE"
echo "============================================================"
echo ""
echo "NOTE: No real Bluetooth hardware is being used."
echo "The scanner is detecting FAKE virtual beacons generated"
echo "by ble_simulator.py. These are not real devices."
echo ""
echo "In production (on Raspberry Pi), this same scanner will"
echo "detect REAL physical BLE beacons. A beacon is a small"
echo "Bluetooth device that broadcasts its name continuously."
echo "When a beacon named \"htpXYZ\" comes within range, the"
echo "system registers \"XYZ\" as present and logs a check-in."
echo ""
echo "In simulation, fake device names like \"htpDESK01\" are"
echo "invented by the simulator at random intervals to mimic"
echo "this behavior — so you can develop and test without"
echo "needing real hardware."
echo "============================================================"
echo ""

# ---------------------------------------------------------------------------
# Step 1: Detect Python
# ---------------------------------------------------------------------------
PYTHON_CMD=""
if command -v python3 &>/dev/null; then
    PYTHON_CMD="python3"
elif command -v python &>/dev/null; then
    PYTHON_CMD="python"
elif [ -f "/c/Users/abhij/AppData/Local/Programs/Python/Python313/python.exe" ]; then
    PYTHON_CMD="/c/Users/abhij/AppData/Local/Programs/Python/Python313/python.exe"
else
    echo "[ERROR] Python not found. Please install Python 3.9+."
    exit 1
fi

echo "[*] Using Python: $($PYTHON_CMD --version)"

# ---------------------------------------------------------------------------
# Step 2: Setup .env if missing
# ---------------------------------------------------------------------------
if [ ! -f ".env" ]; then
    echo "[*] Creating .env from template..."
    cp .env.example .env
    sed -i 's/RESCAN_INTERVAL=60/RESCAN_INTERVAL=10/' .env
    sed -i 's|SIMULATION_MODE=true|SIMULATION_MODE=true|' .env
    sed -i 's|BACKEND_URL=http://localhost:8000/checkin|BACKEND_URL=http://127.0.0.1:8000/checkin|' .env
    echo "[*] .env created with simulation defaults"
else
    echo "[*] .env already exists"
fi

# ---------------------------------------------------------------------------
# Step 3: Create virtual environment
# ---------------------------------------------------------------------------
if [ ! -d ".venv" ]; then
    echo "[*] Creating virtual environment..."
    $PYTHON_CMD -m venv .venv
    echo "[*] Virtual environment created"
else
    echo "[*] Virtual environment already exists"
fi

# ---------------------------------------------------------------------------
# Step 4: Install dependencies
# ---------------------------------------------------------------------------
echo "[*] Installing dependencies..."
if [ -f ".venv/bin/python" ]; then
    .venv/bin/python -m pip install --quiet -r requirements.txt 2>/dev/null || \
    .venv/bin/python -m pip install --quiet --break-system-packages -r requirements.txt
elif [ -f ".venv/Scripts/python.exe" ]; then
    .venv/Scripts/python.exe -m pip install --quiet -r requirements.txt 2>/dev/null || \
    .venv/Scripts/python.exe -m pip install --quiet --break-system-packages -r requirements.txt
else
    echo "[ERROR] Could not find Python in venv"
    exit 1
fi

# ---------------------------------------------------------------------------
# Step 5: Start mock backend in background
# ---------------------------------------------------------------------------
echo "[*] Starting mock backend on port 8000..."
if [ -f ".venv/bin/python" ]; then
    .venv/bin/python mock_backend.py &
    MOCK_BACKEND_PID=$!
elif [ -f ".venv/Scripts/python.exe" ]; then
    .venv/Scripts/python.exe mock_backend.py &
    MOCK_BACKEND_PID=$!
else
    echo "[ERROR] Could not find Python in venv"
    exit 1
fi
echo "[*] Mock backend started with PID: $MOCK_BACKEND_PID"

# Wait for backend to be ready
echo "[*] Waiting for mock backend to be ready..."
for i in $(seq 1 30); do
    if curl -s http://127.0.0.1:8000/health >/dev/null 2>&1; then
        echo "[*] Mock backend is ready!"
        break
    fi
    sleep 0.5
done

# ---------------------------------------------------------------------------
# Step 6: Start scanner
# ---------------------------------------------------------------------------
echo ""
echo "============================================================"
echo "  BLE Presence Detection System - Simulation Mode"
echo "============================================================"
echo ""
echo "  Dashboard:    http://127.0.0.1:8000/dashboard"
echo "  Event log:     http://127.0.0.1:8000/log"
echo "  Sim status:   http://127.0.0.1:8000/sim/status"
echo ""
echo "  Press Ctrl+C to stop everything."
echo "============================================================"
echo ""

if [ -f ".venv/bin/python" ]; then
    .venv/bin/python scanner.py
elif [ -f ".venv/Scripts/python.exe" ]; then
    .venv/Scripts/python.exe scanner.py
else
    echo "[ERROR] Could not find Python in venv"
    exit 1
fi
