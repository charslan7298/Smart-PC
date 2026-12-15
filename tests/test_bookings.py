from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from app import create_app
from app.extensions import db
from app.models import Endpoint, Telemetry, Booking
from app.services.booking import create_booking

class TestConfig:
    SECRET_KEY = "test-secret-key"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    STUDENT_USERNAME = "student"
    STUDENT_PASSWORD = "student-pass"
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin-pass"
    TELEMETRY_API_TOKEN = "token"
    SMTP_HOST = ""
    SMTP_FROM = ""
    APP_BASE_URL = "http://localhost"
    BOOKING_HOLD_MINUTES = 15
    BOOKING_MIN_MINUTES = 30
    BOOKING_MAX_MINUTES = 240
    CHECK_IN_GRACE_MINUTES = 10
    MAIL_MODE = "console"

def test_overlapping_booking_is_rejected():
    app = create_app(TestConfig)
    with app.app_context():
        endpoint = Endpoint.query.filter_by(asset_id="GP-OWEN-001").one()
        now = datetime.now(timezone.utc)
        db.session.add(Telemetry(endpoint_id=endpoint.id, session_active=False, idle_seconds=None,
                                 cpu_percent=5, ram_percent=20, disk_percent=30, last_heartbeat=now))
        db.session.commit()
        local_now = datetime.now(ZoneInfo("Europe/London"))
        start = (local_now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
        end = (local_now + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
        first, _ = create_booking("GP-OWEN-001", "test@example.com", start, end, "student")
        assert first is not None
        second, message = create_booking("GP-OWEN-001", "other@example.com", start, end, "student")
        assert second is None
        assert "overlapping" in message
        assert Booking.query.count() == 1

def test_live_asset_rejected_even_if_known():
    app = create_app(TestConfig)
    with app.app_context():
        booking, message = create_booking("GP-CANTOR-001", "test@example.com", "2030-01-01T10:00", "2030-01-01T11:00", "student")
        assert booking is None
        assert "not eligible" in message
