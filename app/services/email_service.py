import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone
from flask import current_app
from app.extensions import db
from app.models import EmailOutbox


def queue_email(recipient, subject, body):
    item = EmailOutbox(recipient=recipient, subject=subject, body=body, status="PENDING")
    db.session.add(item)
    db.session.flush()
    return item


def send_outbox(item):
    cfg = current_app.config
    if cfg.get("MAIL_MODE", "console") == "console":
        # Deliberately local-only: this makes email verification testable without an SMTP account.
        print("\n========== SMARTPC DEVELOPMENT EMAIL ==========")
        print(f"To: {item.recipient}\nSubject: {item.subject}\n\n{item.body}")
        print("========== END SMARTPC DEVELOPMENT EMAIL =====\n")
        item.status = "DEV_LOGGED"
        item.sent_at = datetime.now(timezone.utc)
        item.last_error = None
        item.attempts += 1
        db.session.commit()
        return "DEV_LOGGED"

    if not all((cfg.get("SMTP_HOST"), cfg.get("SMTP_FROM"))):
        item.status = "FAILED"
        item.last_error = "SMTP_HOST and SMTP_FROM must be configured when MAIL_MODE=smtp"
        item.attempts += 1
        db.session.commit()
        return False

    message = EmailMessage()
    message["Subject"] = item.subject
    message["From"] = cfg["SMTP_FROM"]
    message["To"] = item.recipient
    message.set_content(item.body)
    try:
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=15) as server:
            server.ehlo()
            if cfg["SMTP_USE_TLS"]:
                server.starttls()
                server.ehlo()
            if cfg.get("SMTP_USERNAME"):
                server.login(cfg["SMTP_USERNAME"], cfg.get("SMTP_PASSWORD", ""))
            server.send_message(message)
        item.status = "SENT"
        item.sent_at = datetime.now(timezone.utc)
        item.last_error = None
        item.attempts += 1
        db.session.commit()
        return "SENT"
    except Exception as exc:
        item.status = "FAILED"
        item.last_error = str(exc)[:500]
        item.attempts += 1
        db.session.commit()
        return False
