from flask import Blueprint, render_template, session
from app.security import admin_required
from app.services.data import get_all_rooms, get_summary
from app.services.store import store
from app.services.booking import update_booking_states
from app.models import Booking, AuditLog, EmailOutbox

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route("/")
@admin_required
def dashboard():
    update_booking_states()
    rooms = get_all_rooms()
    summary = get_summary()
    endpoints = store.get_admin_overview()
    bookings = Booking.query.order_by(Booking.created_at.desc()).limit(100).all()
    audit_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(30).all()
    failed_emails = EmailOutbox.query.filter(EmailOutbox.status == "FAILED").order_by(EmailOutbox.created_at.desc()).limit(20).all()
    return render_template("admin.html", rooms=rooms, summary=summary, endpoints=endpoints,
                           bookings=bookings, audit_logs=audit_logs, failed_emails=failed_emails,
                           user=session.get("user"))
