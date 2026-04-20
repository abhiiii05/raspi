"""
Mock Backend API Server with Dashboard

A lightweight async HTTP server (FastAPI) that accepts check-in POST requests
from the BLE scanner, logs all events, and serves a real-time visual dashboard.

Endpoints:
    POST /checkin   - Accepts a device check-in with JWT auth
    GET  /log       - Returns all received events (for debugging)
    GET  /dashboard - Real-time visual dashboard
    GET  /sim/status - Simulator state
    POST /sim/add-device - Add a device to simulator
    POST /sim/clear - Reset simulator and events
"""

import os
import time
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

app = FastAPI(title="BLE Presence Mock Backend", version="1.0.0")

event_log: List[dict] = []
start_time = time.time()


class CheckInRequest(BaseModel):
    user_device_id: str


@app.post("/checkin")
async def checkin(request: CheckInRequest, authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    
    token = authorization[len("Bearer "):]
    if not token.strip():
        raise HTTPException(status_code=401, detail="Empty JWT token")
    
    if not request.user_device_id.strip():
        raise HTTPException(status_code=400, detail="user_device_id must be non-empty")
    
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "epoch": time.time(),
        "user_device_id": request.user_device_id,
        "token_preview": token[:8] + "..." if len(token) > 8 else token,
        "status": "accepted",
    }
    event_log.append(event)
    
    print(f"[BACKEND] Check-in: device={request.user_device_id}")
    
    return JSONResponse(status_code=200, content={"status": "ok", "received": request.user_device_id, "timestamp": event["timestamp"]})


@app.get("/log")
async def get_log():
    return JSONResponse(status_code=200, content={"total_events": len(event_log), "events": event_log})


@app.get("/health")
async def health():
    return JSONResponse(status_code=200, content={"status": "healthy", "service": "ble-presence-mock-backend"})


@app.get("/sim/status")
async def sim_status():
    from ble_simulator import get_simulator_status
    return JSONResponse(status_code=200, content=get_simulator_status())


@app.post("/sim/add-device")
async def sim_add_device(name: str = "htpTEST01"):
    from ble_simulator import inject_device
    inject_device(name)
    return JSONResponse(status_code=200, content={"status": "ok", "device_injected": name})


@app.post("/sim/clear")
async def sim_clear():
    global event_log
    event_log = []
    from ble_simulator import reset_simulator
    reset_simulator()
    return JSONResponse(status_code=200, content={"status": "ok", "message": "All events cleared and simulator reset"})


