"""Opt-in smoke test against the local MediBook services and MySQL.

Start MySQL and the Appointment, Doctor, Billing, and Patient services.
Set MEDIBOOK_LIFECYCLE_LIVE=1 and run this file with Python.
The test leaves a demo patient and an occupied completed slot locally.
"""

import os
import unittest
from uuid import uuid4

import requests

from config import SERVICE_URLS


@unittest.skipUnless(os.getenv("MEDIBOOK_LIFECYCLE_LIVE") == "1", "Requires local MediBook services")
class LiveLifecycleTests(unittest.TestCase):
    def request(self, service, method, path, expected, body=None):
        response = requests.request(
            method, SERVICE_URLS[service] + path, json=body, timeout=15
        )
        self.assertEqual(response.status_code, expected, response.text)
        return response.json()

    def available_slot(self):
        doctors = self.request("doctor", "GET", "/api/doctors", 200)
        for doctor in doctors:
            doctor_id = doctor["doctor_id"]
            slots = self.request("doctor", "GET", f"/api/doctors/{doctor_id}/slots", 200)
            if slots:
                return doctor_id, slots[0]["slot_id"]
        self.fail("The local database needs at least one available slot")

    def test_cancel_releases_the_slot_then_complete_increments_visits_once(self):
        doctor_id, slot_id = self.available_slot()
        patient = self.request("patient", "POST", "/api/patients/register", 201, {
            "name": "Phase 3 Smoke Test",
            "email": f"phase3-{uuid4().hex}@example.com",
            "phone": "01000000111",
            "password": "MediBookLocalSmoke123",
        })
        patient_id = patient["patient_id"]
        booking = {
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "slot_id": slot_id,
            "reason": "Phase 3 smoke test",
        }

        result = self.request("appointment", "POST", "/api/appointments/book", 201, booking)
        cancelled_id = result["appointment_id"]
        cancel_path = f"/api/appointments/{cancelled_id}/cancel"
        self.assertEqual(self.request("appointment", "PUT", cancel_path, 200)["status"], "CANCELLED")
        self.assertEqual(
            self.request("billing", "GET", f"/api/billing/invoices/{cancelled_id}", 200)["status"],
            "CANCELLED",
        )
        slot_path = f"/api/slots/{slot_id}"
        self.assertEqual(self.request("doctor", "GET", slot_path, 200)["status"], "AVAILABLE")
        self.assertEqual(
            self.request("appointment", "PUT", cancel_path, 409)["error"]["code"],
            "INVALID_STATUS",
        )

        result = self.request("appointment", "POST", "/api/appointments/book", 201, booking)
        completed_id = result["appointment_id"]
        complete_path = f"/api/appointments/{completed_id}/complete"
        self.assertEqual(self.request("appointment", "PUT", complete_path, 200)["status"], "COMPLETED")
        self.assertEqual(
            self.request("appointment", "PUT", complete_path, 409)["error"]["code"],
            "INVALID_STATUS",
        )
        profile = self.request("patient", "GET", f"/api/patients/{patient_id}", 200)
        self.assertEqual(profile["completed_visits"], patient["completed_visits"] + 1)
        self.assertEqual(self.request("doctor", "GET", slot_path, 200)["status"], "BOOKED")
        self.assertEqual(
            self.request("billing", "GET", f"/api/billing/invoices/{completed_id}", 200)["status"],
            "ISSUED",
        )


if __name__ == "__main__":
    unittest.main()
