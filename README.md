# BLE Presence Detection System

A smart BLE (Bluetooth Low Energy) beacon attendance/presence detection system that runs on a Raspberry Pi. It scans for nearby BLE beacons whose names start with `htp`, extracts the suffix as a user device ID, and sends authenticated check-in requests to a backend API with configurable cooldown to prevent spam.

## How Does Detection Work?

### What is a BLE beacon?
A BLE (Bluetooth Low Energy) beacon is a small, battery-powered device that continuously broadcasts its name over Bluetooth. Unlike regular Bluetooth devices that pair, beacons just announce their presence. They're commonly used for indoor navigation, asset tracking, and presence detection.

### What does "htp" mean?
In this system, `htp` is a prefix that identifies which Bluetooth devices are attendance beacons. Only devices whose names start with `htp` (case-insensitive) are treated as valid beacons. For example:
- `htpDESK01` → user_device_id = `DESK01`
- `htpROOM02` → user_device_id = `ROOM02`
- `htpLAB03` → user_device_id = `LAB03`

### How does BleakScanner work on real hardware?
On a Raspberry Pi, the scanner uses the `bleak` library to scan for nearby Bluetooth devices. It waits up to 2 seconds per scan cycle, collects all discovered devices, filters for those starting with `htp`, and sends check-ins for new detections.

### How does the simulator work?
In simulation mode, `ble_simulator.py` replaces the real BleakScanner. Instead of scanning actual Bluetooth, it:
1. Maintains a pool of 6 virtual beacons (htpDESK01, htpROOM02, htpLAB03, htpLOBBY, htpOFFICE, htpGUEST)
2. Each beacon has a probability of appearing in any given scan cycle (simulating a person entering/leaving)
3. Random noise devices (iPhone, Galaxy Watch, etc.) are also generated to make it realistic

### Why doesn't my phone's Bluetooth matter?
In simulation mode, no real Bluetooth is used at all — the scanner generates fake device data mathematically. Your phone could be off, and the simulation would still work. This allows development and testing without physical beacons.

## Architecture

```
+-------------------------------------------------------------+
|                    Raspberry Pi / WSL                        |
|                                                              |
|  +------------------+         +--------------------------+   |
|  |  BLE Scanner     |         |  Mock Backend (sim only) |   |
|  |  (scanner.py)    |  POST   |  (mock_backend.py)       |   |
|  |                  |-------->|                          |   |
|  |  +------------+  |         |  POST /checkin           |   |
|  |  | Simulator  |  |  or     |  GET  /log               |   |
|  |  | (sim mode) |  |         |  GET  /health            |   |
|  |  +-----+------+  |         +-----------+--------------+   |
|  |        |         |                     |                   |
|  |  +-----+------+  |                     v                   |
|  |  | BleakScan  |  |         +----------------------+       |
|  |  | (real mode)|  |         |  Event Log (memory)  |       |
|  |  +------------+  |         +----------------------+       |
|  +--------+---------+                                         |
|           |                                                    |
+-----------+----------------------------------------------------+
            | POST /checkin
            | { user_device_id: "ABC123" }
            | Authorization: Bearer <token>
            v
+--------------------------+
|   Production Backend API |
|   (attendance system)    |
+--------------------------+
```

## Prerequisites

### WSL / Linux
- Python 3.9+
- `bash` shell
- No Bluetooth hardware required (uses simulator)

### Windows (PowerShell)
- Python 3.9+ from python.org (NOT Microsoft Store)
- Windows 10/11
- PowerShell 5.1+

### Raspberry Pi
- Raspberry Pi 3/4/5 with Bluetooth
- Python 3.9+
- Root/sudo access

## Running on Windows (PowerShell)

### One-time Setup

```powershell
.\windows_setup.ps1
```

This will:
1. Check if Python is installed
2. Create a virtual environment (`.venv`)
3. Install all dependencies
4. Create `.env` with simulation defaults

### Running Simulation

```powershell
.\run_simulation.ps1
```

This will:
1. Start the mock backend in background
2. Start the scanner in current window
3. Print URLs for dashboard and logs

### Running with Real Bluetooth

To use real BLE beacons (e.g., your phone):

1. Edit `.env` and set `SIMULATION_MODE=false`
2. Install "Beacon Simulator" app on your phone from Play Store
3. Create a beacon, set name to `htpYOURNAME` (must start with `htp`)
4. Start broadcasting the beacon
5. Make sure phone Bluetooth is ON
6. Run `.\run_simulation.ps1`
7. Open http://127.0.0.1:8000/dashboard and watch your phone appear

