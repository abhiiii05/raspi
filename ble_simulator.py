"""
BLE Device Simulator

Simulates a pool of fake BLE beacons that can appear/disappear
to mimic real beacon behavior for testing without hardware.
"""

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Default pool of virtual beacons
DEFAULT_BEACON_POOL = [
    {"name": "htpDESK01", "probability": 0.7},
    {"name": "htpROOM02", "probability": 0.6},
    {"name": "htpLAB03", "probability": 0.5},
    {"name": "htpLOBBY", "probability": 0.8},
    {"name": "htpOFFICE", "probability": 0.7},
    {"name": "htpGUEST", "probability": 0.4},
]


@dataclass
class SimulatedDevice:
    """Represents a virtual BLE beacon."""
    name: str
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    checkin_count: int = 0
    probability: float = 0.5
    in_range: bool = False


class BLESimulator:
    """Manages a pool of virtual BLE devices that randomly appear/disappear."""
    
    def __init__(self, beacon_pool: Optional[List[Dict]] = None, noise_devices: int = 5):
        self.beacon_pool = beacon_pool or DEFAULT_BEACON_POOL
        self.noise_devices = noise_devices
        self.devices: Dict[str, SimulatedDevice] = {}
        self._init_devices()
    
    def _init_devices(self):
        for beacon in self.beacon_pool:
            name = beacon["name"]
            self.devices[name] = SimulatedDevice(
                name=name,
                probability=beacon.get("probability", 0.5),
            )
    
    def get_status(self) -> dict:
        now = time.time()
        return {
            "total_devices": len(self.devices),
            "devices": [
                {
                    "name": d.name,
                    "in_range": d.in_range,
                    "first_seen": d.first_seen,
                    "last_seen": d.last_seen,
                    "checkin_count": d.checkin_count,
                    "probability": d.probability,
                }
                for d in self.devices.values()
            ]
        }
    
    def add_device(self, name: str, probability: float = 0.5):
        if not name.startswith("htp"):
            name = "htp" + name
        self.devices[name] = SimulatedDevice(name=name, probability=probability)
    
    def inject_device(self, name: str):
        if not name.startswith("htp"):
            name = "htp" + name
        if name in self.devices:
            self.devices[name].in_range = True
            self.devices[name].last_seen = time.time()
        else:
            self.add_device(name)
            self.devices[name].in_range = True
    
    def reset(self):
        self.devices.clear()
        self._init_devices()
    
    async def discover(self, timeout: float = 2.0) -> List["SimulatedBLEDevice"]:
        await asyncio.sleep(timeout)
        now = time.time()
        devices = []
        
        for device in self.devices.values():
            was_in_range = device.in_range
            device.in_range = random.random() < device.probability
            
            if device.in_range:
                device.last_seen = now
                if not was_in_range:
                    device.first_seen = now
                devices.append(SimulatedBLEDevice(
                    address=_random_mac(),
                    name=device.name,
                    rssi=random.randint(-90, -30),
                    metadata={},
                ))
        
        for _ in range(self.noise_devices):
            devices.append(SimulatedBLEDevice(
                address=_random_mac(),
                name=random.choice(NOISE_DEVICE_NAMES),
                rssi=random.randint(-90, -30),
                metadata={},
            ))
        
        random.shuffle(devices)
        return devices
    
    def record_checkin(self, device_name: str):
        if device_name in self.devices:
            self.devices[device_name].checkin_count += 1


NOISE_DEVICE_NAMES = [
    "iPhone", "Pixel 7", "Galaxy Watch", "AirPods Pro",
    "Fitbit Charge 5", "Unknown Device", "DESKTOP-ABC",
    "LAPTOP-XYZ", "SmartTV-LG", None,
]


def _random_mac() -> str:
    return ":".join(f"{random.randint(0, 255):02X}" for _ in range(6))


@dataclass
class SimulatedBLEDevice:
    address: str
    name: Optional[str]
    rssi: int
    metadata: dict

    @property
    def details(self) -> dict:
        return self.metadata


_simulator: Optional[BLESimulator] = None


def get_simulator() -> BLESimulator:
    global _simulator
    if _simulator is None:
        _simulator = BLESimulator()
    return _simulator


async def discover(timeout: float = 2.0) -> List[SimulatedBLEDevice]:
    return await get_simulator().discover(timeout)


def inject_device(name: str):
    get_simulator().inject_device(name)


def get_simulator_status() -> dict:
    return get_simulator().get_status()


def reset_simulator():
    global _simulator
    _simulator = BLESimulator()
