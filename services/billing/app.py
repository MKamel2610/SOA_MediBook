from decimal import Decimal, ROUND_HALF_UP

import mysql.connector
import requests
from flask import Flask, jsonify, request
from mysql.connector import Error

import config

app = Flask(__name__)

TWO_PLACES = Decimal("0.01")
REQUEST_TIMEOUT = 3


def error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


@app.errorhandler(404)
def handle_404(e):
    return error("NOT_FOUND", "Route not found", 404)


@app.errorhandler(405)
def handle_405(e):
    return error("VALIDATION_ERROR", "Method not allowed", 405)


@app.errorhandler(Error)
def handle_db_error(e):
    return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)


@app.errorhandler(Exception)
def handle_unexpected(e):
    return error("INTERNAL_ERROR", "Unexpected server error", 500)


def get_conn():
    return mysql.connector.connect(**config.DB_CONFIG)


def money(value):
    """Convert an int/float/str/Decimal to a Decimal rounded to 2 places."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def require_positive_ids(data, fields):
    """Return an error message if any ID is missing or not a positive integer."""
    if not all(is_positive_int(data.get(field)) for field in fields):
        return f"{', '.join(fields)} must be positive integers"
    return None


def fetch_json(service, path, label, not_found_message):
    """GET another service. Returns (body, failure_response)."""
    url = config.SERVICE_URLS[service] + path
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.RequestException:
        return None, error("SERVICE_UNAVAILABLE", f"{label} Service is unavailable", 503)

    if response.status_code == 404:
        return None, error("NOT_FOUND", not_found_message, 404)
    if response.status_code != 200:
        return None, error("SERVICE_UNAVAILABLE", f"{label} Service is unavailable", 503)

    try:
        body = response.json()
    except ValueError:
        return None, error("SERVICE_UNAVAILABLE", f"{label} Service sent an invalid reply", 503)

    if not isinstance(body, dict):
        return None, error("SERVICE_UNAVAILABLE", f"{label} Service sent an invalid reply", 503)

    return body, None


def get_patient(patient_id):
    return fetch_json(
        "patient",
        f"/api/patients/{patient_id}",
        "Patient",
        f"Patient {patient_id} not found",
    )


def get_doctor(doctor_id):
    return fetch_json(
        "doctor",
        f"/api/doctors/{doctor_id}",
        "Doctor",
        f"Doctor {doctor_id} not found",
    )


def read_plan(cursor, plan_code):
    cursor.execute(
        "SELECT plan_code, plan_name, coverage_percent, max_coverage "
        "FROM insurance_plans WHERE plan_code = %s",
        (plan_code,),
    )
    return cursor.fetchone()


def calculate_amounts(patient, doctor, plan):
    """Apply the team's billing rules and return Decimal amounts.

    loyalty_discount = 10% of the fee when the patient reached the threshold,
    insurance_covered = the plan's share of the discounted fee (capped),
    booking_fee is never covered, and total is what the patient pays.
    """
    fee = money(doctor["consultation_fee"])

    loyalty_discount = Decimal("0.00")
    if patient["completed_visits"] >= config.LOYALTY_THRESHOLD:
        loyalty_discount = money(
            fee * Decimal(config.LOYALTY_DISCOUNT_PERCENT) / Decimal("100")
        )

    after_discount = fee - loyalty_discount

    insurance_covered = Decimal("0.00")
    if plan is not None:
        insurance_covered = money(
            after_discount * Decimal(plan["coverage_percent"]) / Decimal("100")
        )
        max_coverage = money(plan["max_coverage"])
        if insurance_covered > max_coverage:
            insurance_covered = max_coverage

    booking_fee = money(config.BOOKING_FEE)
    total = money(after_discount - insurance_covered + booking_fee)

    return {
        "consultation_fee": fee,
        "loyalty_discount": loyalty_discount,
        "insurance_covered": insurance_covered,
        "booking_fee": booking_fee,
        "total": total,
    }


def serialize_invoice(row):
    return {
        "invoice_id": row["invoice_id"],
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "consultation_fee": float(money(row["consultation_fee"])),
        "loyalty_discount": float(money(row["loyalty_discount"])),
        "insurance_covered": float(money(row["insurance_covered"])),
        "booking_fee": float(money(row["booking_fee"])),
        "total": float(money(row["total"])),
        "status": row["status"],
        "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
    }


def select_invoice(cursor, appointment_id):
    cursor.execute(
        "SELECT invoice_id, appointment_id, patient_id, consultation_fee, "
        "loyalty_discount, insurance_covered, booking_fee, total, status, created_at "
        "FROM invoices WHERE appointment_id = %s",
        (appointment_id,),
    )
    return cursor.fetchone()


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "billing", "status": "UP"}), 200


@app.route("/api/billing/plans/<plan_code>", methods=["GET"])
def get_plan(plan_code):
    try:
        conn = get_conn()
        try:
            cursor = conn.cursor(dictionary=True)
            row = read_plan(cursor, plan_code)
        finally:
            conn.close()
    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

    if row is None:
        return error("NOT_FOUND", f"Plan {plan_code} not found", 404)

    # DECIMAL -> float so jsonify can handle it
    row["coverage_percent"] = float(row["coverage_percent"])
    row["max_coverage"] = float(row["max_coverage"])
    return jsonify(row), 200


@app.route("/api/billing/quote", methods=["POST"])
def quote():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    problem = require_positive_ids(data, ("patient_id", "doctor_id"))
    if problem is not None:
        return error("VALIDATION_ERROR", problem, 400)

    patient_id = data["patient_id"]
    doctor_id = data["doctor_id"]

    patient, failure = get_patient(patient_id)
    if failure is not None:
        return failure

    doctor, failure = get_doctor(doctor_id)
    if failure is not None:
        return failure

    plan_code = patient.get("insurance_plan_code")
    plan = None
    if plan_code is not None:
        try:
            conn = get_conn()
            try:
                cursor = conn.cursor(dictionary=True)
                plan = read_plan(cursor, plan_code)
            finally:
                conn.close()
        except Error:
            return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

        if plan is None:
            return error("NOT_FOUND", f"Plan {plan_code} not found", 404)

    amounts = calculate_amounts(patient, doctor, plan)

    return jsonify({
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": float(amounts["consultation_fee"]),
        "loyalty_discount": float(amounts["loyalty_discount"]),
        "insurance_plan": plan_code,
        "insurance_covered": float(amounts["insurance_covered"]),
        "booking_fee": float(amounts["booking_fee"]),
        "total": float(amounts["total"]),
    }), 200


@app.route("/api/billing/invoices", methods=["POST"])
def create_invoice():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    problem = require_positive_ids(
        data, ("appointment_id", "patient_id", "doctor_id")
    )
    if problem is not None:
        return error("VALIDATION_ERROR", problem, 400)

    appointment_id = data["appointment_id"]
    patient_id = data["patient_id"]
    doctor_id = data["doctor_id"]

    patient, failure = get_patient(patient_id)
    if failure is not None:
        return failure

    doctor, failure = get_doctor(doctor_id)
    if failure is not None:
        return failure

    conn = None
    try:
        conn = get_conn()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT invoice_id FROM invoices WHERE appointment_id = %s",
            (appointment_id,),
        )
        if cursor.fetchone() is not None:
            return error(
                "INVOICE_EXISTS",
                f"Appointment {appointment_id} already has an invoice",
                409,
            )

        plan_code = patient.get("insurance_plan_code")
        plan = None
        if plan_code is not None:
            plan = read_plan(cursor, plan_code)
            if plan is None:
                return error("NOT_FOUND", f"Plan {plan_code} not found", 404)

        amounts = calculate_amounts(patient, doctor, plan)

        try:
            cursor.execute(
                "INSERT INTO invoices (appointment_id, patient_id, consultation_fee, "
                "loyalty_discount, insurance_covered, booking_fee, total) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    appointment_id,
                    patient_id,
                    amounts["consultation_fee"],
                    amounts["loyalty_discount"],
                    amounts["insurance_covered"],
                    amounts["booking_fee"],
                    amounts["total"],
                ),
            )
            conn.commit()
        except mysql.connector.IntegrityError:
            conn.rollback()
            return error(
                "INVOICE_EXISTS",
                f"Appointment {appointment_id} already has an invoice",
                409,
            )

        invoice = select_invoice(cursor, appointment_id)
        return jsonify(serialize_invoice(invoice)), 201

    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)
    finally:
        if conn is not None:
            conn.close()


@app.route("/api/billing/invoices/<int:appointment_id>", methods=["GET"])
def get_invoice(appointment_id):
    conn = None
    try:
        conn = get_conn()
        cursor = conn.cursor(dictionary=True)
        invoice = select_invoice(cursor, appointment_id)
    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)
    finally:
        if conn is not None:
            conn.close()

    if invoice is None:
        return error(
            "NOT_FOUND",
            f"Invoice for appointment {appointment_id} not found",
            404,
        )

    return jsonify(serialize_invoice(invoice)), 200


@app.route("/api/billing/invoices/<int:appointment_id>/cancel", methods=["PUT"])
def cancel_invoice(appointment_id):
    conn = None
    try:
        conn = get_conn()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "UPDATE invoices SET status = 'CANCELLED' "
            "WHERE appointment_id = %s AND status = 'ISSUED'",
            (appointment_id,),
        )

        if cursor.rowcount == 0:
            conn.rollback()
            cursor.execute(
                "SELECT invoice_id, status FROM invoices WHERE appointment_id = %s",
                (appointment_id,),
            )
            invoice = cursor.fetchone()

            if invoice is None:
                return error(
                    "NOT_FOUND",
                    f"Invoice for appointment {appointment_id} not found",
                    404,
                )

            return error(
                "INVALID_STATUS",
                f"Invoice for appointment {appointment_id} is already cancelled",
                409,
            )

        conn.commit()
        invoice = select_invoice(cursor, appointment_id)
        return jsonify(serialize_invoice(invoice)), 200

    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT)
