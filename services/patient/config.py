import os

MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "clinic_system")
MYSQL_USER = os.environ.get("MYSQL_USER", "change me")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "change me")  # placeholder, not a real secret

PATIENT_SERVICE_PORT = 5004

BILLING_SERVICE_URL = os.environ.get("BILLING_SERVICE_URL", "http://localhost:5003")

TEAM_NUMBER = os.environ.get("TEAM_NUMBER", "11")
