"""Read-only appointment endpoints (Phase 2, Member 3)."""

from datetime import datetime

import mysql.connector
from flask import Blueprint, jsonify, request

from db import get_connection
from service_client import ServiceError, call_service

queries = Blueprint("queries", __name__)

COLUMNS = (
    "appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at"
)


def serialize_appointment(row):
    row["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
    row["updated_at"] = row["updated_at"].isoformat() if row["updated_at"] else None
    return row


def _database_error():
    return ServiceError("SERVICE_UNAVAILABLE", "Database is unavailable", 503)


@queries.get("/api/appointments/<int:appointment_id>")
def get_appointment(appointment_id):
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {COLUMNS} FROM appointments WHERE appointment_id = %s",
            (appointment_id,),
        )
        row = cursor.fetchone()
    except mysql.connector.Error:
        raise _database_error()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()

    if row is None:
        raise ServiceError("NOT_FOUND", "Appointment not found", 404)
    return jsonify(serialize_appointment(row)), 200


def _positive_int(name):
    raw = request.args.get(name)
    if raw is None or not raw.isascii() or not raw.isdigit() or int(raw) <= 0:
        raise ServiceError("VALIDATION_ERROR", f"{name} must be a positive integer", 400)
    return int(raw)


def _required_date():
    raw = request.args.get("date", "")
    try:
        parsed = datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        parsed = None
    # strptime also accepts "2026-1-5", which would never match a slot_date
    if parsed is None or parsed.date().isoformat() != raw:
        raise ServiceError("VALIDATION_ERROR", "date is required in YYYY-MM-DD format", 400)
    return raw


def _fetch_appointments(column, value):
    """column is always a fixed name from this file, never user input."""
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {COLUMNS} FROM appointments WHERE {column} = %s "
            "ORDER BY created_at DESC, appointment_id DESC",
            (value,),
        )
        rows = cursor.fetchall()
    except mysql.connector.Error:
        raise _database_error()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()

    return [serialize_appointment(row) for row in rows]


def _appointments_on_date(rows, date):
    matching = []
    for row in rows:
        try:
            slot = call_service(
                "doctor",
                f"/api/slots/{row['slot_id']}",
                fields=("slot_date", "start_time"),
                errors=(404,),
            )
        except ServiceError as error:
            if error.status == 404:
                continue  # the slot no longer exists, so it is not on any date
            raise

        if slot["slot_date"] == date:
            matching.append({**row, **slot})
    return matching


@queries.get("/api/appointments")
def list_appointments():
    # Mode B (F1): doctor dashboard
    if "doctor_id" in request.args:
        doctor_id = _positive_int("doctor_id")
        date = _required_date()
        rows = _fetch_appointments("doctor_id", doctor_id)
        return jsonify(_appointments_on_date(rows, date)), 200

    # Mode A: a patient's appointments
    if "patient_id" not in request.args:
        raise ServiceError("VALIDATION_ERROR", "patient_id or doctor_id is required", 400)
    patient_id = _positive_int("patient_id")
    return jsonify(_fetch_appointments("patient_id", patient_id)), 200
