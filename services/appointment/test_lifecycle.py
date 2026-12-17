"""Tests for the Phase 3 appointment cancel and complete endpoints."""

from datetime import datetime
import unittest
from unittest.mock import call, patch

import mysql.connector

from app import app
import lifecycle
from service_client import ServiceError, unavailable


APPOINTMENT = {
    "appointment_id": 17,
    "patient_id": 1,
    "doctor_id": 2,
    "slot_id": 3,
    "reason": "Follow-up",
    "status": "CONFIRMED",
    "created_at": datetime(2026, 12, 17, 9),
    "updated_at": datetime(2026, 12, 17, 9),
}
RELEASE = call("doctor", "/api/slots/3/release", method="PUT", errors=(409,))
CANCEL_INVOICE = call("billing", "/api/billing/invoices/17/cancel", method="PUT", errors=(409,))
RESERVE = call("doctor", "/api/slots/3/reserve", method="PUT")
INCREMENT_VISITS = call("patient", "/api/patients/1/visits", method="PUT")
OPERATIONS = (("cancel", "CANCELLED"), ("complete", "COMPLETED"))


def notification(status):
    return call(
        "notification",
        "/api/notifications/send",
        method="POST",
        payload={"appointment_id": 17, "type": status},
        success=201,
    )


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        connection = patch.object(lifecycle, "get_connection")
        service = patch.object(lifecycle, "call_service")
        self.connect = connection.start()
        self.remote = service.start()
        self.addCleanup(connection.stop)
        self.addCleanup(service.stop)
        self.connection = self.connect.return_value.__enter__.return_value
        self.cursor = self.connection.cursor.return_value.__enter__.return_value

    def put(self, operation):
        return self.client.put(f"/api/appointments/17/{operation}")

    def rows_for_transition(self, status):
        self.cursor.fetchone.side_effect = [
            APPOINTMENT.copy(),
            {**APPOINTMENT, "status": status, "updated_at": datetime(2026, 12, 17, 10)},
        ]

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.json["error"]["code"], code)

    def test_cancel_returns_updated_appointment_and_notifies_after_commit(self):
        self.rows_for_transition("CANCELLED")

        def check_order(service, path, **kwargs):
            if service == "notification":
                self.connection.commit.assert_called_once_with()
            else:
                self.connection.commit.assert_not_called()
                self.assertIn(
                    call("UPDATE appointments SET status = %s WHERE appointment_id = %s", ("CANCELLED", 17)),
                    self.cursor.execute.call_args_list,
                )

        self.remote.side_effect = check_order
        response = self.put("cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {
            **APPOINTMENT,
            "status": "CANCELLED",
            "created_at": "2026-12-17T09:00:00",
            "updated_at": "2026-12-17T10:00:00",
        })
        self.assertTrue(self.cursor.execute.call_args_list[0].args[0].endswith("FOR UPDATE"))
        self.assertEqual(self.remote.call_args_list, [RELEASE, CANCEL_INVOICE, notification("CANCELLED")])

    def test_complete_increments_visits_and_returns_updated_appointment(self):
        self.rows_for_transition("COMPLETED")
        response = self.put("complete")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["appointment_id"], 17)
        self.assertEqual(response.json["status"], "COMPLETED")
        self.assertEqual(self.remote.call_args_list, [INCREMENT_VISITS, notification("COMPLETED")])
        self.connection.commit.assert_called_once_with()

    def test_missing_appointment_returns_404(self):
        self.cursor.fetchone.return_value = None
        for operation, _ in OPERATIONS:
            with self.subTest(operation=operation):
                self.assert_error(self.put(operation), 404, "NOT_FOUND")
        self.remote.assert_not_called()
        self.connection.commit.assert_not_called()

    def test_terminal_appointment_returns_409_without_side_effects(self):
        for operation, _ in OPERATIONS:
            for status in ("CANCELLED", "COMPLETED"):
                with self.subTest(operation=operation, status=status):
                    self.cursor.fetchone.return_value = {**APPOINTMENT, "status": status}
                    self.assert_error(self.put(operation), 409, "INVALID_STATUS")
        self.remote.assert_not_called()
        self.connection.commit.assert_not_called()

    def test_notification_outage_keeps_successful_transitions(self):
        for operation, status in OPERATIONS:
            with self.subTest(operation=operation):
                self.rows_for_transition(status)
                related_count = 2 if operation == "cancel" else 1
                self.remote.side_effect = [None] * related_count + [unavailable("notification")]
                with self.assertLogs(app.logger, level="WARNING"):
                    response = self.put(operation)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["status"], status)
        self.assertEqual(self.connection.commit.call_count, 2)
        self.connection.rollback.assert_not_called()

    def test_doctor_outage_rolls_back_without_contacting_billing(self):
        self.rows_for_transition("CANCELLED")
        self.remote.side_effect = unavailable("doctor")
        self.assert_error(self.put("cancel"), 503, "SERVICE_UNAVAILABLE")
        self.assertEqual(self.remote.call_args_list, [RELEASE])
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_billing_outage_restores_slot_and_rolls_back_appointment(self):
        self.rows_for_transition("CANCELLED")
        self.remote.side_effect = [None, unavailable("billing"), None]
        self.assert_error(self.put("cancel"), 503, "SERVICE_UNAVAILABLE")
        self.assertEqual(self.remote.call_args_list, [RELEASE, CANCEL_INVOICE, RESERVE])
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_already_released_slot_and_cancelled_invoice_can_be_reconciled(self):
        self.rows_for_transition("CANCELLED")
        self.remote.side_effect = [
            ServiceError("INVALID_STATUS", "Slot is not booked", 409),
            ServiceError("INVALID_STATUS", "Invoice is already cancelled", 409),
            None,
        ]
        self.assertEqual(self.put("cancel").status_code, 200)
        self.assertEqual(self.remote.call_args_list, [RELEASE, CANCEL_INVOICE, notification("CANCELLED")])
        self.connection.commit.assert_called_once_with()

    def test_patient_outage_rolls_back_without_sending_notification(self):
        self.rows_for_transition("COMPLETED")
        self.remote.side_effect = unavailable("patient")
        self.assert_error(self.put("complete"), 503, "SERVICE_UNAVAILABLE")
        self.assertEqual(self.remote.call_args_list, [INCREMENT_VISITS])
        self.connection.rollback.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_mysql_outage_returns_503(self):
        self.connect.side_effect = mysql.connector.Error("database is down")
        with self.assertLogs(app.logger, level="ERROR"):
            self.assert_error(self.put("cancel"), 503, "SERVICE_UNAVAILABLE")
        self.remote.assert_not_called()


if __name__ == "__main__":
    unittest.main()
