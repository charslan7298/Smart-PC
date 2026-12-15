import pytest
from app import create_app
from app.services.data import get_all_rooms, get_room, get_summary
from app.services.store import store

class TestConfig:
    SECRET_KEY = "test"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    STUDENT_USERNAME = "student"
    STUDENT_PASSWORD = "student-pass"
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin-pass"
    TELEMETRY_API_TOKEN = "token"
    MAIL_MODE = "console"

@pytest.fixture(autouse=True)
def app_context():
    app = create_app(TestConfig)
    with app.app_context():
        store.clear()
        yield

def test_all_rooms_show_complete_inventory():
    rooms = get_all_rooms()
    assert len(rooms) == 4
    assert sum(room["total"] for room in rooms) == 64

def test_each_room_contains_16_computers():
    assert all(len(room["pcs"]) == 16 for room in get_all_rooms())

def test_cantor_contains_six_live_and_ten_simulated():
    room = get_room("cantor")
    assert sum(pc["source"] == "live" for pc in room["pcs"]) == 6
    assert sum(pc["source"] == "simulated" for pc in room["pcs"]) == 10

def test_missing_telemetry_is_unknown():
    assert all(pc["status"] == "UNKNOWN" for pc in get_room("owen")["pcs"])

def test_room_totals_include_unknown():
    room = get_room("owen")
    assert room["unknown"] == 16
    assert room["free"] == 0

def test_summary_totals_are_correct():
    summary = get_summary()
    assert summary["total_pcs"] == 64
    assert summary["total_rooms"] == 4
    assert summary["total_unknown"] == 64

def test_invalid_room_returns_none():
    assert get_room("invalid-room") is None


def test_computers_are_sorted_by_status():
    from datetime import datetime, timezone
    from app.services.data import get_room
    available = {"endpoint_id": "GP-OWEN-003", "room_id": "owen", "session_active": False,
                 "idle_seconds": None, "cpu_percent": 5, "ram_percent": 20, "disk_percent": 30}
    in_use = {"endpoint_id": "GP-OWEN-002", "room_id": "owen", "session_active": True,
              "idle_seconds": 30, "cpu_percent": 5, "ram_percent": 20, "disk_percent": 30}
    assert store.ingest(in_use)[0]
    assert store.ingest(available)[0]
    statuses = [pc["status"] for pc in get_room("owen")["pcs"]]
    assert statuses[:2] == ["AVAILABLE", "IN_USE"]
    assert statuses[-1] == "UNKNOWN"
