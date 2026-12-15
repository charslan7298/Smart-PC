import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from flask import current_app

from app.extensions import db
from app.models import Booking, Endpoint, AuditLog
from app.services.email_service import queue_email, send_outbox
from app.services.occupancy import classify

LONDON = ZoneInfo("Europe/London")
ACTIVE_BLOCKING = ("PENDING_VERIFICATION", "CONFIRMED", "ACTIVE")


def parse_local_datetime(value):
    """Parse UK wall time, rejecting nonexistent or ambiguous DST clock times."""
    parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M")

    candidate_0 = parsed.replace(tzinfo=LONDON, fold=0)
    candidate_1 = parsed.replace(tzinfo=LONDON, fold=1)

    utc_0 = candidate_0.astimezone(timezone.utc)
    utc_1 = candidate_1.astimezone(timezone.utc)

    round_trip_0 = utc_0.astimezone(LONDON).replace(tzinfo=None)
    round_trip_1 = utc_1.astimezone(LONDON).replace(tzinfo=None)

    valid_0 = round_trip_0 == parsed
    valid_1 = round_trip_1 == parsed

    if not valid_0 and not valid_1:
        raise ValueError("That local time does not exist because the clocks change")

    if valid_0 and valid_1 and utc_0 != utc_1:
        raise ValueError("That local time occurs twice because the clocks change; choose another time")

    return utc_0 if valid_0 else utc_1


def _audit(actor, action, booking, detail=None):
    db.session.add(
        AuditLog(
            actor=actor,
            action=action,
            entity_type="booking",
            entity_reference=booking.reference,
            detail=detail
        )
    )


def expire_stale(now=None):
    now = now or datetime.now(timezone.utc)

    Booking.query.filter(
        Booking.status == "PENDING_VERIFICATION",
        Booking.verification_expires_at < now
    ).update(
        {"status": "EXPIRED"},
        synchronize_session=False
    )

    Booking.query.filter(
        Booking.status.in_(("CONFIRMED", "ACTIVE")),
        Booking.end_at <= now
    ).update(
        {"status": "COMPLETED"},
        synchronize_session=False
    )

    db.session.commit()


def create_booking(asset_id, email, start_value, end_value, actor, student_id=None):
    now = datetime.now(timezone.utc)
    expire_stale(now)

    endpoint = Endpoint.query.filter_by(asset_id=asset_id).first()

    if endpoint is None:
        return None, "Computer not found."

    # All inventory endpoints are eligible regardless of source type.
    if not endpoint.is_bookable:
        return None, "This computer is not currently eligible for booking."

    # Live availability still requires valid, recent telemetry.
    if endpoint.telemetry is None:
        return None, "This computer has no current telemetry and cannot be booked."

    heartbeat = endpoint.telemetry.last_heartbeat

    if heartbeat.tzinfo is None:
        heartbeat = heartbeat.replace(tzinfo=timezone.utc)

    status = classify(
        heartbeat,
        endpoint.telemetry.session_active,
        endpoint.telemetry.idle_seconds,
        now=now
    )

    if status in ("OFFLINE", "UNKNOWN"):
        return None, (
            f"This computer is currently "
            f"{status.replace('_', ' ').lower()} "
            "and cannot be booked. A fresh, valid heartbeat is required."
        )

    # Do not allow booking a computer already in use.
    if status == "IN_USE":
        return None, "This computer is currently in use and cannot be booked."

    try:
        start_at = parse_local_datetime(start_value)
        end_at = parse_local_datetime(end_value)

    except ValueError as exc:
        return None, (
            str(exc)
            if "clocks change" in str(exc)
            else "Enter valid start and end date/time values."
        )

    except TypeError:
        return None, "Enter valid start and end date/time values."

    duration = (end_at - start_at).total_seconds() / 60

    if start_at <= now:
        return None, "The booking must start in the future."

    if duration < current_app.config["BOOKING_MIN_MINUTES"] or duration > current_app.config["BOOKING_MAX_MINUTES"]:
        return None, "Bookings must be between 30 minutes and 4 hours."

    overlapping = Booking.query.filter(
        Booking.endpoint_id == endpoint.id,
        Booking.status.in_(ACTIVE_BLOCKING),
        Booking.start_at < end_at,
        Booking.end_at > start_at
    ).first()

    if overlapping:
        return None, (
            "That computer has already been reserved for an overlapping period. "
            "Choose another time."
        )

    token = secrets.token_urlsafe(32) if student_id is None else None
    reference = "SP-" + secrets.token_hex(5).upper()

    booking = Booking(
        reference=reference,
        endpoint_id=endpoint.id,
        student_email=email.lower().strip(),
        student_id=student_id,
        start_at=start_at,
        end_at=end_at,
        status="CONFIRMED" if student_id is not None else "PENDING_VERIFICATION",
        verification_token_hash=hashlib.sha256(token.encode()).hexdigest() if token else None,
        verification_expires_at=(
            now + timedelta(minutes=current_app.config["BOOKING_HOLD_MINUTES"])
            if token else None
        )
    )

    try:
        db.session.add(booking)
        db.session.flush()

        _audit(actor, "BOOKING_REQUESTED", booking, f"Asset {asset_id}")

        local_start = start_at.astimezone(LONDON).strftime("%d %B %Y at %H:%M")
        local_end = end_at.astimezone(LONDON).strftime("%H:%M")

        if student_id is None:
            verify_url = (
                f"{current_app.config['APP_BASE_URL'].rstrip('/')}"
                f"/bookings/verify/{token}"
            )

            body = (
                f"Verify your SmartPC booking {reference}.\n\n"
                f"Computer: {asset_id}\n"
                f"Time: {local_start} to {local_end} (UK time)\n\n"
                f"{verify_url}"
            )

            outbox = queue_email(
                email,
                f"Verify your SmartPC booking {reference}",
                body
            )

        else:
            body = (
                f"Your SmartPC booking {reference} is confirmed.\n\n"
                f"Computer: {asset_id}\n"
                f"Time: {local_start} to {local_end} (UK time).\n"
            )

            outbox = queue_email(
                email,
                f"SmartPC booking confirmed: {reference}",
                body
            )

        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return None, (
            "That computer has already been reserved for an overlapping period. "
            "Choose another time."
        )

    except Exception:
        db.session.rollback()
        raise

    delivery = send_outbox(outbox)

    booking.notification_status = delivery if delivery else "FAILED"
    db.session.commit()

    if student_id is not None:
        message = "Reservation confirmed. A confirmation notification was queued."

    elif delivery == "SENT":
        message = "Verification email sent."

    elif delivery == "DEV_LOGGED":
        message = (
            "Development verification email printed in the terminal "
            "running SmartPC. Open its link to confirm the booking."
        )

    else:
        message = (
            "Booking request saved, but the email could not be sent. "
            "Ask an administrator to retry the notification."
        )

    return booking, message


