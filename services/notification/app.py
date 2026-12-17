import mysql.connector
from flask import Flask, jsonify, request
from mysql.connector import Error
from werkzeug.exceptions import HTTPException

import config
from service_client import ServiceError, call_service

app = Flask(__name__)

VALID_TYPES = ("CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED")


def error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


class NotFoundError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(message)


@app.errorhandler(NotFoundError)
def handle_not_found(e):
    return error("NOT_FOUND", e.message, 404)


@app.errorhandler(ServiceError)
def handle_service_error(e):
    return error(e.code, e.message, e.status)


@app.errorhandler(404)
def handle_404(e):
    return error("NOT_FOUND", "Route not found", 404)


@app.errorhandler(405)
def handle_405(e):
    return error("VALIDATION_ERROR", "Method not allowed", 405)


@app.errorhandler(HTTPException)
def handle_http_exception(e):
    # Any other Flask/werkzeug error (400, 415, ...) still gets the JSON error format.
    code = "VALIDATION_ERROR" if e.code and e.code < 500 else "INTERNAL_ERROR"
    return error(code, e.description or "Request failed", e.code or 500)


@app.errorhandler(Exception)
def handle_unexpected(e):
    return error("INTERNAL_ERROR", "Unexpected server error", 500)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "notification", "status": "UP"}), 200


# ---------- helpers ----------

def fetch(service, path, what, required=()):
    """GET from another service. 404 -> NotFoundError, anything else odd -> 503.

    `required` lists the JSON fields we need. A reply without them is treated like
    a broken service (503) instead of crashing later with a KeyError.
    """
    status, body = call_service(service, path)
    if status == 404:
        raise NotFoundError(f"{what} not found")
    if status != 200 or not isinstance(body, dict):
        raise ServiceError(service, f"{service} service rejected the request")
    if any(field not in body or body[field] is None for field in required):
        raise ServiceError(service, f"{service} service returned an incomplete reply")
    return body


def build_messages(ntype, appointment_id, patient, doctor, slot, total):
    clinic = config.CLINIC_NAME
    name = patient["name"]
    date = slot["slot_date"]
    time = slot["start_time"]
    doc = doctor["name"]
    room = doctor.get("room", "")

    if ntype == "CONFIRMED":
        subject = f"[{clinic}] Appointment #{appointment_id} confirmed"
        body = (
            f"Dear {name}, your appointment with {doc} is on {date} at {time}, "
            f"room {room}. Amount due: {total:.2f} EGP."
        )
        sms = f"{clinic}: Appt #{appointment_id} confirmed {date} {time}. Pay {total:.2f} EGP."
    elif ntype == "CANCELLED":
        subject = f"[{clinic}] Appointment #{appointment_id} cancelled"
        body = (
            f"Dear {name}, your appointment with {doc} on {date} at {time} "
            f"has been cancelled."
        )
        sms = f"{clinic}: Appt #{appointment_id} cancelled ({date} {time})."
    elif ntype == "COMPLETED":
        subject = f"[{clinic}] Appointment #{appointment_id} completed"
        body = (
            f"Dear {name}, thank you for visiting {doc}. Your appointment "
            f"#{appointment_id} on {date} is completed."
        )
        sms = f"{clinic}: Appt #{appointment_id} completed. Thank you."
    else:  # RESCHEDULED
        subject = f"[{clinic}] Appointment #{appointment_id} rescheduled"
        body = (
            f"Dear {name}, your appointment with {doc} was moved to {date} "
            f"at {time}, room {room}."
        )
        sms = f"{clinic}: Appt #{appointment_id} rescheduled to {date} {time}."

    return subject, body, sms


def log_messages(appointment_id, patient_id, ntype, email_text, sms_text):
    sql = (
        "INSERT INTO notification_log "
        "(appointment_id, patient_id, channel, type, message) "
        "VALUES (%s, %s, %s, %s, %s)"
    )
    conn = mysql.connector.connect(**config.DB_CONFIG)
    try:
        cursor = conn.cursor()
        cursor.execute(sql, (appointment_id, patient_id, "EMAIL", ntype, email_text))
        cursor.execute(sql, (appointment_id, patient_id, "SMS", ntype, sms_text))
        conn.commit()
    finally:
        conn.close()


# ---------- endpoints ----------

@app.route("/api/notifications/send", methods=["POST"])
def send_notification():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("VALIDATION_ERROR", "Request body must be a JSON object", 400)
    appointment_id = data.get("appointment_id")
    ntype = data.get("type")

    if (
        not isinstance(appointment_id, int)
        or isinstance(appointment_id, bool)
        or appointment_id <= 0
    ):
        return error("VALIDATION_ERROR", "appointment_id must be a positive integer", 400)
    if ntype not in VALID_TYPES:
        return error(
            "VALIDATION_ERROR", f"type must be one of {', '.join(VALID_TYPES)}", 400
        )

    # 1. Appointment -> patient_id, doctor_id, slot_id
    appointment = fetch(
        "appointment",
        f"/api/appointments/{appointment_id}",
        f"Appointment {appointment_id}",
        required=("patient_id", "doctor_id", "slot_id"),
    )
    # 2. Patient -> name, email, phone
    patient = fetch(
        "patient",
        f"/api/patients/{appointment['patient_id']}",
        "Patient",
        required=("name", "email", "phone"),
    )
    # 3. Doctor & Schedule twice: doctor (name, room) and slot (date, time)
    doctor = fetch(
        "doctor", f"/api/doctors/{appointment['doctor_id']}", "Doctor", required=("name",)
    )
    slot = fetch(
        "doctor",
        f"/api/slots/{appointment['slot_id']}",
        "Slot",
        required=("slot_date", "start_time"),
    )
    # 4. CONFIRMED only: Billing -> invoice total
    total = 0.0
    if ntype == "CONFIRMED":
        invoice = fetch(
            "billing",
            f"/api/billing/invoices/{appointment_id}",
            f"Invoice for appointment {appointment_id}",
            required=("total",),
        )
        try:
            total = float(invoice["total"])
        except (TypeError, ValueError):
            raise ServiceError("billing", "billing service returned an invalid total")

    subject, body, sms = build_messages(
        ntype, appointment_id, patient, doctor, slot, total
    )
    email_text = f"Subject: {subject}\nBody: {body}"

    # 5. Save 2 rows in notification_log, then print EMAIL and SMS
    try:
        log_messages(appointment_id, appointment["patient_id"], ntype, email_text, sms)
    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

    print(f"EMAIL TO: {patient['email']}\nSubject: {subject}\nBody: {body}", flush=True)
    print(f"SMS TO: {patient['phone']} | {sms}", flush=True)

    return jsonify({"logged": 2}), 201


@app.route("/api/notifications", methods=["GET"])
def list_notifications():
    raw = request.args.get("patient_id")
    if raw is None or not raw.isdigit() or int(raw) <= 0:
        return error(
            "VALIDATION_ERROR", "patient_id is required and must be a positive integer", 400
        )

    sql = (
        "SELECT notification_id, appointment_id, patient_id, channel, type, "
        "message, sent_at FROM notification_log WHERE patient_id = %s "
        "ORDER BY sent_at DESC, notification_id DESC"
    )
    try:
        conn = mysql.connector.connect(**config.DB_CONFIG)
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(sql, (int(raw),))
            rows = cursor.fetchall()
        finally:
            conn.close()
    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

    for row in rows:
        if row["sent_at"] is not None:
            row["sent_at"] = row["sent_at"].strftime("%Y-%m-%d %H:%M:%S")
    return jsonify(rows), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT)
