"""F2 (bonus): reschedule a CONFIRMED appointment to another slot of the same doctor."""

import mysql.connector
from flask import Blueprint, current_app, request

from db import get_connection
from service_client import ServiceError, call_service as _call

reschedule = Blueprint("reschedule", __name__)

COLUMNS = (
    "appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at"
)


def _database_error():
    return ServiceError("SERVICE_UNAVAILABLE", "Database is unavailable", 503)


def _load_appointment(appointment_id):
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {COLUMNS} FROM appointments WHERE appointment_id = %s",
            (appointment_id,),
        )
        return cursor.fetchone()
    except mysql.connector.Error:
        current_app.logger.exception("Could not load appointment %s", appointment_id)
        raise _database_error()
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


def _move_appointment(appointment_id, old_slot_id, new_slot_id):
    """Point the appointment at the new slot. Returns False if it changed meanwhile."""
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE appointments SET slot_id = %s "
            "WHERE appointment_id = %s AND slot_id = %s AND status = 'CONFIRMED'",
            (new_slot_id, appointment_id, old_slot_id),
        )
        connection.commit()
        return cursor.rowcount == 1
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


def _slot_call(slot_id, action, **kwargs):
    return _call("doctor", f"/api/slots/{slot_id}/{action}", method="PUT", **kwargs)


def _undo(slot_id, action):
    """Best-effort compensation: never hide the original error behind a second one."""
    try:
        _slot_call(slot_id, action, errors=(404, 409))
    except ServiceError:
        current_app.logger.exception("Compensation failed: %s slot %s", action, slot_id)


def _row_to_json(row):
    row["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
    row["updated_at"] = row["updated_at"].isoformat() if row["updated_at"] else None
    return row


@reschedule.put("/api/appointments/<int:appointment_id>/reschedule")
def reschedule_appointment(appointment_id):
    # 1. Validate the body
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ServiceError("VALIDATION_ERROR", "Request body must be a JSON object", 400)
    new_slot_id = data.get("new_slot_id")
    if type(new_slot_id) is not int or new_slot_id <= 0:
        raise ServiceError("VALIDATION_ERROR", "new_slot_id must be a positive integer", 400)

    # 2. Load the appointment: it must exist and be CONFIRMED
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        raise ServiceError("NOT_FOUND", "Appointment not found", 404)
    if appointment["status"] != "CONFIRMED":
        raise ServiceError(
            "INVALID_STATUS",
            f"Only CONFIRMED appointments can be rescheduled (status is {appointment['status']})",
            409,
        )
    old_slot_id = appointment["slot_id"]
    if new_slot_id == old_slot_id:
        raise ServiceError(
            "VALIDATION_ERROR", "new_slot_id is already this appointment's slot", 400
        )

    # 3. The new slot must exist and belong to the same doctor
    slot = _call(
        "doctor",
        f"/api/slots/{new_slot_id}",
        errors=(404,),
        fields=("slot_id", "doctor_id", "slot_date", "start_time"),
    )
    if slot.pop("doctor_id") != appointment["doctor_id"]:
        raise ServiceError(
            "VALIDATION_ERROR", "The new slot does not belong to the appointment's doctor", 400
        )

    # 4. Reserve the NEW slot first (404 / 409 SLOT_NOT_AVAILABLE pass through)
    _slot_call(new_slot_id, "reserve", errors=(404, 409))

    # 5. Release the OLD slot. If that fails, give the new slot back and stop.
    try:
        _slot_call(old_slot_id, "release", errors=(404, 409))
    except ServiceError as error:
        if error.status != 409:  # 409 = old slot already free, which is what we want
            _undo(new_slot_id, "release")
            raise

    # 6. Update the appointment's slot_id. The invoice is NOT touched: same doctor, same fee.
    try:
        moved = _move_appointment(appointment_id, old_slot_id, new_slot_id)
    except mysql.connector.Error:
        current_app.logger.exception("Could not move appointment %s", appointment_id)
        _undo(old_slot_id, "reserve")  # appointment still points at the old slot
        _undo(new_slot_id, "release")
        raise _database_error()
    if not moved:
        # Someone cancelled / rescheduled it in the meantime: leave their result alone.
        _undo(new_slot_id, "release")
        raise ServiceError(
            "INVALID_STATUS", "The appointment changed while it was being rescheduled", 409
        )

    # 7. Notify RESCHEDULED. A failure here never undoes the reschedule.
    try:
        _call(
            "notification",
            "/api/notifications/send",
            method="POST",
            payload={"appointment_id": appointment_id, "type": "RESCHEDULED"},
            success=201,
        )
    except ServiceError:
        notification = "FAILED"
    else:
        notification = "SENT"

    updated = _load_appointment(appointment_id)
    result = _row_to_json(updated)
    result["slot"] = slot
    result["notification"] = notification
    return result, 200
