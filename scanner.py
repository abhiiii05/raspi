"""
BLE Presence Scanner

Main scanner that detects BLE beacons with names starting with "htp",
extracts the suffix as a user_device_id, and sends a POST request to
a backend API.

Simulation-aware:
  - If SIMULATION_MODE=true: uses ble_simulator.discover()
  - If SIMULATION_MODE=false: uses real BleakScanner.discover()

Features:
  - Rescan cooldown to prevent API spam
  - Structured logging with timestamps and log levels
  - Graceful shutdown on SIGINT/SIGTERM
  - Automatic restart on unexpected errors
"""

import asyncio
import logging
import os
import signal
import sys
import time
from typing import Dict, Optional

import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ble-scanner")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
JWT_TOKEN: Optional[str] = os.getenv("JWT_TOKEN")
BACKEND_URL: Optional[str] = os.getenv("BACKEND_URL")
SIMULATION_MODE: bool = os.getenv("SIMULATION_MODE", "false").lower() == "true"

try:
    RESCAN_INTERVAL: int = int(os.getenv("RESCAN_INTERVAL", "60"))
except ValueError:
    logger.warning("Invalid RESCAN_INTERVAL, defaulting to 60")
    RESCAN_INTERVAL = 60

SCAN_TIMEOUT: float = 2.0  # BLE scan duration in seconds

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
# Maps user_device_id -> epoch timestamp of last successful API call
seen_names: Dict[str, float] = {}

# Flag for graceful shutdown
shutdown_requested = False


def handle_signal(signum: int, frame) -> None:
    """Handle SIGINT/SIGTERM for graceful shutdown."""
    global shutdown_requested
    sig_name = signal.Signals(signum).name
    logger.info(f"Received {sig_name}, shutting down gracefully...")
    shutdown_requested = True


# Register signal handlers
signal.signal(signal.SIGINT, handle_signal)
signal.signal(signal.SIGTERM, handle_signal)


async def discover_devices() -> list:
    """
    Discover nearby BLE devices.
    
    Chooses between the simulator and real BleakScanner based on
    the SIMULATION_MODE environment variable.
    
    Returns:
        List of BLE device objects (either SimulatedBLEDevice or bleak.BLEDevice).
    """
    if SIMULATION_MODE:
        logger.info("Using BLE simulator (SIMULATION_MODE=true)")
        from ble_simulator import discover as sim_discover
        return await sim_discover(timeout=SCAN_TIMEOUT)
    else:
        logger.info("Using real BLE scanner (SIMULATION_MODE=false)")
        from bleak import BleakScanner
        return await BleakScanner.discover(timeout=SCAN_TIMEOUT)


async def send_checkin(user_device_id: str) -> bool:
    """
    Send a POST request to the backend API with the device ID.
    
    Args:
        user_device_id: The suffix extracted from the beacon name.
    
    Returns:
        True if the request succeeded, False otherwise.
    """
    if not BACKEND_URL:
        logger.error("BACKEND_URL is not set, skipping API call")
        return False

    if not JWT_TOKEN:
        logger.error("JWT_TOKEN is not set, skipping API call")
        return False

    try:
        response = requests.post(
            BACKEND_URL,
            json={"user_device_id": user_device_id},
            headers={"Authorization": f"Bearer {JWT_TOKEN}"},
            timeout=10,
        )
        logger.info(
            f"Check-in sent: device={user_device_id} | "
            f"status={response.status_code} | url={BACKEND_URL}"
        )
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to send check-in for {user_device_id}: {e}")
        return False


async def scan() -> None:
    """
    Main scanning loop.
    
    Continuously scans for BLE devices, filters for "htp" beacons,
    respects the rescan cooldown, and sends check-in requests.
    """
    logger.info(f"Scanner started | mode={'SIMULATION' if SIMULATION_MODE else 'REAL'} | "
                f"rescan_interval={RESCAN_INTERVAL}s | backend={BACKEND_URL}")

    while not shutdown_requested:
        logger.info("Scanning for nearby BLE devices...")
        
        try:
            devices = await discover_devices()
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            await asyncio.sleep(1)
            continue

        if not devices:
            logger.info("No BLE devices found.")
            await asyncio.sleep(1)
            continue

        now = time.time()
        new_devices_found = 0

        for device in devices:
            # Skip devices without a name
            if not device.name:
                continue

            # Check if the device name starts with "htp" (case-insensitive)
            if not device.name.lower().startswith("htp"):
                continue

            # Extract the suffix after "htp"
            name_suffix = device.name[3:]
            last_seen = seen_names.get(name_suffix)

            # Check cooldown: only trigger if never seen or interval has passed
            if last_seen is None or (now - last_seen) >= RESCAN_INTERVAL:
                seen_names[name_suffix] = now
                new_devices_found += 1
                logger.info(f"New beacon detected: {name_suffix} (RSSI: {getattr(device, 'rssi', 'N/A')})")
                
                success = await send_checkin(name_suffix)
                if success and SIMULATION_MODE:
                    from ble_simulator import get_simulator
                    get_simulator().record_checkin(device.name)
                if not success:
                    logger.warning(f"Check-in failed for {name_suffix}, will retry after cooldown")
            else:
                remaining = int(RESCAN_INTERVAL - (now - last_seen))
                logger.debug(
                    f"Beacon {name_suffix} on cooldown, {remaining}s remaining"
                )

        logger.info(
            f"Scan complete | found {len(devices)} devices | "
            f"{new_devices_found} new check-ins | "
            f"tracking {len(seen_names)} unique beacons"
        )

        # Short pause between scan cycles
        await asyncio.sleep(1)


def main() -> None:
    """
    Entry point with automatic restart on unexpected errors.
    
    Wraps the async scan loop so that if something fatal happens,
    the scanner restarts after a brief delay.
    """
    logger.info("=" * 60)
    logger.info("BLE Presence Scanner starting up")
    logger.info(f"Python: {sys.version}")
    logger.info(f"Simulation mode: {SIMULATION_MODE}")
    logger.info(f"Rescan interval: {RESCAN_INTERVAL}s")
    logger.info(f"Backend URL: {BACKEND_URL}")
    logger.info("=" * 60)

    while not shutdown_requested:
        try:
            asyncio.run(scan())
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
            break
        except Exception as e:
            logger.error(f"Unexpected error: {e}. Restarting in 2 seconds...")
            if not shutdown_requested:
                time.sleep(2)

    logger.info("Scanner stopped.")


if __name__ == "__main__":
    main()