@app.get("/dashboard")
async def dashboard():
    html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BLE Presence Dashboard</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { 
            font-family: 'Segoe UI', system-ui, sans-serif; 
            background: #0d1117; 
            color: #c9d1d9; 
            min-height: 100vh;
        }
        .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
        
        /* Header */
        .header { 
            background: #161b22; 
            border: 1px solid #30363d; 
            border-radius: 8px; 
            padding: 20px; 
            margin-bottom: 20px;
            display: flex; justify-content: space-between; align-items: center;
        }
        .status-badge { 
            display: flex; align-items: center; gap: 8px;
            font-size: 18px; font-weight: 600;
        }
        .status-dot { width: 12px; height: 12px; border-radius: 50%; background: #2ea043; animation: pulse 2s infinite; }
        .status-dot.offline { background: #f85149; animation: none; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        
        /* Stats */
        .stats { display: flex; gap: 30px; }
        .stat { text-align: center; }
        .stat-value { font-size: 28px; font-weight: 700; color: #58a6ff; }
        .stat-label { font-size: 12px; color: #8b949e; text-transform: uppercase; }
        
        /* Main Grid */
        .main-grid { display: grid; grid-template-columns: 1fr 350px; gap: 20px; }
        
        /* Device Cards */
        .panel { 
            background: #161b22; 
            border: 1px solid #30363d; 
            border-radius: 8px; 
            padding: 20px; 
        }
        .panel-title { 
            font-size: 14px; font-weight: 600; 
            color: #8b949e; 
            text-transform: uppercase; 
            margin-bottom: 15px;
            display: flex; justify-content: space-between; align-items: center;
        }
        
        .device-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
        .device-card { 
            background: #21262d; 
            border: 1px solid #30363d; 
            border-radius: 6px; 
            padding: 15px;
            transition: all 0.3s ease;
        }
        .device-card.active { border-color: #2ea043; }
        .device-card.inactive { opacity: 0.6; }
        
        .device-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .device-id { font-family: 'Consolas', monospace; font-size: 16px; font-weight: 600; color: #58a6ff; }
        .device-status { font-size: 12px; padding: 3px 8px; border-radius: 12px; }
        .device-status.active { background: #238636; color: #fff; }
        .device-status.inactive { background: #30363d; color: #8b949e; }
        
        .device-stats { display: flex; gap: 20px; font-size: 13px; color: #8b949e; }
        
        /* Events */
        .event-list { max-height: 500px; overflow-y: auto; }
        .event-item { 
            padding: 10px; 
            border-bottom: 1px solid #30363d;
            font-family: 'Consolas', monospace; 
            font-size: 13px;
            animation: fadeIn 0.3s ease;
        }
        .event-item:last-child { border-bottom: none; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(-5px); } to { opacity: 1; transform: translateY(0); } }
        .event-time { color: #8b949e; }
        .event-device { color: #58a6ff; }
        .event-status { color: #2ea043; }
        
        /* Controls */
        .controls { margin-top: 15px; }
        .btn {
            background: #238636; color: #fff; border: none;
            padding: 8px 16px; border-radius: 6px; cursor: pointer;
            font-size: 13px; transition: background 0.2s;
        }
        .btn:hover { background: #2ea043; }
        .btn-danger { background: #f85149; }
        .btn-danger:hover { background: #da3633; }
        .btn-secondary { background: #30363d; }
        .btn-secondary:hover { background: #484f58; }
        
        input[type="text"] {
            background: #0d1117; border: 1px solid #30363d;
            color: #c9d1d9; padding: 8px 12px; border-radius: 6px;
            width: 150px;
        }
        
        .config-info { 
            background: #21262d; padding: 10px; border-radius: 6px; 
            font-size: 13px; margin-bottom: 15px; 
        }
        .config-info span { color: #58a6ff; font-family: monospace; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="status-badge">
                <div class="status-dot" id="statusDot"></div>
                <span id="statusText">SIMULATION RUNNING</span>
            </div>
            <div class="stats">
                <div class="stat">
                    <div class="stat-value" id="totalEvents">0</div>
                    <div class="stat-label">Total Check-ins</div>
                </div>
                <div class="stat">
                    <div class="stat-value" id="activeDevices">0</div>
                    <div class="stat-label">Active Devices</div>
                </div>
                <div class="stat">
                    <div class="stat-value" id="currentTime">--:--:--</div>
                    <div class="stat-label">Current Time</div>
                </div>
            </div>
        </div>
        
        <div class="main-grid">
            <div>
                <div class="panel">
                    <div class="panel-title">
                        <span>Live Device Feed</span>
                        <span style="font-size:12px;color:#8b949e;">Auto-refreshes every 2s</span>
                    </div>
                    <div class="device-grid" id="deviceFeed">
                        <div style="color:#8b949e;padding:20px;">Loading devices...</div>
                    </div>
                </div>
            </div>
            
            <div>
                <div class="panel">
                    <div class="panel-title">Simulator Controls</div>
                    <div class="config-info">
                        Rescan Interval: <span id="rescanInterval">10s</span>
                    </div>
                    <div style="display:flex;gap:10px;margin-bottom:15px;">
                        <input type="text" id="deviceName" placeholder="htpTEST01" value="htpTEST01">
                        <button class="btn" onclick="addDevice()">Add Device</button>
                    </div>
                    <button class="btn btn-danger" onclick="clearAll()">Clear All Events</button>
                </div>
                
                <div class="panel" style="margin-top:20px;">
                    <div class="panel-title">Recent Events</div>
                    <div class="event-list" id="eventList">
                        <div style="color:#8b949e;padding:10px;">No events yet...</div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        const rescanInterval = 10;
        let lastEventTime = Date.now();
        
        function formatTime(ts) {
            const d = new Date(ts);
            return d.toLocaleTimeString('en-US', {hour12:false});
        }
        
        async function fetchData() {
            try {
                const [simRes, logRes] = await Promise.all([
                    fetch('/sim/status'),
                    fetch('/log')
                ]);
                const simData = await simRes.json();
                const logData = await logRes.json();
                
                updateDevices(simData.devices || []);
                updateEvents(logData.events || []);
                updateStats(logData.total_events || 0, simData.devices?.filter(d => d.in_range).length || 0);
            } catch(e) {
                console.error('Fetch error:', e);
            }
        }
        
        function updateDevices(devices) {
            const container = document.getElementById('deviceFeed');
            if (!devices.length) {
                container.innerHTML = '<div style="color:#8b949e;padding:20px;">No devices in pool</div>';
                return;
            }
            
            container.innerHTML = devices.map(d => {
                const isActive = d.in_range;
                const firstSeen = formatTime(d.first_seen * 1000);
                const lastSeen = formatTime(d.last_seen * 1000);
                return `
                    <div class="device-card ${isActive ? 'active' : 'inactive'}">
                        <div class="device-header">
                            <span class="device-id">${d.name}</span>
                            <span class="device-status ${isActive ? 'active' : 'inactive'}">
                                ${isActive ? '🟢 Active' : '⚫ Gone'}
                            </span>
                        </div>
                        <div class="device-stats">
                            <span>First: ${firstSeen}</span>
                            <span>Last: ${lastSeen}</span>
                            <span>Check-ins: ${d.checkin_count}</span>
                        </div>
                    </div>
                `;
            }).join('');
        }
        
        function updateEvents(events) {
            const container = document.getElementById('eventList');
            const recent = events.slice(-20).reverse();
            
            if (!recent.length) {
                container.innerHTML = '<div style="color:#8b949e;padding:10px;">No events yet...</div>';
                return;
            }
            
            container.innerHTML = recent.map(e => `
                <div class="event-item">
                    <span class="event-time">[${formatTime(e.epoch * 1000)}]</span>
                    <span class="event-device">Device ${e.user_device_id}</span>
                    checked in →
                    <span class="event-status">${e.status}</span>
                </div>
            `).join('');
            
            if (events.length > 0) {
                lastEventTime = Date.now();
            }
        }
        
        function updateStats(total, active) {
            document.getElementById('totalEvents').textContent = total;
            document.getElementById('activeDevices').textContent = active;
            document.getElementById('currentTime').textContent = new Date().toLocaleTimeString('en-US', {hour12:false});
            
            const timeSinceEvent = (Date.now() - lastEventTime) / 1000;
            const dot = document.getElementById('statusDot');
            const text = document.getElementById('statusText');
            
            if (timeSinceEvent > 10) {
                dot.classList.add('offline');
                text.textContent = 'OFFLINE';
            } else {
                dot.classList.remove('offline');
                text.textContent = 'SIMULATION RUNNING';
            }
        }
        
        async function addDevice() {
            const name = document.getElementById('deviceName').value || 'htpTEST01';
            await fetch('/sim/add-device?name=' + encodeURIComponent(name), {method:'POST'});
        }
        
        async function clearAll() {
            if (confirm('Clear all events and reset simulator?')) {
                await fetch('/sim/clear', {method:'POST'});
            }
        }
        
        setInterval(fetchData, 2000);
        fetchData();
    </script>
</body>
</html>'''
    return HTMLResponse(content=html)


@app.get("/")
async def root():
    return JSONResponse(status_code=200, content={"service": "BLE Presence Mock Backend", "version": "1.0.0", "endpoints": {"POST /checkin": "Submit device check-in", "GET /log": "View all events", "GET /dashboard": "Visual dashboard", "GET /sim/status": "Simulator state", "POST /sim/add-device": "Inject device", "POST /sim/clear": "Clear all"}})


def main():
    import uvicorn
    port = int(os.getenv("MOCK_BACKEND_PORT", "8000"))
    host = os.getenv("MOCK_BACKEND_HOST", "127.0.0.1")
    print(f"[BACKEND] Starting on http://{host}:{port}")
    print(f"[BACKEND] Dashboard: http://{host}:{port}/dashboard")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
