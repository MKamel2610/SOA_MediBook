"""Tests for F2 reschedule: PUT /api/appointments/{id}/reschedule."""

import unittest
from datetime import datetime
from unittest.mock import MagicMock, Mock, patch

import mysql.connector

import reschedule
import service_client
from app import app

PATH = "/api/appointments/15/reschedule"
APPOINTMENT = {
    "appointment_id": 15, "patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup",
    "status": "CONFIRMED", "created_at": datetime(2026, 12, 16, 9, 0), "updated_at": datetime(2026, 12, 16, 9, 0),
}
NEW_SLOT = {"slot_id": 4, "doctor_id": 1, "slot_date": "2026-12-28", "start_time": "11:30"}


def reply(status, body=None):
    return Mock(status_code=status, json=Mock(return_value=body))


def failure(status, code, message="x"):
    return reply(status, {"error": {"code": code, "message": message}})


class RescheduleTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.appointment = dict(APPOINTMENT)
        self.moved_rows = 1
        self.sql = []

        http = patch.object(service_client.requests, "request")
        conn = patch.object(reschedule, "get_connection")
        self.http = http.start()
        self.get_connection = conn.start()
        self.addCleanup(http.stop)
        self.addCleanup(conn.stop)

        self.connection = self.get_connection.return_value
        self.cursor = self.connection.cursor.return_value
        self.cursor.fetchone.side_effect = lambda: self.appointment
        self.cursor.execute.side_effect = lambda sql, params=None: self.sql.append((sql, params))

        def rowcount():
            return self.moved_rows
        type(self.cursor).rowcount = property(lambda _: rowcount())

        self.routes = {
            ("GET", "/api/slots/4"): reply(200, NEW_SLOT),
            ("PUT", "/api/slots/4/reserve"): reply(200),
            ("PUT", "/api/slots/2/release"): reply(200),
            ("PUT", "/api/slots/2/reserve"): reply(200),
            ("PUT", "/api/slots/4/release"): reply(200),
            ("POST", "/api/notifications/send"): reply(201, {"logged": 2}),
        }
        self.http.side_effect = self.dispatch

    def dispatch(self, method, url, **kwargs):
        key = (method, url.split(":500")[1][1:])
        result = self.routes[key]
        if isinstance(result, Exception):
            raise result
        return result

    def urls(self):
        return [(c.args[0], c.args[1].split(":500")[1][1:]) for c in self.http.call_args_list]

    def put(self, body=None):
        return self.client.put(PATH, json={"new_slot_id": 4} if body is None else body)

    # ---------- success ----------
    def test_success_order_and_response(self):
        response = self.put()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["appointment_id"], 15)
        self.assertEqual(response.json["status"], "CONFIRMED")
        self.assertEqual(response.json["slot"], {"slot_id": 4, "slot_date": "2026-12-28", "start_time": "11:30"})
        self.assertEqual(response.json["notification"], "SENT")
        self.assertEqual(self.urls(), [
            ("GET", "/api/slots/4"),
            ("PUT", "/api/slots/4/reserve"),
            ("PUT", "/api/slots/2/release"),
            ("POST", "/api/notifications/send"),
        ])
        update_sql, params = [s for s in self.sql if s[0].startswith("UPDATE")][0]
        self.assertEqual(params, (4, 15, 2))
        self.assertIn("status = 'CONFIRMED'", update_sql)
        self.connection.commit.assert_called_once_with()

    def test_notification_is_sent_after_the_db_update(self):
        order = []
        self.connection.commit.side_effect = lambda: order.append("commit")
        original = self.dispatch

        def spy(method, url, **kwargs):
            if method == "POST":
                order.append("notify")
                self.assertEqual(kwargs["json"], {"appointment_id": 15, "type": "RESCHEDULED"})
            return original(method, url, **kwargs)

        self.http.side_effect = spy
        self.put()
        self.assertEqual(order, ["commit", "notify"])

    def test_billing_is_never_called(self):
        self.put()
        self.assertTrue(all("/api/billing" not in url for _, url in self.urls()))

    def test_notification_failure_does_not_undo_reschedule(self):
        self.routes[("POST", "/api/notifications/send")] = service_client.requests.ConnectionError()
        response = self.put()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["notification"], "FAILED")
        self.assertNotIn(("PUT", "/api/slots/4/release"), self.urls())

    def test_timeout_is_3_seconds(self):
        self.put()
        self.assertTrue(all(c.kwargs["timeout"] == 3 for c in self.http.call_args_list))

    # ---------- 400 ----------
    def test_validation_400_has_no_side_effects(self):
        for body in [{}, {"new_slot_id": "4"}, {"new_slot_id": 0}, {"new_slot_id": -1},
                     {"new_slot_id": True}, {"new_slot_id": 4.5}, []]:
            with self.subTest(body=body):
                response = self.put(body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json["error"]["code"], "VALIDATION_ERROR")
        self.http.assert_not_called()

    def test_not_json_400(self):
        response = self.client.put(PATH, data="x", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_same_slot_400(self):
        response = self.put({"new_slot_id": 2})
        self.assertEqual(response.status_code, 400)
        self.http.assert_not_called()

    def test_different_doctor_400_nothing_reserved(self):
        self.routes[("GET", "/api/slots/4")] = reply(200, dict(NEW_SLOT, doctor_id=2))
        response = self.put()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(self.urls(), [("GET", "/api/slots/4")])

    # ---------- 404 ----------
    def test_unknown_appointment_404(self):
        self.appointment = None
        response = self.put()
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"]["code"], "NOT_FOUND")
        self.http.assert_not_called()

    def test_unknown_new_slot_404(self):
        self.routes[("GET", "/api/slots/4")] = failure(404, "NOT_FOUND", "Slot 4 not found")
        response = self.put()
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"]["code"], "NOT_FOUND")

    # ---------- 409 ----------
    def test_only_confirmed_can_be_rescheduled(self):
        for status in ("CANCELLED", "COMPLETED"):
            with self.subTest(status=status):
                self.appointment = dict(APPOINTMENT, status=status)
                response = self.put()
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json["error"]["code"], "INVALID_STATUS")
        self.http.assert_not_called()

    def test_new_slot_already_booked_409_old_slot_untouched(self):
        self.routes[("PUT", "/api/slots/4/reserve")] = failure(409, "SLOT_NOT_AVAILABLE", "Slot 4 is already booked")
        response = self.put()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["error"]["code"], "SLOT_NOT_AVAILABLE")
        self.assertNotIn(("PUT", "/api/slots/2/release"), self.urls())
        self.assertFalse([s for s in self.sql if s[0].startswith("UPDATE")])

    # ---------- 503 + compensation ----------
    def test_doctor_service_down_503(self):
        self.routes[("GET", "/api/slots/4")] = service_client.requests.ConnectionError()
        response = self.put()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"]["code"], "SERVICE_UNAVAILABLE")

    def test_doctor_down_while_releasing_old_slot_gives_back_new_slot(self):
        self.routes[("PUT", "/api/slots/2/release")] = service_client.requests.Timeout()
        response = self.put()
        self.assertEqual(response.status_code, 503)
        self.assertIn(("PUT", "/api/slots/4/release"), self.urls())
        self.assertFalse([s for s in self.sql if s[0].startswith("UPDATE")])

    def test_old_slot_already_free_is_tolerated(self):
        self.routes[("PUT", "/api/slots/2/release")] = failure(409, "INVALID_STATUS")
        self.assertEqual(self.put().status_code, 200)

    def test_database_error_on_update_restores_both_slots(self):
        def boom(sql, params=None):
            if sql.startswith("UPDATE"):
                raise mysql.connector.Error("db down")
        self.cursor.execute.side_effect = boom
        response = self.put()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"]["code"], "SERVICE_UNAVAILABLE")
        urls = self.urls()
        self.assertIn(("PUT", "/api/slots/2/reserve"), urls)   # old slot re-reserved
        self.assertIn(("PUT", "/api/slots/4/release"), urls)   # new slot given back
        self.assertNotIn(("POST", "/api/notifications/send"), urls)

    def test_appointment_changed_meanwhile_409_releases_new_slot(self):
        self.moved_rows = 0
        response = self.put()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["error"]["code"], "INVALID_STATUS")
        self.assertIn(("PUT", "/api/slots/4/release"), self.urls())
        self.assertNotIn(("PUT", "/api/slots/2/reserve"), self.urls())

    def test_database_down_on_load_503(self):
        self.get_connection.side_effect = mysql.connector.Error("db down")
        response = self.put()
        self.assertEqual(response.status_code, 503)
        self.http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
