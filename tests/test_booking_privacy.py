import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app import create_app
from app.models import EmailOutbox
from app.extensions import db


class TestConfig:
    SECRET_KEY = "privacy-test-secret"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    STUDENT_USERNAME = "student"
    STUDENT_PASSWORD = "student-pass"
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin-pass"
    TELEMETRY_API_TOKEN = "telemetry-token"
    MAIL_MODE = "console"
    APP_BASE_URL = "http://localhost"
    BOOKING_HOLD_MINUTES = 15
    BOOKING_MIN_MINUTES = 30
    BOOKING_MAX_MINUTES = 240
    CHECK_IN_GRACE_MINUTES = 10


def _csrf(response):
    match = re.search(rb'name="_csrf_token" value="([^"]+)"', response.data)
    assert match
    return match.group(1).decode()


def _login(client):
    page = client.get("/login")
    return client.post("/login", data={"username": "student", "password": "student-pass",
                                       "_csrf_token": _csrf(page)})


def test_email_is_not_trusted_until_verification():
    app = create_app(TestConfig)
    client = app.test_client()
    _login(client)
    telemetry = {"endpoint_id": "GP-OWEN-001", "room_id": "owen", "session_active": False,
                 "idle_seconds": None, "cpu_percent": 10, "ram_percent": 20, "disk_percent": 30}
    response = client.post("/api/telemetry", json=telemetry,
                           headers={"X-Telemetry-Token": "telemetry-token"})
    assert response.status_code == 202

    page = client.get("/bookings/new/GP-OWEN-001")
    local_start = datetime.now(ZoneInfo("Europe/London")).replace(second=0, microsecond=0) + timedelta(hours=2)
    local_end = local_start + timedelta(minutes=30)
    response = client.post("/bookings/new/GP-OWEN-001", data={
        "_csrf_token": _csrf(page), "email": "someone-else@example.test",
        "start_at": local_start.strftime("%Y-%m-%dT%H:%M"),
        "end_at": local_end.strftime("%Y-%m-%dT%H:%M"),
    })
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert "student_email" not in session

    with app.app_context():
        outbox = EmailOutbox.query.one()
        token = re.search(r"/bookings/verify/([^\s]+)", outbox.body).group(1)

    verify_page = client.get(f"/bookings/verify/{token}")
    verified = client.post(f"/bookings/verify/{token}", data={"_csrf_token": _csrf(verify_page)})
    assert verified.status_code == 302
    with client.session_transaction() as session:
        assert session["student_email"] == "someone-else@example.test"
