from app.services.store import store
from app.services.inventory import ROOMS, get_inventory

STATUS_ORDER = {"AVAILABLE": 0, "IN_USE": 1, "IDLE_UNCLEAR": 2, "UNKNOWN": 3, "OFFLINE": 4}


def _build_room(room_id, telemetry_records):
    room = ROOMS[room_id]
    by_id = {record["endpoint_id"]: record for record in telemetry_records}
    computers = []
    for item in get_inventory():
        if item["room_id"] != room_id:
            continue
        telemetry = by_id.get(item["endpoint_id"], {})
        computers.append({
            "id": item["endpoint_id"],
            "status": telemetry.get("occupancy", "UNKNOWN"),
            "is_bookable": item["is_bookable"],
            "source": item["source"],
        })
    computers.sort(key=lambda pc: (STATUS_ORDER.get(pc["status"], 99), pc["id"]))
    counts = {status: sum(pc["status"] == status for pc in computers) for status in STATUS_ORDER}
    return {
        "id": room_id, "name": room["name"], "total": room["total_pcs"],
        "free": counts["AVAILABLE"], "available": counts["AVAILABLE"],
        "in_use": counts["IN_USE"], "idle_unclear": counts["IDLE_UNCLEAR"],
        "offline": counts["OFFLINE"], "unknown": counts["UNKNOWN"],
        "pcs": computers,
    }


def get_all_rooms():
    records = store.get_all()
    return [_build_room(room_id, records) for room_id in ROOMS]


def get_room(room_id):
    if room_id not in ROOMS:
        return None
    return _build_room(room_id, store.get_all())


def get_summary():
    rooms = get_all_rooms()
    totals = {key: sum(room[key] for room in rooms) for key in
              ("free", "in_use", "idle_unclear", "offline", "unknown", "total")}
    return {
        "total_free": totals["free"],
        "total_available": totals["free"],
        "total_in_use": totals["in_use"],
        "total_idle_unclear": totals["idle_unclear"],
        "total_offline": totals["offline"],
        "total_unknown": totals["unknown"],
        "total_pcs": sum(room["total"] for room in rooms),
        "total_rooms": len(rooms),
    }
