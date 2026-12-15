from datetime import datetime, timedelta, timezone
from app.services.occupancy import classify


def test_recent_inactive_endpoint_is_available():
    now = datetime.now(timezone.utc)
    assert classify(now, False, None, now=now) == "AVAILABLE"


def test_recent_active_endpoint_is_in_use():
    now = datetime.now(timezone.utc)
    assert classify(now, True, 30, now=now) == "IN_USE"


def test_long_idle_session_is_unclear():
    now = datetime.now(timezone.utc)
    assert classify(now, True, 700, now=now) == "IDLE_UNCLEAR"


def test_stale_heartbeat_is_offline():
    now = datetime.now(timezone.utc)
    assert classify(now - timedelta(seconds=31), False, None, now=now) == "OFFLINE"


def test_missing_or_future_heartbeat_is_unknown():
    now = datetime.now(timezone.utc)
    assert classify(None, False, None, now=now) == "UNKNOWN"
    assert classify(now + timedelta(seconds=1), False, None, now=now) == "UNKNOWN"


def test_invalid_idle_value_is_unknown():
    now = datetime.now(timezone.utc)
    assert classify(now, True, float("nan"), now=now) == "UNKNOWN"
