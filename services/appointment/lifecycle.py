"""Cancel confirmed appointments and record completed visits."""

import mysql.connector
from flask import Blueprint, current_app

from db import get_connection
from queries import COLUMNS, serialize_appointment
from service_client import ServiceError, call_service


lifecycle = Blueprint("lifecycle", __name__)


def _put_if_needed(service, path):
    """Treat an already released slot or cancelled invoice as finished."""
    try:
        call_service(service, path, method="PUT", errors=(409,))
    except ServiceError as error:
        if error.status != 409 or error.code != "INVALID_STATUS":
            raise
        return False
    return True


def _cancel_booking(appointment):
    slot_path = f"/api/slots/{appointment['slot_id']}"
    released = _put_if_needed("doctor", f"{slot_path}/release")

    try:
        _put_if_needed("billing", f"/api/billing/invoices/{appointment['appointment_id']}/cancel")
    except ServiceError:
        if released:
            try:
                call_service("doctor", f"{slot_path}/reserve", method="PUT")
            except ServiceError:
                current_app.logger.exception(
                    "Could not restore slot %s after invoice cancellation failed",
                    appointment["slot_id"],
                )
        raise


def _record_visit(appointment):
    call_service("patient", f"/api/patients/{appointment['patient_id']}/visits", method="PUT")


def _transition(appointment_id, status, update_related_services):
    select = f"SELECT {COLUMNS} FROM appointments WHERE appointment_id = %s"
    params = (appointment_id,)

    try:
        with get_connection() as connection:
            with connection.cursor(dictionary=True) as cursor:
                # Serialize cancel and complete requests for this appointment.
                cursor.execute(f"{select} FOR UPDATE", params)
                appointment = cursor.fetchone()
                if appointment is None:
                    raise ServiceError("NOT_FOUND", "Appointment not found", 404)
                if appointment["status"] != "CONFIRMED":
                    raise ServiceError(
                        "INVALID_STATUS",
                        f"Appointment has status {appointment['status']}. Only CONFIRMED appointments can change status.",
                        409,
                    )

                cursor.execute(
                    "UPDATE appointments SET status = %s WHERE appointment_id = %s",
                    (status, appointment_id),
                )
                cursor.execute(select, params)
                updated = serialize_appointment(cursor.fetchone())

                try:
                    update_related_services(appointment)
                except ServiceError:
                    connection.rollback()
                    raise
                connection.commit()
    except mysql.connector.Error as error:
        current_app.logger.exception("Could not update appointment %s", appointment_id)
        raise ServiceError("SERVICE_UNAVAILABLE", "Database is unavailable", 503) from error

    # Notification fetches the updated appointment through this service.
    try:
        call_service(
            "notification",
            "/api/notifications/send",
            method="POST",
            payload={"appointment_id": appointment_id, "type": status},
            success=201,
        )
    except ServiceError:
        current_app.logger.warning("Could not send %s notification for %s", status, appointment_id)

    return updated, 200


@lifecycle.put("/api/appointments/<int:appointment_id>/cancel")
def cancel_appointment(appointment_id):
    return _transition(appointment_id, "CANCELLED", _cancel_booking)


@lifecycle.put("/api/appointments/<int:appointment_id>/complete")
def complete_appointment(appointment_id):
    return _transition(appointment_id, "COMPLETED", _record_visit)
