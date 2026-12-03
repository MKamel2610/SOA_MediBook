from flask import Flask, jsonify, request
from database import get_db_connection

app = Flask(__name__)


# Convert database values into JSON-safe values
def serialize_doctor(doctor):
    if doctor:
        doctor["consultation_fee"] = float(doctor["consultation_fee"])
    return doctor


def serialize_slot(slot):
    if slot:
        slot["slot_date"] = slot["slot_date"].isoformat()
        slot["start_time"] = str(slot["start_time"])[:5]
    return slot


def error_response(code, message, status):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status


# Health check
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "doctor",
        "status": "UP"
    }), 200


# 1. Get all doctors, optionally filtered by specialty
@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    specialty = request.args.get("specialty")

    if specialty:
        cursor.execute(
            "SELECT * FROM doctors WHERE specialty = %s",
            (specialty,)
        )
    else:
        cursor.execute("SELECT * FROM doctors")

    doctors = cursor.fetchall()

    cursor.close()
    connection.close()

    doctors = [serialize_doctor(doctor) for doctor in doctors]

    return jsonify(doctors), 200


# 2. Get one doctor
@app.route("/api/doctors/<int:doctor_id>", methods=["GET"])
def get_doctor(doctor_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM doctors WHERE doctor_id = %s",
        (doctor_id,)
    )

    doctor = cursor.fetchone()

    cursor.close()
    connection.close()

    if doctor is None:
        return error_response(
            "DOCTOR_NOT_FOUND",
            "Doctor not found",
            404
        )

    return jsonify(serialize_doctor(doctor)), 200


# 3. Get available slots for a doctor
@app.route("/api/doctors/<int:doctor_id>/slots", methods=["GET"])
def get_doctor_slots(doctor_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT doctor_id FROM doctors WHERE doctor_id = %s",
        (doctor_id,)
    )

    doctor = cursor.fetchone()

    if doctor is None:
        cursor.close()
        connection.close()

        return error_response(
            "DOCTOR_NOT_FOUND",
            "Doctor not found",
            404
        )

    date = request.args.get("date")

    if date:
        cursor.execute(
            """SELECT * FROM slots
               WHERE doctor_id = %s
               AND status = 'AVAILABLE'
               AND slot_date = %s
               ORDER BY slot_date, start_time""",
            (doctor_id, date)
        )
    else:
        cursor.execute(
            """SELECT * FROM slots
               WHERE doctor_id = %s
               AND status = 'AVAILABLE'
               ORDER BY slot_date, start_time""",
            (doctor_id,)
        )

    slots = cursor.fetchall()

    cursor.close()
    connection.close()

    slots = [serialize_slot(slot) for slot in slots]

    return jsonify(slots), 200


# 4. Get one slot
@app.route("/api/slots/<int:slot_id>", methods=["GET"])
def get_slot(slot_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM slots WHERE slot_id = %s",
        (slot_id,)
    )

    slot = cursor.fetchone()

    cursor.close()
    connection.close()

    if slot is None:
        return error_response(
            "SLOT_NOT_FOUND",
            "Slot not found",
            404
        )

    return jsonify(serialize_slot(slot)), 200


# 5. Reserve an available slot
@app.route("/api/slots/<int:slot_id>/reserve", methods=["PUT"])
def reserve_slot(slot_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """UPDATE slots
           SET status = 'BOOKED'
           WHERE slot_id = %s
           AND status = 'AVAILABLE'""",
        (slot_id,)
    )

    if cursor.rowcount == 0:
        connection.rollback()

        cursor.execute(
            "SELECT slot_id FROM slots WHERE slot_id = %s",
            (slot_id,)
        )

        slot = cursor.fetchone()

        cursor.close()
        connection.close()

        if slot is None:
            return error_response(
                "SLOT_NOT_FOUND",
                "Slot not found",
                404
            )

        return error_response(
            "SLOT_NOT_AVAILABLE",
            f"Slot {slot_id} is already booked",
            409
        )

    connection.commit()
    cursor.close()
    connection.close()

    return jsonify({
        "message": "Slot reserved successfully"
    }), 200


# 6. Release a booked slot
@app.route("/api/slots/<int:slot_id>/release", methods=["PUT"])
def release_slot(slot_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """UPDATE slots
           SET status = 'AVAILABLE'
           WHERE slot_id = %s
           AND status = 'BOOKED'""",
        (slot_id,)
    )

    if cursor.rowcount == 0:
        cursor.execute(
            "SELECT slot_id FROM slots WHERE slot_id = %s",
            (slot_id,)
        )

        slot = cursor.fetchone()

        cursor.close()
        connection.close()

        if slot is None:
            return error_response(
                "SLOT_NOT_FOUND",
                "Slot not found",
                404
            )

        return error_response(
            "INVALID_STATUS",
            "Slot is not currently booked",
            409
        )

    connection.commit()
    cursor.close()
    connection.close()

    return jsonify({
        "message": "Slot released successfully"
    }), 200


if __name__ == "__main__":
    app.run(port=5002, debug=True)
