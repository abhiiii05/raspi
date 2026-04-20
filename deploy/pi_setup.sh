#!/usr/bin/env bash
# deploy/pi_setup.sh
#
# Raspberry Pi deployment script for the BLE Presence Detection System.
#
# What it does:
#   1. Installs system dependencies (Python, BlueZ, development libraries)
#   2. Sets up a Python virtual environment and installs packages
#   3. Configures .env for production (SIMULATION_MODE=false)
#   4. Creates a systemd service for auto-start and auto-restart
#   5. Enables and starts the service
#   6. Prints final status and useful commands
#
# Usage:
#   sudo bash deploy/pi_setup.sh
#
# Must be run with sudo on the Raspberry Pi.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="/opt/ble-presence/.venv"
SERVICE_NAME="ble-scanner"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
INSTALL_DIR="/opt/ble-presence"

# ---------------------------------------------------------------------------
# Color output helpers
# ---------------------------------------------------------------------------
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

info()    { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; }

# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------
if [ "$(id -u)" -ne 0 ]; then
    error "This script must be run as root (use sudo)."
    exit 1
fi

info "BLE Presence Detection System - Raspberry Pi Setup"
info "Installing to: $INSTALL_DIR"
echo ""

# ---------------------------------------------------------------------------
# Step 1: Install system dependencies
# ---------------------------------------------------------------------------
info "Updating package lists..."
apt-get update -qq

info "Installing system dependencies..."
apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-venv \
    bluez \
    bluez-tools \
    libglib2.0-dev \
    libbluetooth-dev \
    curl \
    || error "Failed to install system dependencies"

info "System dependencies installed."
echo ""

# ---------------------------------------------------------------------------
# Step 2: Create install directory and copy files
# ---------------------------------------------------------------------------
info "Setting up installation directory..."
mkdir -p "$INSTALL_DIR"

# Copy project files to install directory
cp -r "$SCRIPT_DIR"/* "$INSTALL_DIR"/ 2>/dev/null || true
# Don't copy the deploy directory itself into the install
rm -rf "$INSTALL_DIR/deploy" 2>/dev/null || true

cd "$INSTALL_DIR"

# ---------------------------------------------------------------------------
# Step 3: Create virtual environment and install Python packages
# ---------------------------------------------------------------------------
info "Creating Python virtual environment..."
python3 -m venv "$VENV_DIR"

info "Installing Python dependencies..."
source "$VENV_DIR/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
deactivate

info "Python dependencies installed."
echo ""

# ---------------------------------------------------------------------------
# Step 4: Configure .env for production
# ---------------------------------------------------------------------------
if [ ! -f ".env" ]; then
    info "Creating .env from .env.example..."
    cp .env.example .env

    # Set production defaults
    sed -i 's/SIMULATION_MODE=true/SIMULATION_MODE=false/' .env
    
    warn "Please edit $INSTALL_DIR/.env and set:"
    warn "  - JWT_TOKEN to your actual authentication token"
    warn "  - BACKEND_URL to your real backend API URL"
    warn "  - RESCAN_INTERVAL to your desired cooldown (seconds)"
else
    # Ensure simulation mode is off
    if grep -q "SIMULATION_MODE=true" .env; then
        info "Disabling simulation mode in .env..."
        sed -i 's/SIMULATION_MODE=true/SIMULATION_MODE=false/' .env
    fi
    info ".env already exists, ensuring SIMULATION_MODE=false."
fi

echo ""

# ---------------------------------------------------------------------------
# Step 5: Create systemd service
# ---------------------------------------------------------------------------
info "Creating systemd service..."

cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=BLE Presence Detection Scanner
After=bluetooth.target network-online.target
Wants=bluetooth.target network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$INSTALL_DIR
Environment=PATH=$VENV_DIR/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=$VENV_DIR/bin/python scanner.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=ble-scanner

# Security hardening
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$INSTALL_DIR

[Install]
WantedBy=multi-user.target
EOF

info "Systemd service created at $SERVICE_FILE"
echo ""

# ---------------------------------------------------------------------------
# Step 6: Enable and start the service
# ---------------------------------------------------------------------------
info "Reloading systemd daemon..."
systemctl daemon-reload

info "Enabling BLE scanner service..."
systemctl enable "$SERVICE_NAME"

info "Starting BLE scanner service..."
systemctl start "$SERVICE_NAME"

# Brief pause to let the service initialize
sleep 2

# ---------------------------------------------------------------------------
# Step 7: Print status
# ---------------------------------------------------------------------------
echo ""
info "============================================================"
info "  BLE Presence Detection System - Deployment Complete"
info "============================================================"
echo ""

# Check service status
if systemctl is-active --quiet "$SERVICE_NAME"; then
    info "Service status: RUNNING"
else
    warn "Service status: NOT RUNNING (check logs below)"
fi

echo ""
info "Useful commands:"
info "  View logs:          journalctl -u $SERVICE_NAME -f"
info "  Check status:       systemctl status $SERVICE_NAME"
info "  Restart service:    systemctl restart $SERVICE_NAME"
info "  Stop service:       systemctl stop $SERVICE_NAME"
info "  Disable auto-start: systemctl disable $SERVICE_NAME"
echo ""
warn "Remember to configure your .env file at $INSTALL_DIR/.env"
warn "Then restart the service: systemctl restart $SERVICE_NAME"
echo ""
info "Done!"
