import asyncio
from bleak import BleakScanner
import requests
import os
from dotenv import load_dotenv
import time

load_dotenv()
jwt_token = os.getenv("JWT_TOKEN")

# read rescan interval (in seconds) from env, default 60
try:
    RESCAN_INTERVAL = int(os.getenv("RESCAN_INTERVAL", "60"))
except ValueError:
    RESCAN_INTERVAL = 60

# now we store device name -> last_seen timestamp
seen_names = {}

async def scan():
    while True:
        print("Scanning for nearby BLE servers...\n")
        devices = await BleakScanner.discover(timeout=2)

        if not devices:
            print("No BLE devices found.")
            return

        now = time.time()

        for d in devices:
            if d.name and d.name.lower().startswith("htp"):
                name_suffix = d.name[3:]
                last_seen = seen_names.get(name_suffix)

                if last_seen is None or (now - last_seen) >= RESCAN_INTERVAL:
                    seen_names[name_suffix] = now
                    print(f"New device found: {name_suffix}")

                    try:
                        response = requests.post(
                            os.getenv("BACKEND_URL"),
                            json={"user_device_id": name_suffix},
                            headers={"Authorization": f"Bearer {jwt_token}"}
                        )
                        print(f"Request sent, status: {response.status_code}")
                    except Exception as e:
                        print(f"Failed to send request: {e}")
                # else -> ignore, cooldown not elapsed

        # small delay before next scan iteration
        await asyncio.sleep(1)

if __name__ == "__main__":
    while True:
        try:
            asyncio.run(scan())
        except Exception as e:
            print(f"Error occurred: {e}. Restarting in 2 seconds...")
            time.sleep(2)
