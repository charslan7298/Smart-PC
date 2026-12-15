from datetime import datetime, timezone
from math import isfinite
from app.extensions import db
from app.models import Endpoint, Telemetry
from app.services.occupancy import classify

class EndpointStore:
    def clear(self):
        Telemetry.query.delete()
        db.session.commit()

    def ingest(self, data, now=None):
        required = {"endpoint_id", "room_id", "session_active", "cpu_percent", "ram_percent", "disk_percent"}
        missing = required - data.keys()
        if missing:
            return False, f"Missing fields: {sorted(missing)}"
        asset_id = str(data["endpoint_id"]).strip()
        room_id = str(data["room_id"]).strip()
        endpoint = Endpoint.query.filter_by(asset_id=asset_id).first()
        if endpoint is None:
            return False, "Endpoint is not registered"
        if endpoint.room_id != room_id:
            return False, "Endpoint is not registered in this room"
        active = data["session_active"]
        if not isinstance(active, bool):
            return False, "session_active must be a boolean"
        idle = data.get("idle_seconds")
        if active and (not isinstance(idle, (int, float)) or isinstance(idle, bool) or not isfinite(float(idle)) or idle < 0):
            return False, "idle_seconds must be a non-negative number"
        if not active and idle is not None:
            return False, "idle_seconds must be null when session_active is false"
        try:
            cpu, ram, disk = [float(data[k]) for k in ("cpu_percent", "ram_percent", "disk_percent")]
        except (TypeError, ValueError):
            return False, "cpu/ram/disk must be numbers"
        if any(not isfinite(v) or not 0 <= v <= 100 for v in (cpu, ram, disk)):
            return False, "CPU, RAM and disk percentages must be between 0 and 100"
        row = Telemetry.query.filter_by(endpoint_id=endpoint.id).first()
        if row is None:
            row = Telemetry(endpoint_id=endpoint.id)
        row.session_active = active
        row.idle_seconds = float(idle) if idle is not None else None
        row.cpu_percent, row.ram_percent, row.disk_percent = round(cpu, 1), round(ram, 1), round(disk, 1)
        row.last_heartbeat = now or datetime.now(timezone.utc)
        db.session.add(row)
        db.session.commit()
        return True, "ok"

    def get_all(self, now=None):
        current = now or datetime.now(timezone.utc)
        rows = db.session.query(Endpoint, Telemetry).outerjoin(Telemetry).all()
        result = []
        for endpoint, telemetry in rows:
            heartbeat = telemetry.last_heartbeat if telemetry else None
            if heartbeat is not None and heartbeat.tzinfo is None:
                heartbeat = heartbeat.replace(tzinfo=timezone.utc)
            status = "UNKNOWN" if telemetry is None else classify(
                heartbeat, telemetry.session_active, telemetry.idle_seconds, now=current)
            result.append({"endpoint_id": endpoint.asset_id, "room_id": endpoint.room_id,
                           "source": endpoint.source_type, "occupancy": status,
                           "is_bookable": endpoint.is_bookable})
        return result

    def get_admin_overview(self, now=None):
        current = now or datetime.now(timezone.utc)
        rows = db.session.query(Endpoint, Telemetry).outerjoin(Telemetry).all()
        result = []
        for endpoint, telemetry in rows:
            heartbeat = telemetry.last_heartbeat if telemetry else None
            if heartbeat is not None and heartbeat.tzinfo is None:
                heartbeat = heartbeat.replace(tzinfo=timezone.utc)
            status = "UNKNOWN" if telemetry is None else classify(
                heartbeat, telemetry.session_active, telemetry.idle_seconds, now=current)
            result.append({"endpoint_id": endpoint.asset_id, "room_id": endpoint.room_id,
                           "source": endpoint.source_type, "status": status,
                           "last_heartbeat": telemetry.last_heartbeat.strftime("%Y-%m-%d %H:%M:%S UTC") if telemetry else "Never"})
        return result

store = EndpointStore()
