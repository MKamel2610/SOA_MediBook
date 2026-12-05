import os


TEAM_NUMBER = 11
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"
BOOKING_FEE = 20 + TEAM_NUMBER
LOYALTY_THRESHOLD = 3 + (TEAM_NUMBER % 3)

PORT = 5003

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "change me"),
    "password": os.getenv("DB_PASSWORD", "change me"),
    "database": os.getenv("DB_NAME", "clinic_system"),
}

SERVICE_URLS = {
    "appointment": "http://localhost:5001",
    "doctor": "http://localhost:5002",
    "patient": "http://localhost:5004",
    "notification": "http://localhost:5005",
}
