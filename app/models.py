from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, Index, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy import func
from .extensions import db


def utcnow():
    return datetime.now(timezone.utc)

class Endpoint(db.Model):
    __tablename__ = "endpoints"
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.String(40), unique=True, nullable=False, index=True)
    room_id = db.Column(db.String(30), nullable=False, index=True)
    room_name = db.Column(db.String(120), nullable=False)
    source_type = db.Column(db.String(20), nullable=False)
    is_bookable = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    telemetry = db.relationship("Telemetry", back_populates="endpoint", uselist=False, cascade="all, delete-orphan")

class Telemetry(db.Model):
    __tablename__ = "telemetry"
    id = db.Column(db.Integer, primary_key=True)
    endpoint_id = db.Column(db.Integer, db.ForeignKey("endpoints.id", ondelete="CASCADE"), unique=True, nullable=False)
    session_active = db.Column(db.Boolean, nullable=False)
    idle_seconds = db.Column(db.Float, nullable=True)
    cpu_percent = db.Column(db.Float, nullable=False)
    ram_percent = db.Column(db.Float, nullable=False)
    disk_percent = db.Column(db.Float, nullable=False)
    last_heartbeat = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    endpoint = db.relationship("Endpoint", back_populates="telemetry")


class StudentAccount(db.Model):
    __tablename__ = "student_accounts"
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    verification_token_hash = db.Column(db.String(64), nullable=True, unique=True)
    verification_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    bookings = db.relationship("Booking", back_populates="student")

class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(24), unique=True, nullable=False, index=True)
    endpoint_id = db.Column(db.Integer, db.ForeignKey("endpoints.id", ondelete="RESTRICT"), nullable=False, index=True)
    student_email = db.Column(db.String(254), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student_accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    start_at = db.Column(db.DateTime(timezone=True), nullable=False)
    end_at = db.Column(db.DateTime(timezone=True), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="PENDING_VERIFICATION", index=True)
    verification_token_hash = db.Column(db.String(64), nullable=True)
    verification_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    checked_in_at = db.Column(db.DateTime(timezone=True), nullable=True)
    no_show_recorded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    cancellation_reason = db.Column(db.String(300), nullable=True)
    notification_status = db.Column(db.String(20), nullable=False, default="PENDING")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    endpoint = db.relationship("Endpoint")
    student = db.relationship("StudentAccount", back_populates="bookings")
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="ck_booking_end_after_start"),
        CheckConstraint("status IN ('PENDING_VERIFICATION','CONFIRMED','ACTIVE','COMPLETED','CANCELLED','EXPIRED','NO_SHOW')", name="ck_booking_status"),
        ExcludeConstraint(("endpoint_id", "="), (func.tstzrange(start_at, end_at, "[)"), "&&"),
                          where=text("status IN ('PENDING_VERIFICATION','CONFIRMED','ACTIVE')"),
                          using="gist", name="ex_booking_no_overlap").ddl_if(dialect="postgresql"),
    )

class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    actor = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(80), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_reference = db.Column(db.String(80), nullable=False)
    detail = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

class EmailOutbox(db.Model):
    __tablename__ = "email_outbox"
    id = db.Column(db.Integer, primary_key=True)
    recipient = db.Column(db.String(254), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="PENDING")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
