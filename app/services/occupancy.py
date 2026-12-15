from datetime import datetime, timezone
from math import isfinite
from flask import current_app, has_app_context

AVAILABLE = "AVAILABLE"
IN_USE = "IN_USE"
IDLE_UNCLEAR = "IDLE_UNCLEAR"
OFFLINE = "OFFLINE"
UNKNOWN = "UNKNOWN"


def classify(last_heartbeat, session_active, idle_seconds, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(last_heartbeat, datetime) or last_heartbeat.tzinfo is None or now.tzinfo is None:
        return UNKNOWN
    age = (now - last_heartbeat).total_seconds()
    if not isfinite(age) or age < 0:
        return UNKNOWN
    offline_after = current_app.config.get("OFFLINE_THRESHOLD_SECONDS", 30) if has_app_context() else 30
    idle_after = current_app.config.get("IDLE_THRESHOLD_SECONDS", 600) if has_app_context() else 600
    if age >= offline_after:
        return OFFLINE
    if not isinstance(session_active, bool):
        return UNKNOWN
    if session_active is False:
        return AVAILABLE if idle_seconds is None else UNKNOWN
    if isinstance(idle_seconds, bool) or not isinstance(idle_seconds, (int, float)):
        return UNKNOWN
    if not isfinite(float(idle_seconds)) or idle_seconds < 0:
        return UNKNOWN
    return IDLE_UNCLEAR if idle_seconds >= idle_after else IN_USE
