import json
import os
import random
import time
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from dotenv import load_dotenv
from app.services.inventory import get_inventory

load_dotenv()
TELEMETRY_URL = os.getenv("TELEMETRY_URL", "http://127.0.0.1:5000/api/telemetry")
TELEMETRY_API_TOKEN = os.getenv("TELEMETRY_API_TOKEN", "")
INTERVAL_SECONDS = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "10"))

if not TELEMETRY_API_TOKEN:
    raise SystemExit("Set TELEMETRY_API_TOKEN in .env before starting the simulator.")

SIMULATED_ENDPOINTS = [pc for pc in get_inventory() if pc["source"] == "simulated"]

def make_payload(endpoint):
    # Synthetic state distribution for demonstration and test purposes only.
    state = random.choices(("AVAILABLE", "IN_USE", "IDLE_UNCLEAR"), weights=(55, 35, 10))[0]
    if state == "AVAILABLE":
        active, idle = False, None
    elif state == "IN_USE":
        active, idle = True, random.randint(0, 599)
    else:
        active, idle = True, random.randint(600, 3600)
    return {
        "endpoint_id": endpoint["endpoint_id"],
        "room_id": endpoint["room_id"],
        "session_active": active,
        "idle_seconds": idle,
        "cpu_percent": round(random.uniform(3, 75), 1),
        "ram_percent": round(random.uniform(20, 85), 1),
        "disk_percent": round(random.uniform(25, 80), 1),
    }

def send(payload):
    body = json.dumps(payload).encode("utf-8")
    request = Request(TELEMETRY_URL, data=body, headers={
        "Content-Type": "application/json",
        "X-Telemetry-Token": TELEMETRY_API_TOKEN,
    }, method="POST")
    with urlopen(request, timeout=5) as response:
        return response.status

def main():
    print(f"SmartPC simulator: {len(SIMULATED_ENDPOINTS)} simulated endpoints, interval {INTERVAL_SECONDS}s")
    while True:
        accepted = 0
        for endpoint in SIMULATED_ENDPOINTS:
            try:
                if send(make_payload(endpoint)) in (200, 202):
                    accepted += 1
            except (HTTPError, URLError, TimeoutError) as exc:
                print(f"Telemetry failed for {endpoint['endpoint_id']}: {exc}")
        print(f"Sent telemetry for {accepted}/{len(SIMULATED_ENDPOINTS)} simulated computers")
        time.sleep(INTERVAL_SECONDS)

if __name__ == "__main__":
    main()
