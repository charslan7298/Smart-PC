import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app, abort
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from app.models import StudentAccount, AuditLog, Booking
from app.services.email_service import queue_email, send_outbox

auth_bp = Blueprint("auth", __name__)

def _csrf():
    if not hmac.compare_digest(request.form.get("_csrf_token", ""), session.get("_csrf_token", "")):
        abort(400)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user"):
        return redirect(url_for("admin.dashboard" if session.get("role") == "admin" else "main.landing"))
    if request.method == "POST":
        _csrf()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        admin_ok = (email == current_app.config.get("ADMIN_USERNAME", "admin") and bool(current_app.config.get("ADMIN_PASSWORD")) and hmac.compare_digest(password, current_app.config["ADMIN_PASSWORD"]))
        account = StudentAccount.query.filter_by(email=email).first()
        if admin_ok:
            session.clear(); session.permanent = True
            session["user"] = "Administrator"; session["role"] = "admin"
            return redirect(url_for("admin.dashboard"))
        if account and check_password_hash(account.password_hash, password):
            if not account.is_verified:
                flash("Verify your email address before signing in. Use the link sent when you registered.", "error")
            else:
                session.clear(); session.permanent = True
                session["user"] = f"{account.first_name} {account.last_name}"
                session["role"] = "student"; session["student_id"] = account.id
                session["student_email"] = account.email
                return redirect(url_for("main.landing"))
        else:
            flash("Email address or password is incorrect.", "error")
    return render_template("login.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        _csrf()
        first = request.form.get("first_name", "").strip()
        last = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not first or not last or len(first)>80 or len(last)>80 or len(email)>254 or "@" not in email:
            flash("Enter your first name, last name and a valid email address.", "error")
        elif len(password) < 12:
            flash("Use a password with at least 12 characters.", "error")
        elif StudentAccount.query.filter_by(email=email).first():
            flash("An account with that email already exists. Try signing in.", "error")
        else:
            token = secrets.token_urlsafe(32)
            account = StudentAccount(first_name=first, last_name=last, email=email,
                password_hash=generate_password_hash(password), is_verified=False,
                verification_token_hash=hashlib.sha256(token.encode()).hexdigest(),
                verification_expires_at=datetime.now(timezone.utc)+timedelta(hours=current_app.config["ACCOUNT_VERIFICATION_HOURS"]))
            db.session.add(account); db.session.flush()
            verify_url = f"{current_app.config['APP_BASE_URL'].rstrip('/')}/verify-account/{token}"
            outbox = queue_email(email, "Verify your SmartPC account",
                f"Hello {first},\n\nVerify your SmartPC account using this link within {current_app.config['ACCOUNT_VERIFICATION_HOURS']} hours:\n{verify_url}\n\nIf you did not create this account, ignore this email.")
            db.session.add(AuditLog(actor=email, action="ACCOUNT_REGISTERED", entity_type="student", entity_reference=str(account.id)))
            db.session.commit(); delivery = send_outbox(outbox)
            flash("Registration created. Open the verification link in the SmartPC server terminal." if delivery == "DEV_LOGGED" else "Registration created. Check your email to verify your account." if delivery == "SENT" else "Account created, but verification email failed. Contact the administrator.", "success" if delivery else "error")
            return redirect(url_for("auth.login"))
    return render_template("register.html")

@auth_bp.route("/verify-account/<token>")
def verify_account(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    account = StudentAccount.query.filter_by(verification_token_hash=token_hash, is_verified=False).first()
    if not account:
        flash("This account verification link is invalid or has already been used.", "error")
    else:
        expiry = account.verification_expires_at
        if expiry and expiry.tzinfo is None: expiry = expiry.replace(tzinfo=timezone.utc)
        if not expiry or expiry < datetime.now(timezone.utc):
            flash("This verification link has expired. Register again or contact support.", "error")
        else:
            account.is_verified = True; account.verification_token_hash = None; account.verification_expires_at = None
            # Attach legacy email-verified reservations to the newly verified permanent account.
            Booking.query.filter_by(student_email=account.email, student_id=None).update({"student_id": account.id}, synchronize_session=False)
            db.session.add(AuditLog(actor=account.email, action="ACCOUNT_EMAIL_VERIFIED", entity_type="student", entity_reference=str(account.id)))
            db.session.commit(); flash("Email verified. Your SmartPC account is ready. Sign in to continue.", "success")
    return redirect(url_for("auth.login"))

@auth_bp.route("/logout", methods=["POST"])
def logout():
    _csrf(); session.clear(); return redirect(url_for("auth.login"))