def verify_booking(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    booking = Booking.query.filter_by(
        verification_token_hash=token_hash,
        status="PENDING_VERIFICATION"
    ).first()

    if booking is None:
        return None, "This verification link is invalid or has already been used."

    now = datetime.now(timezone.utc)
    expires_at = booking.verification_expires_at

    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if not expires_at or expires_at < now:
        booking.status = "EXPIRED"
        booking.verification_token_hash = None
        db.session.commit()

        return None, "This verification link has expired. Please make a new booking."

    booking.status = "CONFIRMED"
    booking.verification_token_hash = None
    booking.verification_expires_at = None

    _audit(booking.student_email, "BOOKING_CONFIRMED", booking)

    db.session.commit()

    return booking, "Your booking is confirmed."


def cancel_booking(booking, actor, reason="Cancelled by student"):
    if booking.status not in ("PENDING_VERIFICATION", "CONFIRMED"):
        return False, "This booking can no longer be cancelled."

    start_at = (
        booking.start_at
        if booking.start_at.tzinfo
        else booking.start_at.replace(tzinfo=timezone.utc)
    )

    if booking.status == "CONFIRMED" and start_at <= datetime.now(timezone.utc):
        return False, (
            "A booking cannot be cancelled after its start time. "
            "Contact an administrator."
        )

    booking.status = "CANCELLED"
    booking.cancellation_reason = reason[:300]

    _audit(actor, "BOOKING_CANCELLED", booking, reason[:300])

    db.session.commit()

    return True, "Booking cancelled."


def check_in(booking, actor):
    now = datetime.now(timezone.utc)

    if booking.status != "CONFIRMED":
        return False, "Only confirmed bookings can be checked in."

    start_at = (
        booking.start_at
        if booking.start_at.tzinfo
        else booking.start_at.replace(tzinfo=timezone.utc)
    )

    if now < start_at - timedelta(minutes=5) or now > start_at + timedelta(
        minutes=current_app.config["CHECK_IN_GRACE_MINUTES"]
    ):
        return False, (
            "Check-in is available from 5 minutes before "
            "until 10 minutes after the booking starts."
        )

    booking.status = "ACTIVE"
    booking.checked_in_at = now

    _audit(actor, "BOOKING_CHECKED_IN", booking)

    db.session.commit()

    return True, "Check-in recorded."


def update_booking_states():
    now = datetime.now(timezone.utc)

    expire_stale(now)

    rows = Booking.query.filter(
        Booking.status.in_(("CONFIRMED", "ACTIVE"))
    ).all()

    changed = False

    for booking in rows:
        start_at = (
            booking.start_at
            if booking.start_at.tzinfo
            else booking.start_at.replace(tzinfo=timezone.utc)
        )

        end_at = (
            booking.end_at
            if booking.end_at.tzinfo
            else booking.end_at.replace(tzinfo=timezone.utc)
        )

        if (
            booking.status == "CONFIRMED"
            and start_at + timedelta(
                minutes=current_app.config["CHECK_IN_GRACE_MINUTES"]
            ) < now
        ):
            booking.status = "NO_SHOW"
            booking.no_show_recorded_at = now
            _audit("system", "BOOKING_NO_SHOW", booking)
            changed = True

        elif booking.status == "ACTIVE" and end_at <= now:
            booking.status = "COMPLETED"
            _audit("system", "BOOKING_COMPLETED", booking)
            changed = True

    if changed:
        db.session.commit()
