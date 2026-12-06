import os
from pathlib import Path
from dotenv import load_dotenv

# Repo root (services/<name>/config.py -> parents[2]).
# .env.example gives team defaults, .env (your local copy) overrides them.
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env.example", encoding="utf-8-sig")
load_dotenv(ROOT / ".env", encoding="utf-8-sig", override=True)

TEAM_NUMBER = 11
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_NAME = "patient"
HOST = "127.0.0.1"
PORT = 5004

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "clinic_user"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "clinic_system"),
}

SERVICE_URLS = {
    "appointment": "http://localhost:5001",
    "doctor": "http://localhost:5002",
    "billing": "http://localhost:5003",
    "patient": "http://localhost:5004",
    "notification": "http://localhost:5005",
}

# Names the existing patient code already uses (kept so db.py / app.py need no edits)
MYSQL_HOST = DB_CONFIG["host"]
MYSQL_PORT = DB_CONFIG["port"]
MYSQL_DATABASE = DB_CONFIG["database"]
MYSQL_USER = DB_CONFIG["user"]
MYSQL_PASSWORD = DB_CONFIG["password"]

PATIENT_SERVICE_PORT = PORT

BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", SERVICE_URLS["billing"])
APPOINTMENT_SERVICE_URL = os.getenv("APPOINTMENT_SERVICE_URL", SERVICE_URLS["appointment"])