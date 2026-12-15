
from copy import deepcopy

ROOMS = {
    "owen": {"name": "Owen Building", "code": "OWEN", "total_pcs": 16, "live_pcs": 0},
    "cantor": {"name": "Cantor Building", "code": "CANTOR", "total_pcs": 16, "live_pcs": 6},
    "adsetts": {"name": "Adsetts Learning Centre", "code": "ADSETTS", "total_pcs": 16, "live_pcs": 0},
    "lab1": {"name": "Computing Lab 1", "code": "LAB1", "total_pcs": 16, "live_pcs": 0},
}


def build_inventory():
    inventory = []

    for room_id, room in ROOMS.items():
        for number in range(1, room["total_pcs"] + 1):
            is_live = number <= room["live_pcs"]

            inventory.append({
                "endpoint_id": f"GP-{room['code']}-{number:03d}",
                "room_id": room_id,
                "room_name": room["name"],
                "source": "live" if is_live else "simulated",
                "is_bookable": True,
                "initial_status": "UNKNOWN",
            })

    return inventory


def get_inventory():
    return deepcopy(build_inventory())


def get_room_inventory(room_id):
    return [
        pc for pc in get_inventory()
        if pc["room_id"] == room_id
    ]


def get_inventory_summary():
    items = get_inventory()

    return {
        "total_pcs": len(items),
        "live_pcs": sum(x["source"] == "live" for x in items),
        "simulated_pcs": sum(x["source"] == "simulated" for x in items),
        "bookable_pcs": sum(x["is_bookable"] for x in items),
        "rooms": len(ROOMS),
    }


def seed_inventory():
    from app.extensions import db
    from app.models import Endpoint

    for item in get_inventory():
        row = Endpoint.query.filter_by(
            asset_id=item["endpoint_id"]
        ).first()

        if row is None:
            db.session.add(
                Endpoint(
                    asset_id=item["endpoint_id"],
                    room_id=item["room_id"],
                    room_name=item["room_name"],
                    source_type=item["source"],
                    is_bookable=True,
                )
            )
        else:
            row.room_id = item["room_id"]
            row.room_name = item["room_name"]
            row.source_type = item["source"]
            row.is_bookable = True

    db.session.commit()