### Switching Back to Simulation

1. Edit `.env` and set `SIMULATION_MODE=true`
2. Run `.\run_simulation.ps1`

### Common Windows Errors

| Error | Fix |
|-------|-----|
| "execution of scripts is disabled" | Run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| "python not found" | Install from python.org, NOT Microsoft Store |
| "bleak install fails" | Install Visual C++ Redistributable |
| "Bluetooth not detected" | Turn on Windows Bluetooth in Settings |

## Quick Start (WSL Simulation)

### One-Command Run

```bash
bash run_simulation.sh
```

This script will:
1. Create a virtual environment
2. Install all dependencies
3. Set up `.env` from template
4. Start the mock backend on port 8000
5. Start the scanner in simulation mode

### Manual Setup

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up environment
cp .env.example .env
# Edit .env with your values

# 4. Start mock backend (terminal 1)
python mock_backend.py

# 5. Start scanner (terminal 2)
python scanner.py
```

### What to Look For

In the scanner terminal you should see:
```
2024-01-15 10:30:00 [INFO] Scanner started | mode=SIMULATION | rescan_interval=60s | backend=http://localhost:8000/checkin
2024-01-15 10:30:00 [INFO] Scanning for nearby BLE devices...
[SIMULATOR] Scanning for 2.0s...
[SIMULATOR] Found 8 devices
2024-01-15 10:30:02 [INFO] New beacon detected: ABC123 (RSSI: -45)
2024-01-15 10:30:02 [INFO] Check-in sent: device=ABC123 | status=200 | url=http://localhost:8000/checkin
2024-01-15 10:30:02 [INFO] Scan complete | found 8 devices | 1 new check-ins | tracking 1 unique beacons
```

In the mock backend terminal:
```
[BACKEND] Check-in: device=ABC123 | time=2024-01-15T10:30:02+00:00
```

### Verify Events

Open a browser or use curl to check logged events:

```bash
curl http://localhost:8000/log
```

Or open the visual dashboard:

```bash
# In your browser
http://127.0.0.1:8000/dashboard
```

The dashboard shows:
- System status (running/offline)
- Total check-ins and active devices
- Live device feed with Active/Gone status
- Recent events log (last 20)
- Simulator controls to add devices or clear events

Response:
```json
{
  "total_events": 3,
  "events": [
    {
      "timestamp": "2024-01-15T10:30:02+00:00",
      "epoch": 1705312202.123,
      "user_device_id": "ABC123",
      "token_preview": "your_sec...",
      "status": "accepted"
    }
  ]
}
```

### Verify Cooldown

The same beacon will only trigger a check-in once per `RESCAN_INTERVAL` seconds. Watch the scanner logs -- after the first detection, subsequent scans will show:

```
2024-01-15 10:30:04 [INFO] Beacon ABC123 on cooldown, 58s remaining
```

## Raspberry Pi Deployment

### 1. Transfer Files

Copy the project to your Raspberry Pi:

```bash
# Using scp from your development machine
scp -r ble-presence-system/ pi@raspberrypi.local:~/
```

### 2. Run Deployment Script

```bash
# SSH into the Pi
ssh pi@raspberrypi.local

# Run the setup script (requires sudo)
sudo bash deploy/pi_setup.sh
```

### 3. Configure Environment

```bash
sudo nano /opt/ble-presence/.env
```

Set your production values:
```
JWT_TOKEN=your_actual_production_token
BACKEND_URL=https://your-api.example.com/checkin
RESCAN_INTERVAL=60
SIMULATION_MODE=false
```

### 4. Restart Service

```bash
sudo systemctl restart ble-scanner
```

### 5. Monitor

```bash
# View live logs
sudo journalctl -u ble-scanner -f

# Check service status
sudo systemctl status ble-scanner
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `JWT_TOKEN` | *(required)* | Authentication token sent with each check-in request |
| `BACKEND_URL` | `http://localhost:8000/checkin` | URL of the backend API that receives check-ins |
| `RESCAN_INTERVAL` | `60` | Seconds to wait before re-sending check-in for the same beacon |
| `SIMULATION_MODE` | `true` | `true` = use simulator, `false` = use real Bluetooth |
| `MOCK_BACKEND_HOST` | `0.0.0.0` | Host for mock backend (simulation only) |
| `MOCK_BACKEND_PORT` | `8000` | Port for mock backend (simulation only) |

