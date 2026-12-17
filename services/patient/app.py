from flask import Flask, request, jsonify
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash, check_password_hash
from urllib.parse import quote
import mysql.connector
import requests

import config
from db import get_connection

app = Flask(__name__)


def error_response(code, message, status_code):
    body = {"error": {"code": code, "message": message}}
    return jsonify(body), status_code


def validate_registration_data(data):
    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")
    password = data.get("password")

    if not isinstance(name, str) or not isinstance(email, str) \
            or not isinstance(phone, str) or not isinstance(password, str):
        return "name, email, phone and password are required and must be text"

    if name.strip() == "":
        return "Name must not be empty"
    if len(name.strip()) > 100:
        return "Name must be at most 100 characters"

    if "@" not in email:
        return "Email must contain @"
    if len(email.strip()) > 100:
        return "Email must be at most 100 characters"

    if not (phone.isascii() and phone.isdigit() and len(phone) == 11 and phone.startswith("01")):
        return "Phone must be exactly 11 digits and start with 01"

    if len(password) < 6:
        return "Password must contain at least 6 characters"

    return None


def database_error_response():
    return error_response("SERVICE_UNAVAILABLE", "Database is unavailable", 503)


def appointment_unavailable_response():
    return error_response("SERVICE_UNAVAILABLE", "Appointment Service is unavailable", 503)


@app.route("/api/patients/register", methods=["POST"])
def register_patient():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    problem = validate_registration_data(data)
    if problem is not None:
        return error_response("VALIDATION_ERROR", problem, 400)

    name = data["name"].strip()
    email = data["email"].strip()
    phone = data["phone"]
    password = data["password"]

    insurance_plan_code = data.get("insurance_plan_code")
    if insurance_plan_code is not None:
        if not isinstance(insurance_plan_code, str):
            return error_response("VALIDATION_ERROR", "insurance_plan_code must be text or null", 400)
        insurance_plan_code = insurance_plan_code.strip()
        if insurance_plan_code == "":
            insurance_plan_code = None
        elif len(insurance_plan_code) > 20:
            return error_response("VALIDATION_ERROR", "insurance_plan_code must be at most 20 characters", 400)

    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT patient_id FROM patients WHERE email = %s", (email,))
        if cursor.fetchone() is not None:
            return error_response("EMAIL_EXISTS", "Email is already registered", 409)

        if insurance_plan_code is not None:
            billing_url = config.BILLING_SERVICE_URL + "/api/billing/plans/" + quote(insurance_plan_code, safe="")
            try:
                billing_response = requests.get(billing_url, timeout=3)
            except requests.exceptions.RequestException:
                return error_response("SERVICE_UNAVAILABLE", "Billing Service is unavailable", 503)

            if billing_response.status_code == 404:
                return error_response("VALIDATION_ERROR", "Insurance plan does not exist", 400)
            if billing_response.status_code != 200:
                return error_response("SERVICE_UNAVAILABLE", "Billing Service is unavailable", 503)

        password_hash = generate_password_hash(password)

        try:
            cursor.execute(
                "INSERT INTO patients (name, email, phone, password_hash, insurance_plan_code) "
                "VALUES (%s, %s, %s, %s, %s)",
                (name, email, phone, password_hash, insurance_plan_code),
            )
            connection.commit()
        except mysql.connector.IntegrityError:
            return error_response("EMAIL_EXISTS", "Email is already registered", 409)

        new_patient_id = cursor.lastrowid

        patient = {
            "patient_id": new_patient_id,
            "name": name,
            "email": email,
            "phone": phone,
            "insurance_plan_code": insurance_plan_code,
            "completed_visits": 0,
        }
        return jsonify(patient), 201

    except mysql.connector.Error:
        return database_error_response()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


@app.route("/api/patients/login", methods=["POST"])
def login_patient():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str) or email.strip() == "" or password == "":
        return error_response("VALIDATION_ERROR", "email and password are required", 400)

    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT patient_id, name, password_hash FROM patients WHERE email = %s",
            (email.strip(),),
        )
        patient = cursor.fetchone()

        if patient is None or not check_password_hash(patient["password_hash"], password):
            return error_response("INVALID_CREDENTIALS", "Invalid email or password", 401)

        return jsonify({"patient_id": patient["patient_id"], "name": patient["name"]}), 200

    except mysql.connector.Error:
        return database_error_response()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


@app.route("/api/patients/<int:patient_id>", methods=["GET"])
def get_patient(patient_id):
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits "
            "FROM patients WHERE patient_id = %s",
            (patient_id,),
        )
        patient = cursor.fetchone()

        if patient is None:
            return error_response("NOT_FOUND", "Patient not found", 404)

        return jsonify(patient), 200

    except mysql.connector.Error:
        return database_error_response()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


@app.route("/api/patients/<int:patient_id>/appointments", methods=["GET"])
def get_patient_appointments(patient_id):
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits "
            "FROM patients WHERE patient_id = %s",
            (patient_id,),
        )
        patient = cursor.fetchone()

    except mysql.connector.Error:
        return database_error_response()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()

    if patient is None:
        return error_response("NOT_FOUND", "Patient not found", 404)

    # The database connection is already closed while we wait for the other service
    try:
        response = requests.get(
            config.APPOINTMENT_SERVICE_URL + "/api/appointments",
            params={"patient_id": patient_id},
            timeout=3,
        )
        if response.status_code != 200:
            return appointment_unavailable_response()
        appointments = response.json()
    except (requests.exceptions.RequestException, ValueError):
        return appointment_unavailable_response()

    if not isinstance(appointments, list):
        return appointment_unavailable_response()

    return jsonify({"patient": patient, "appointments": appointments}), 200


@app.route("/api/patients/<int:patient_id>/visits", methods=["PUT"])
def increment_visits(patient_id):
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT patient_id FROM patients WHERE patient_id = %s", (patient_id,))
        if cursor.fetchone() is None:
            return error_response("NOT_FOUND", "Patient not found", 404)

        cursor.execute(
            "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
            (patient_id,),
        )
        connection.commit()

        cursor.execute("SELECT completed_visits FROM patients WHERE patient_id = %s", (patient_id,))
        row = cursor.fetchone()

        return jsonify({"patient_id": patient_id, "completed_visits": row["completed_visits"]}), 200

    except mysql.connector.Error:
        return database_error_response()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "patient", "status": "UP"}), 200


@app.errorhandler(HTTPException)
def handle_http_error(error):
    if error.code == 404:
        return error_response("NOT_FOUND", "Resource not found", 404)
    return error_response("VALIDATION_ERROR", error.description, error.code)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception("Unexpected error")
    return error_response("INTERNAL_ERROR", "Unexpected server error", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PATIENT_SERVICE_PORT, debug=False)
