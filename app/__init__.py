import secrets
from pathlib import Path
from flask import Flask, session
from .config import Config
from .extensions import db, migrate


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    from . import models  # noqa: F401

    @app.before_request
    def ensure_csrf_token():
        session.setdefault("_csrf_token", secrets.token_urlsafe(32))

    @app.context_processor
    def inject_security_helpers():
        return {"csrf_token": session.get("_csrf_token", "")}

    @app.template_filter("uktime")
    def uk_time(value, fmt="%d/%m/%Y %H:%M"):
        from datetime import timezone
        from zoneinfo import ZoneInfo
        if value is None:
            return "—"
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(ZoneInfo("Europe/London")).strftime(fmt)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    from .routes.main import main_bp
    from .routes.auth import auth_bp
    from .routes.api import api_bp
    from .routes.admin import admin_bp
    from .routes.bookings import bookings_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(bookings_bp)

    @app.cli.command("init-db")
    def init_db_command():
        """Create the local schema and seed the 64 demonstration computers."""
        db.create_all()
        from app.services.inventory import seed_inventory
        seed_inventory()
        print("Database initialised. 64 demonstration computers are registered.")

    @app.cli.command("seed-inventory")
    def seed_inventory_command():
        db.create_all()
        from app.services.inventory import seed_inventory
        seed_inventory()
        print("SmartPC inventory seeded.")

    @app.cli.command("update-booking-states")
    def update_booking_states_command():
        from app.services.booking import update_booking_states
        update_booking_states()
        print("Booking lifecycle states updated.")

    # Laptop development uses SQLite and needs to work on first launch.
    # PostgreSQL is deliberately migration-managed and is never auto-created here.
    if app.config.get("TESTING") or (
        app.config.get("AUTO_INIT_SQLITE", False)
        and str(app.config["SQLALCHEMY_DATABASE_URI"]).startswith("sqlite:")
    ):
        with app.app_context():
            db.create_all()
            # Lightweight laptop upgrade for databases created by the previous build.
            from sqlalchemy import inspect, text
            inspector = inspect(db.engine)
            if "bookings" in inspector.get_table_names():
                columns = {c["name"] for c in inspector.get_columns("bookings")}
                if "student_id" not in columns and str(app.config["SQLALCHEMY_DATABASE_URI"]).startswith("sqlite:"):
                    db.session.execute(text("ALTER TABLE bookings ADD COLUMN student_id INTEGER"))
                    db.session.commit()
            from app.services.inventory import seed_inventory
            seed_inventory()

    return app
