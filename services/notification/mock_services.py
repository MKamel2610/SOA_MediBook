"""Fake Appointment/Doctor/Patient/Billing services, so you can test the
Notification Service before your teammates finish theirs.

Run only the ones that are NOT running for real, for example:
    python mock_services.py appointment billing
Names: appointment (5001), doctor (5002), billing (5003), patient (5004)
Use appointment_id 1 for a normal test, 999 for "not found".
"""
import sys
import threading
import time

from flask import Flask, jsonify
from werkzeug.serving import make_server


def nf():
    return jsonify({"error": {"code": "NOT_FOUND", "message": "not found"}}), 404


def appointment_app():
    app = Flask("mock_appointment")

    @app.route("/api/appointments/<int:i>")
    def get(i):
        if i == 999:
            return nf()
        return jsonify({"appointment_id": i, "patient_id": 1, "doctor_id": 1,
                        "slot_id": 2, "status": "CONFIRMED"})
    return app


def doctor_app():
    app = Flask("mock_doctor")

    @app.route("/api/doctors/<int:i>")
    def doctor(i):
        return jsonify({"doctor_id": i, "name": "Dr. Mona Khaled",
                        "specialty": "Cardiology", "consultation_fee": 600.00,
                        "room": "A-101"})

    @app.route("/api/slots/<int:i>")
    def slot(i):
        return jsonify({"slot_id": i, "doctor_id": 1, "slot_date": "2026-12-27",
                        "start_time": "10:30", "status": "BOOKED"})
    return app


def patient_app():
    app = Flask("mock_patient")

    @app.route("/api/patients/<int:i>")
    def get(i):
        return jsonify({"patient_id": i, "name": "Sara", "email": "sara@example.com",
                        "phone": "01098765432", "insurance_plan_code": "GOLD",
                        "completed_visits": 5})
    return app


def billing_app():
    app = Flask("mock_billing")

    @app.route("/api/billing/invoices/<int:i>")
    def get(i):
        return jsonify({"invoice_id": 1, "appointment_id": i, "total": 135.00})
    return app


MOCKS = {
    "appointment": (appointment_app, 5001),
    "doctor": (doctor_app, 5002),
    "billing": (billing_app, 5003),
    "patient": (patient_app, 5004),
}

if __name__ == "__main__":
    names = sys.argv[1:] or list(MOCKS)
    for name in names:
        factory, port = MOCKS[name]
        server = make_server("127.0.0.1", port, factory(), threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"mock {name} on {port}")
    print("Press Ctrl+C to stop")
    while True:
        time.sleep(1)
