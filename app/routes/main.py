from flask import Blueprint, render_template, session, redirect, url_for, abort
from app.security import login_required
from app.services.data import get_all_rooms, get_room, get_summary

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def index():
    return redirect(url_for("main.landing" if session.get("role") == "student" else
                            "admin.dashboard" if session.get("role") == "admin" else "auth.login"))

@main_bp.route("/landing")
@login_required
def landing():
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    return render_template("landing.html", rooms=get_all_rooms(), summary=get_summary(), user=session.get("user"))

@main_bp.route("/room/<room_id>")
@login_required
def room_detail(room_id):
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    room = get_room(room_id)
    if not room:
        abort(404)
    return render_template("room.html", room=room, user=session.get("user"))
