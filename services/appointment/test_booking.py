"""Regression checks for booking and its compensation steps."""

import unittest
from unittest.mock import Mock, patch

import mysql.connector
import requests

import booking
import service_client
from app import app


BOOK_PATH = "/api/appointments/book"
BOOKING = {"patient_id": 1, "doctor_id": 2, "slot_id": 3, "reason": "Follow-up"}
SLOT = {"slot_id": 3, "doctor_id": 2, "slot_date": "2026-12-27", "start_time": "10:00"}
DOCTOR = {"doctor_id": 2, "name": "Dr. Hany Fawzy", "room": "A-102"}
INVOICE = {"total": 206.0, "insurance_covered": 175.0, "booking_fee": 31.0}


def reply(status, body=None):
    return Mock(status_code=status, json=Mock(return_value=body))


def failure(status, code, message):
    return reply(status, {"error": {"code": code, "message": message}})


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        http = patch.object(service_client.requests, "request")
        connect = patch.object(booking.mysql.connector, "connect")
        self.http = http.start()
        self.connect = connect.start()
        self.addCleanup(http.stop)
        self.addCleanup(connect.stop)
        self.connection = self.connect.return_value.__enter__.return_value
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.cursor.lastrowid = 17
        self.upstream = [
            reply(200, {"patient_id": 1}),
            reply(200, SLOT),
            reply(200, DOCTOR),
            reply(200),
        ]

    def test_success_commits_before_notification_and_returns_booking(self):
        upstream = iter([*self.upstream, reply(201, INVOICE)])

        def dispatch(*args, **kwargs):
            if args[1].endswith("/api/notifications/send"):
                self.connection.commit.assert_called_once_with()
                self.assertEqual(kwargs["json"], {"appointment_id": 17, "type": "CONFIRMED"})
                return reply(201, {"logged": 2})
            return next(upstream)

        self.http.side_effect = dispatch
        response = self.client.post(BOOK_PATH, json=BOOKING)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json, {
            "appointment_id": 17,
            "status": "CONFIRMED",
            "doctor": DOCTOR,
            "slot": {key: value for key, value in SLOT.items() if key != "doctor_id"},
            "invoice": INVOICE,
            "notification": "SENT",
        })
        self.assertEqual(self.cursor.execute.call_args.args[1], (1, 2, 3, "Follow-up"))
        self.assertIn("INSERT INTO appointments", self.cursor.execute.call_args.args[0])
        self.assertEqual(self.http.call_args_list[4].kwargs["json"], {
            "appointment_id": 17, "patient_id": 1, "doctor_id": 2,
        })
        self.assertTrue(all(call.kwargs["timeout"] == 3 for call in self.http.call_args_list))

    def test_invalid_payloads_have_no_side_effects(self):
        cases = [
            [],
            {key: value for key, value in BOOKING.items() if key != "reason"},
            {**BOOKING, "reason": "a" * 256},
            {**BOOKING, "patient_id": True},
            {**BOOKING, "doctor_id": 0},
            {**BOOKING, "slot_id": "3"},
        ]
        for data in cases:
            with self.subTest(data=data):
                response = self.client.post(BOOK_PATH, json=data)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json["error"]["code"], "VALIDATION_ERROR")
        self.http.assert_not_called()
        self.connect.assert_not_called()

    def test_missing_patient_or_slot_returns_not_found(self):
        missing = failure(404, "NOT_FOUND", "Missing")
        for replies in ([missing], [self.upstream[0], missing]):
            with self.subTest(replies=replies):
                self.http.side_effect = replies
                response = self.client.post(BOOK_PATH, json=BOOKING)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json["error"]["code"], "NOT_FOUND")
        self.connect.assert_not_called()

    def test_slot_for_different_doctor_is_not_reserved(self):
        self.http.side_effect = [self.upstream[0], reply(200, {**SLOT, "doctor_id": 9})]
        response = self.client.post(BOOK_PATH, json=BOOKING)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.http.call_count, 2)
        self.connect.assert_not_called()

    def test_reservation_conflict_creates_no_appointment(self):
        conflict = failure(409, "SLOT_NOT_AVAILABLE", "Slot is already booked")
        self.http.side_effect = [*self.upstream[:3], conflict]
        response = self.client.post(BOOK_PATH, json=BOOKING)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["error"]["code"], "SLOT_NOT_AVAILABLE")
        self.connect.assert_not_called()

    def test_billing_failure_releases_slot_and_cancels_appointment(self):
        for billing_error in (requests.Timeout(), reply(503), reply(201, {})):
            with self.subTest(billing_error=billing_error):
                self.http.reset_mock()
                self.cursor.reset_mock()
                self.connection.commit.reset_mock()
                self.http.side_effect = [*self.upstream, billing_error, reply(200)]
                response = self.client.post(BOOK_PATH, json=BOOKING)

                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json["error"]["code"], "SERVICE_UNAVAILABLE")
                self.assertEqual(self.http.call_count, 6)
                self.assertTrue(self.http.call_args.args[1].endswith("/api/slots/3/release"))
                statement, params = self.cursor.execute.call_args.args
                self.assertIn("SET status = 'CANCELLED'", statement)
                self.assertEqual(params, (17,))
                self.assertEqual(self.connection.commit.call_count, 2)

    def test_notification_failure_keeps_booking_and_invoice(self):
        self.http.side_effect = [*self.upstream, reply(201, INVOICE), requests.ConnectionError()]
        response = self.client.post(BOOK_PATH, json=BOOKING)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["status"], "CONFIRMED")
        self.assertEqual(response.json["notification"], "FAILED")
        self.assertEqual(response.json["invoice"], INVOICE)
        self.assertEqual(self.http.call_count, 6)
        self.cursor.execute.assert_called_once()
        self.connection.commit.assert_called_once()

    def test_database_failure_releases_slot_without_charging(self):
        self.connect.side_effect = mysql.connector.Error("database is down")
        self.http.side_effect = [*self.upstream, reply(200)]
        with self.assertLogs(app.logger, level="ERROR"):
            response = self.client.post(BOOK_PATH, json=BOOKING)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.http.call_count, 5)
        self.assertTrue(self.http.call_args.args[1].endswith("/api/slots/3/release"))


if __name__ == "__main__":
    unittest.main()
