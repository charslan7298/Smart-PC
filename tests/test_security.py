import re
from app import create_app

class TestConfig:
    SECRET_KEY = "test-secret-key-for-tests-only"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    STUDENT_USERNAME = "student"
    STUDENT_PASSWORD = "student-test-password"
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin-test-password"
    TELEMETRY_API_TOKEN = "telemetry-test-token"
    SESSION_COOKIE_SECURE = False
    SMTP_HOST = ""
    SMTP_FROM = ""
    APP_BASE_URL = "http://localhost"
    MAIL_MODE = "console"
    BOOKING_HOLD_MINUTES = 15
    BOOKING_MIN_MINUTES = 30
    BOOKING_MAX_MINUTES = 240
    CHECK_IN_GRACE_MINUTES = 10

def make_client():
    app = create_app(TestConfig)
    return app, app.test_client()

def login(client, username, password):
    page = client.get("/login")
    token = re.search(rb'name="_csrf_token" value="([^"]+)"', page.data).group(1).decode()
    return client.post("/login", data={"username": username, "password": password, "_csrf_token": token})

def test_student_cannot_open_admin():
    app, client = make_client()
    assert login(client, "student", "student-test-password").status_code == 302
    assert client.get("/admin/").status_code == 403

def test_admin_can_open_admin():
    app, client = make_client()
    assert login(client, "admin", "admin-test-password").status_code == 302
    assert client.get("/admin/").status_code == 200

def test_telemetry_requires_token():
    app, client = make_client()
    assert client.post("/api/telemetry", json={}).status_code == 401

def test_telemetry_accepts_valid_token_and_registered_asset():
    app, client = make_client()
    response = client.post("/api/telemetry", headers={"X-Telemetry-Token": "telemetry-test-token"}, json={
        "endpoint_id": "GP-OWEN-001", "room_id": "owen", "session_active": False,
        "idle_seconds": None, "cpu_percent": 10, "ram_percent": 20, "disk_percent": 30})
    assert response.status_code == 202

def test_student_api_does_not_expose_metrics_or_sessions():
    app, client = make_client()
    login(client, "student", "student-test-password")
    response = client.get("/api/rooms/owen")
    assert response.status_code == 200
    payload = str(response.get_json()).lower()
    for forbidden in ("cpu", "ram", "disk", "idle_seconds", "session_active", "last_heartbeat"):
        assert forbidden not in payload

def test_login_requires_csrf():
    app, client = make_client()
    assert client.post("/login", data={"username": "student", "password": "student-test-password"}).status_code == 400

def test_live_endpoint_cannot_be_booked():
    app, client = make_client()
    login(client, "student", "student-test-password")
    response = client.get("/bookings/new/GP-CANTOR-001")
    assert response.status_code == 302
