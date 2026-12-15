# SmartPC

SmartPC is a Flask web application for monitoring and booking shared computers.
It includes student/admin authentication, room and computer inventory views,
telemetry-based availability, booking lifecycle management, and email
notifications.

## Requirements

- Python 3.10 or newer
- `pip`

## Setup

Create a virtual environment and install the dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Create a private `.env` file in the project root:

```env
SECRET_KEY=replace_with_a_random_secret_at_least_32_characters
TELEMETRY_API_TOKEN=replace_with_a_random_token_at_least_32_characters
ADMIN_PASSWORD=replace_with_a_secure_password
STUDENT_PASSWORD=replace_with_a_secure_password
ENABLE_SIMULATOR=true
```

The application uses SQLite by default and creates the database and demonstration
inventory automatically on first launch.

## Run

```bash
python run.py
```

Open `http://127.0.0.1:5000`. With the simulator enabled, synthetic telemetry
is started automatically.

## Tests

```bash
pytest
```

## Configuration

The following settings can also be set in `.env`:

- `DATABASE_URL`: database connection string (SQLite by default)
- `ADMIN_USERNAME`, `STUDENT_USERNAME`: login usernames
- `MAIL_MODE`: `console` or `smtp`
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
  `SMTP_FROM`, `SMTP_USE_TLS`: SMTP settings
- `APP_BASE_URL`: public application URL used in notifications
- `ENABLE_SIMULATOR`: enable synthetic telemetry
- `OFFLINE_THRESHOLD_SECONDS`, `IDLE_THRESHOLD_SECONDS`: telemetry thresholds
- `BOOKING_MIN_MINUTES`, `BOOKING_MAX_MINUTES`, `BOOKING_HOLD_MINUTES`:
  booking limits

Keep `.env` private; it is excluded by `.gitignore`.
