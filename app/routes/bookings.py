from flask import Blueprint, render_template, request, redirect, url_for, flash, session, abort
from app.security import login_required, csrf_protect, admin_required
from app.models import Booking, Endpoint, EmailOutbox
from app.services.booking import create_booking, verify_booking, cancel_booking, check_in, update_booking_states
from app.services.occupancy import classify
from datetime import datetime, timezone
import re
from app.services.email_service import send_outbox

bookings_bp = Blueprint("bookings", __name__, url_prefix="/bookings")

@bookings_bp.route("/new/<asset_id>", methods=["GET", "POST"])
@login_required
@csrf_protect
def new_booking(asset_id):
    if session.get("role") != "student":
        abort(403)
    endpoint = Endpoint.query.filter_by(asset_id=asset_id).first_or_404()
    now = datetime.now(timezone.utc)
    telemetry = endpoint.telemetry
    heartbeat = telemetry.last_heartbeat if telemetry else None
    if heartbeat is not None and heartbeat.tzinfo is None:
        heartbeat = heartbeat.replace(tzinfo=timezone.utc)
    current_status = classify(heartbeat, telemetry.session_active if telemetry else None,
                              telemetry.idle_seconds if telemetry else None, now=now)
    if not endpoint.is_bookable or current_status != "AVAILABLE":
        flash("This computer is not currently available for booking.", "error")
        return redirect(url_for("main.room_detail", room_id=endpoint.room_id))
    if request.method == "POST":
        from app.models import StudentAccount
        account = StudentAccount.query.get(session.get("student_id"))
        if not account or not account.is_verified:
            session.clear()
            flash("Sign in with a verified student account before booking.", "error")
            return redirect(url_for("auth.login"))
        booking, message = create_booking(asset_id, account.email, request.form.get("start_at", ""),
                                          request.form.get("end_at", ""), session.get("user", "student"), student_id=account.id)
        if booking:
            flash(f"{message} Booking reference: {booking.reference}", "success" if booking.notification_status in ("SENT", "DEV_LOGGED") else "error")
            return redirect(url_for("bookings.history"))
        flash(message, "error")
    return render_template("bookings.html", endpoint=endpoint)

@bookings_bp.route("/verify/<token>", methods=["GET", "POST"])
@csrf_protect
def verify(token):
    if request.method == "GET":
        return render_template("verify_booking.html", token=token)
    booking, message = verify_booking(token)
    if booking:
        session["student_email"] = booking.student_email
        flash(message, "success")
    else:
        flash(message, "error")
    return redirect(url_for("bookings.history") if booking else url_for("auth.login"))

@bookings_bp.route("/history")
@login_required
def history():
    update_booking_states()
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    student_id = session.get("student_id")
    bookings = Booking.query.filter_by(student_id=student_id).order_by(Booking.start_at.desc()).all() if student_id else []
    email = session.get("student_email")
    return render_template("booking_history.html", bookings=bookings, email=email)

@bookings_bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
@csrf_protect
def cancel(booking_id):
    if session.get("role") != "student":
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    if booking.student_id != session.get("student_id"):
        abort(404)
    ok, message = cancel_booking(booking, session.get("user", "student"))
    flash(message, "success" if ok else "error")
    return redirect(url_for("bookings.history"))

@bookings_bp.route("/<int:booking_id>/check-in", methods=["POST"])
@login_required
@csrf_protect
def student_check_in(booking_id):
    if session.get("role") != "student":
        abort(403)
    booking = Booking.query.get_or_404(booking_id)
    if booking.student_id != session.get("student_id"):
        abort(404)
    ok, message = check_in(booking, session.get("user", "student"))
    flash(message, "success" if ok else "error")
    return redirect(url_for("bookings.history"))

@bookings_bp.route("/admin/<int:booking_id>/cancel", methods=["POST"])
@admin_required
@csrf_protect
def admin_cancel(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    ok, message = cancel_booking(booking, session.get("user", "admin"), "Cancelled by administrator")
    flash(message, "success" if ok else "error")
    return redirect(url_for("admin.dashboard"))

@bookings_bp.route("/admin/email/<int:email_id>/retry", methods=["POST"])
@admin_required
@csrf_protect
def retry_email(email_id):
    item = EmailOutbox.query.get_or_404(email_id)
    if item.status == "SENT":
        flash("That notification has already been sent.", "error")
    else:
        ok = send_outbox(item)
        flash("Notification sent." if ok else "Notification retry failed. Check SMTP configuration.", "success" if ok else "error")
    return redirect(url_for("admin.dashboard"))