## How the Cooldown/Rescan Logic Works

1. When a beacon named `htpABC123` is first detected, the suffix `ABC123` is extracted
2. A check-in request is sent to the backend
3. The current timestamp is stored in memory: `seen_names["ABC123"] = time.time()`
4. On subsequent scans, if the same beacon is detected:
   - If `(now - last_seen) < RESCAN_INTERVAL`: **skip** (cooldown active)
   - If `(now - last_seen) >= RESCAN_INTERVAL`: **send check-in** and update timestamp
5. This prevents API spam when a beacon remains in range for extended periods

Example with `RESCAN_INTERVAL=60`:
```
T+0s:   Beacon ABC123 detected -> check-in sent -> last_seen = T+0
T+10s:  Beacon ABC123 detected -> skipped (50s remaining)
T+30s:  Beacon ABC123 detected -> skipped (30s remaining)
T+60s:  Beacon ABC123 detected -> check-in sent -> last_seen = T+60
T+70s:  Beacon ABC123 detected -> skipped (50s remaining)
```

## Common Errors and Fixes

### Bluetooth Permission Denied (Raspberry Pi)

```
bleak.exc.BleakError: 'Bluetooth management interface unavailable'
```

**Fix:** Ensure Bluetooth service is running:
```bash
sudo systemctl start bluetooth
sudo systemctl enable bluetooth
```

### bleak Not Finding Devices

**Fix:**
- Verify Bluetooth adapter is powered: `bluetoothctl show`
- Check if adapter is blocked: `rfkill list`
- Unblock if needed: `sudo rfkill unblock bluetooth`
- Ensure beacons are actively broadcasting and within range (~10m)

### Mock Backend Connection Refused

```
Failed to send check-in: Connection refused
```

**Fix:**
- Verify mock backend is running: `curl http://localhost:8000/health`
- Check `BACKEND_URL` in `.env` matches the actual backend address
- Ensure no firewall is blocking the port

### JWT Token Validation Failed

```
401: Missing or invalid Authorization header
```

**Fix:**
- Ensure `JWT_TOKEN` is set in `.env`
- Verify the backend expects the same token format
- Check for extra whitespace in the token value

### Scanner Won't Start on Raspberry Pi

```
Failed to start ble-scanner.service: Unit ble-scanner.service not found
```

**Fix:**
- Re-run the deployment script: `sudo bash deploy/pi_setup.sh`
- Check service file exists: `ls -la /etc/systemd/system/ble-scanner.service`
- Reload systemd: `sudo systemctl daemon-reload`

### Virtual Environment Issues

```
ModuleNotFoundError: No module named 'fastapi'
```

**Fix:**
- Ensure you're using the correct Python: `which python` should point to `.venv/bin/python`
- Reinstall dependencies: `source .venv/bin/activate && pip install -r requirements.txt`

## Project Structure

```
ble-presence-system/
+-- scanner.py              # Main scanner (simulation-aware)
+-- ble_simulator.py        # Fake BLE device emitter
+-- mock_backend.py         # Local test API server (FastAPI)
+-- run_simulation.sh       # One-command local run script
+-- requirements.txt        # Python dependencies
+-- .env.example            # Template environment file
+-- README.md               # This file
+-- deploy/
    +-- pi_setup.sh         # Raspberry Pi deployment script
```

## API Reference

### Mock Backend Endpoints

#### POST /checkin

Submit a device check-in.

**Headers:**
```
Authorization: Bearer <your_jwt_token>
Content-Type: application/json
```

**Body:**
```json
{
  "user_device_id": "ABC123"
}
```

**Response (200):**
```json
{
  "status": "ok",
  "received": "ABC123",
  "timestamp": "2024-01-15T10:30:02+00:00"
}
```

#### GET /log

View all received check-in events.

**Response (200):**
```json
{
  "total_events": 5,
  "events": [
    {
      "timestamp": "2024-01-15T10:30:02+00:00",
      "epoch": 1705312202.123,
      "user_device_id": "ABC123",
      "token_preview": "your_sec...",
      "status": "accepted"
    }
  ]
}
```

#### GET /health

Health check endpoint.

**Response (200):**
```json
{
  "status": "healthy",
  "service": "ble-presence-mock-backend"
}
```
