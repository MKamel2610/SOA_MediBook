"""Coordinate the Appointment Service booking flow."""

import mysql.connector
import requests
from flask import Blueprint, current_app, request

import config


booking = Blueprint("booking", __name__)
REQUEST_TIMEOUT = 3
BOOKING_IDS = ("patient_id", "doctor_id", "slot_id")


class BookingError(Exception):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.status = status


@booking.errorhandler(BookingError)
def handle_booking_error(error):
    return {"error": {"code": error.code, "message": str(error)}}, error.status


def _unavailable(service):
    return BookingError("SERVICE_UNAVAILABLE", f"{service} service is unavailable", 503)


def _call(service, path, *, method="GET", payload=None, success=200, errors=(), fields=()):
    try:
        response = requests.request(
            method,
            config.SERVICE_URLS[service] + path,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as error:
        raise _unavailable(service) from error

    if response.status_code not in (success, *errors):
        raise _unavailable(service)
    if response.status_code == success and not fields:
        return

    try:
        body = response.json()
        if response.status_code != success:
            detail = body["error"]
            raise BookingError(detail["code"], detail["message"], response.status_code)
        return {field: body[field] for field in fields}
    except (ValueError, TypeError, KeyError) as error:
        raise _unavailable(service) from error


def _insert_appointment(patient_id, doctor_id, slot_id, reason):
    with mysql.connector.connect(**config.DB_CONFIG) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status) "
                "VALUES (%s, %s, %s, %s, 'CONFIRMED')",
                (patient_id, doctor_id, slot_id, reason),
            )
            appointment_id = cursor.lastrowid
            connection.commit()
    return appointment_id


def _cancel_appointment(appointment_id):
    with mysql.connector.connect(**config.DB_CONFIG) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE appointments SET status = 'CANCELLED' "
                "WHERE appointment_id = %s AND status = 'CONFIRMED'",
                (appointment_id,),
            )
            connection.commit()


def _release_slot(slot_path):
    try:
        _call("doctor", f"{slot_path}/release", method="PUT")
    except BookingError:
        current_app.logger.exception("Could not release reserved slot %s", slot_path)


@booking.post("/api/appointments/book")
def book_appointment():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BookingError("VALIDATION_ERROR", "Request body must be a JSON object", 400)
    if any(type(data.get(field)) is not int or data[field] <= 0 for field in BOOKING_IDS):
        raise BookingError(
            "VALIDATION_ERROR", "patient_id, doctor_id and slot_id must be positive integers", 400
        )
    reason = data.get("reason")
    if not isinstance(reason, str) or len(reason) > 255:
        raise BookingError("VALIDATION_ERROR", "reason must be text up to 255 characters", 400)

    patient_id, doctor_id, slot_id = (data[field] for field in BOOKING_IDS)
    _call("patient", f"/api/patients/{patient_id}", errors=(404,), fields=("patient_id",))
    slot_path = f"/api/slots/{slot_id}"
    slot = _call(
        "doctor", slot_path, errors=(404,), fields=("slot_id", "doctor_id", "slot_date", "start_time")
    )
    if slot.pop("doctor_id") != doctor_id:
        raise BookingError("VALIDATION_ERROR", "The slot does not belong to the requested doctor", 400)
    doctor = _call(
        "doctor", f"/api/doctors/{doctor_id}", errors=(404,), fields=("doctor_id", "name", "room")
    )
    _call("doctor", f"{slot_path}/reserve", method="PUT", errors=(404, 409))

    try:
        appointment_id = _insert_appointment(patient_id, doctor_id, slot_id, reason)
    except mysql.connector.Error:
        current_app.logger.exception("Could not save appointment for slot %s", slot_id)
        _release_slot(slot_path)
        raise BookingError("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

    try:
        invoice = _call(
            "billing",
            "/api/billing/invoices",
            method="POST",
            payload={"appointment_id": appointment_id, "patient_id": patient_id, "doctor_id": doctor_id},
            success=201,
            fields=("total", "insurance_covered", "booking_fee"),
        )
    except BookingError:
        _release_slot(slot_path)
        try:
            _cancel_appointment(appointment_id)
        except mysql.connector.Error:
            current_app.logger.exception("Could not cancel appointment %s", appointment_id)
        raise

    try:
        _call(
            "notification",
            "/api/notifications/send",
            method="POST",
            payload={"appointment_id": appointment_id, "type": "CONFIRMED"},
            success=201,
        )
    except BookingError:
        notification = "FAILED"
    else:
        notification = "SENT"

    return {
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": doctor,
        "slot": slot,
        "invoice": invoice,
        "notification": notification,
    }, 201
