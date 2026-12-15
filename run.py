import os
import threading
from app import create_app

app = create_app()

if __name__ == "__main__":
    required = ("SECRET_KEY", "ADMIN_PASSWORD", "TELEMETRY_API_TOKEN")
    missing = [name for name in required if not app.config.get(name) or str(app.config.get(name)).startswith("REPLACE_")]
    if missing:
        raise RuntimeError("Missing or unchanged .env settings: " + ", ".join(missing) + ". Configure your private .env file.")
    if len(app.config["SECRET_KEY"]) < 32 or len(app.config["TELEMETRY_API_TOKEN"]) < 32:
        raise RuntimeError("SECRET_KEY and TELEMETRY_API_TOKEN must each contain at least 32 characters.")
    if app.config.get("ENABLE_SIMULATOR", True):
        from simulator import main as simulator_main
        thread = threading.Thread(target=simulator_main, name="smartpc-simulator", daemon=True)
        thread.start()
        print("Synthetic telemetry simulator started in the background. No second terminal is needed.")
    print("SmartPC is running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False, use_reloader=False)
