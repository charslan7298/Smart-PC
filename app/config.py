import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    DEBUG = env_bool("DEBUG", False)
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///smartpc.sqlite3")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    AUTO_INIT_SQLITE = env_bool("AUTO_INIT_SQLITE", True)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = env_bool("COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    MAX_CONTENT_LENGTH = 16 * 1024
    JSON_SORT_KEYS = False

    TELEMETRY_API_TOKEN = os.getenv("TELEMETRY_API_TOKEN", "")
    STUDENT_USERNAME = os.getenv("STUDENT_USERNAME", "student")
    STUDENT_PASSWORD = os.getenv("STUDENT_PASSWORD", "")
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    MAIL_MODE = os.getenv("MAIL_MODE", "console").strip().lower()
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM = os.getenv("SMTP_FROM", "")
    SMTP_USE_TLS = env_bool("SMTP_USE_TLS", True)
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:5000")

    OFFLINE_THRESHOLD_SECONDS = int(os.getenv("OFFLINE_THRESHOLD_SECONDS", "30"))
    IDLE_THRESHOLD_SECONDS = int(os.getenv("IDLE_THRESHOLD_SECONDS", "600"))
    BOOKING_HOLD_MINUTES = int(os.getenv("BOOKING_HOLD_MINUTES", "15"))
    BOOKING_MIN_MINUTES = int(os.getenv("BOOKING_MIN_MINUTES", "30"))
    BOOKING_MAX_MINUTES = int(os.getenv("BOOKING_MAX_MINUTES", "240"))
    CHECK_IN_GRACE_MINUTES = int(os.getenv("CHECK_IN_GRACE_MINUTES", "10"))
    ACCOUNT_VERIFICATION_HOURS = int(os.getenv("ACCOUNT_VERIFICATION_HOURS", "24"))
    ENABLE_SIMULATOR = env_bool("ENABLE_SIMULATOR", True)
