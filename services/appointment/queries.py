"""Read-only appointment endpoints (Phase 2, Member 3)."""

import mysql.connector
from flask import Blueprint, jsonify, request

from db import get_connection
from service_client import ServiceError

queries = Blueprint("queries", __name__)

COLUMNS = (
    "appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at"
)


def _row_to_json(row):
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
    return jsonify(_row_to_json(row)), 200


@queries.get("/api/appointments")
def list_appointments():
    raw = request.args.get("patient_id")
    if raw is None or not raw.isascii() or not raw.isdigit() or int(raw) <= 0:
        raise ServiceError("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
    patient_id = int(raw)

    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {COLUMNS} FROM appointments WHERE patient_id = %s "
            "ORDER BY created_at DESC, appointment_id DESC",
            (patient_id,),
        )
        rows = cursor.fetchall()
    except mysql.connector.Error:
        raise _database_error()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()

    return jsonify([_row_to_json(row) for row in rows]), 200