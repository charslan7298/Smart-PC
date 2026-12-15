import hmac
from flask import Blueprint, request, jsonify, current_app, abort, session
from app.services.store import store
from app.services.data import get_all_rooms, get_room
from app.security import login_required

api_bp = Blueprint("api", __name__, url_prefix="/api")

@api_bp.route("/telemetry", methods=["POST"])
def receive_telemetry():
    expected = current_app.config["TELEMETRY_API_TOKEN"]
    supplied = request.headers.get("X-Telemetry-Token", "")
    if not expected or not hmac.compare_digest(supplied, expected):
        abort(401)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    success, message = store.ingest(data)
    if not success:
        return jsonify({"error": message}), 400
    return jsonify({"status": "accepted"}), 202

@api_bp.route("/rooms", methods=["GET"])
@login_required
def public_rooms():
    if session.get("role") != "student":
        abort(403)
    return jsonify([{"id": r["id"], "name": r["name"], "total": r["total"],
                     "available": r["free"], "in_use": r["in_use"],
                     "idle_unclear": r["idle_unclear"], "offline": r["offline"], "unknown": r["unknown"]} for r in get_all_rooms()])

@api_bp.route("/rooms/<room_id>", methods=["GET"])
@login_required
def public_room(room_id):
    if session.get("role") != "student":
        abort(403)
    room = get_room(room_id)
    if room is None:
        return jsonify({"error": "Room not found"}), 404
    return jsonify({"id": room["id"], "name": room["name"], "total": room["total"],
                    "computers": [{"id": pc["id"], "status": pc["status"],
                                   "bookable": pc["is_bookable"]} for pc in room["pcs"]]})
