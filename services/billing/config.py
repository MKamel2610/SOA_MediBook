TEAM_NUMBER = 11  
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"
BOOKING_FEE = 20 + TEAM_NUMBER
LOYALTY_THRESHOLD = 3 + (TEAM_NUMBER % 3)

PORT = 5003

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "choose_a_password",
    "database": "clinic_system",
}

SERVICE_URLS = {
    "appointment": "http://localhost:5001",
    "doctor": "http://localhost:5002",
    "patient": "http://localhost:5004",
    "notification": "http://localhost:5005",
}
