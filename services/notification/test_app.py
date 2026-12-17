"""Tests for the Notification Service (all 4 types, 2 log rows, console, 400/404/503)."""
from unittest.mock import MagicMock, patch

import pytest

import app as notification_app
from service_client import ServiceError

APPOINTMENT = {"appointment_id": 15, "patient_id": 3, "doctor_id": 1, "slot_id": 2, "status": "CONFIRMED"}
PATIENT = {"patient_id": 3, "name": "Sara", "email": "sara@example.com", "phone": "01098765432"}
DOCTOR = {"doctor_id": 1, "name": "Dr. Mona Khaled", "room": "A-101"}
SLOT = {"slot_id": 2, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:30"}
INVOICE = {"invoice_id": 1, "appointment_id": 15, "total": 135.0}


@pytest.fixture
def client():
    notification_app.app.config["TESTING"] = True
    with notification_app.app.test_client() as c:
        yield c


class Upstream:
    """Fake call_service: maps a service path to (status, body) or an exception."""

    def __init__(self, **overrides):
        self.routes = {
            "/api/appointments/15": (200, APPOINTMENT),
            "/api/patients/3": (200, PATIENT),
            "/api/doctors/1": (200, DOCTOR),
            "/api/slots/2": (200, SLOT),
            "/api/billing/invoices/15": (200, INVOICE),
        }
        self.routes.update(overrides)
        self.calls = []

    def __call__(self, service, path, **kwargs):
        self.calls.append((service, path))
        result = self.routes.get(path, (404, {"error": {"code": "NOT_FOUND", "message": "x"}}))
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture
def db():
    with patch.object(notification_app.mysql.connector, "connect") as connect:
        conn = connect.return_value
        yield conn, conn.cursor.return_value


def send(client, upstream, ntype="CONFIRMED", appointment_id=15):
    with patch.object(notification_app, "call_service", upstream):
        return client.post("/api/notifications/send", json={"appointment_id": appointment_id, "type": ntype})


def logged_rows(cursor):
    return [c.args[1] for c in cursor.execute.call_args_list]


@pytest.mark.parametrize("ntype, subject, sms_part", [
    ("CONFIRMED", "Appointment #15 confirmed", "confirmed 2026-12-27 10:30. Pay 135.00 EGP."),
    ("CANCELLED", "Appointment #15 cancelled", "cancelled (2026-12-27 10:30)"),
    ("COMPLETED", "Appointment #15 completed", "completed. Thank you."),
    ("RESCHEDULED", "Appointment #15 rescheduled", "rescheduled to 2026-12-27 10:30"),
])
def test_each_type_logs_two_rows_and_prints_email_and_sms(client, db, capsys, ntype, subject, sms_part):
    conn, cursor = db
    upstream = Upstream()
    response = send(client, upstream, ntype)

    assert response.status_code == 201
    assert response.json == {"logged": 2}

    rows = logged_rows(cursor)
    assert len(rows) == 2
    assert [r[2] for r in rows] == ["EMAIL", "SMS"]
    assert all(r[0] == 15 and r[1] == 3 and r[3] == ntype for r in rows)
    assert subject in rows[0][4] and "[MediBook-11]" in rows[0][4]
    assert sms_part in rows[1][4]
    conn.commit.assert_called_once_with()  # both rows in one commit

    out = capsys.readouterr().out
    assert "EMAIL TO: sara@example.com" in out
    assert f"[MediBook-11] {subject}" in out
    assert "SMS TO: 01098765432 | MediBook-11:" in out

    # Billing is only called for CONFIRMED
    assert (("billing", "/api/billing/invoices/15") in upstream.calls) == (ntype == "CONFIRMED")
    assert {c[0] for c in upstream.calls} >= {"appointment", "patient", "doctor"}


def test_confirmed_email_matches_the_spec_text(client, db, capsys):
    send(client, Upstream(), "CONFIRMED")
    out = capsys.readouterr().out
    assert ("Dear Sara, your appointment with Dr. Mona Khaled is on 2026-12-27 at 10:30, "
            "room A-101. Amount due: 135.00 EGP.") in out


def test_rescheduled_message_uses_the_new_slot(client, db, capsys):
    new_slot = dict(SLOT, slot_id=4, slot_date="2026-12-28", start_time="11:30")
    upstream = Upstream(**{"/api/appointments/15": (200, dict(APPOINTMENT, slot_id=4)),
                           "/api/slots/4": (200, new_slot)})
    assert send(client, upstream, "RESCHEDULED").status_code == 201
    out = capsys.readouterr().out
    assert "moved to 2026-12-28 at 11:30, room A-101" in out


@pytest.mark.parametrize("body", [
    {"type": "CONFIRMED"},
    {"appointment_id": 0, "type": "CONFIRMED"},
    {"appointment_id": "15", "type": "CONFIRMED"},
    {"appointment_id": True, "type": "CONFIRMED"},
    {"appointment_id": 15},
    {"appointment_id": 15, "type": "BOGUS"},
    [],
])
def test_validation_errors_400(client, db, body):
    with patch.object(notification_app, "call_service", Upstream()):
        response = client.post("/api/notifications/send", json=body)
    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"
    db[1].execute.assert_not_called()


def test_invalid_json_400(client, db):
    response = client.post("/api/notifications/send", data="not json", content_type="application/json")
    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("missing", ["/api/appointments/15", "/api/patients/3", "/api/doctors/1", "/api/slots/2"])
def test_unknown_upstream_record_404(client, db, missing):
    response = send(client, Upstream(**{missing: (404, {"error": {"code": "NOT_FOUND", "message": "x"}})}))
    assert response.status_code == 404
    assert response.json["error"]["code"] == "NOT_FOUND"
    db[1].execute.assert_not_called()


def test_missing_invoice_404_only_matters_for_confirmed(client, db):
    gone = {"/api/billing/invoices/15": (404, {"error": {"code": "NOT_FOUND", "message": "x"}})}
    assert send(client, Upstream(**gone), "CONFIRMED").status_code == 404
    assert send(client, Upstream(**gone), "CANCELLED").status_code == 201


@pytest.mark.parametrize("service, path", [
    ("appointment", "/api/appointments/15"),
    ("patient", "/api/patients/3"),
    ("doctor", "/api/doctors/1"),
    ("doctor", "/api/slots/2"),
    ("billing", "/api/billing/invoices/15"),
])
def test_upstream_down_503_and_nothing_logged(client, db, capsys, service, path):
    response = send(client, Upstream(**{path: ServiceError(service)}))
    assert response.status_code == 503
    assert response.json["error"]["code"] == "SERVICE_UNAVAILABLE"
    db[1].execute.assert_not_called()
    assert "EMAIL TO" not in capsys.readouterr().out


@pytest.mark.parametrize("path, bad", [
    ("/api/patients/3", {"patient_id": 3}),                 # no name/email/phone
    ("/api/slots/2", {"slot_id": 2}),                       # no date/time
    ("/api/billing/invoices/15", {"total": "abc"}),         # total not a number
    ("/api/appointments/15", [1, 2]),                       # not an object
])
def test_malformed_upstream_reply_is_503_not_500(client, db, path, bad):
    response = send(client, Upstream(**{path: (200, bad)}))
    assert response.status_code == 503
    assert response.json["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_upstream_rejecting_request_is_503(client, db):
    response = send(client, Upstream(**{"/api/patients/3": (400, {"error": {}})}))
    assert response.status_code == 503


def test_database_down_503_and_no_console_output(client, capsys):
    with patch.object(notification_app.mysql.connector, "connect",
                      side_effect=notification_app.Error("db down")):
        response = send(client, Upstream())
    assert response.status_code == 503
    assert response.json["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "EMAIL TO" not in capsys.readouterr().out


def test_failure_between_the_two_inserts_commits_nothing(client, db):
    conn, cursor = db
    cursor.execute.side_effect = [None, notification_app.Error("lost connection")]
    response = send(client, Upstream())
    assert response.status_code == 503
    conn.commit.assert_not_called()


def test_list_notifications(client, db):
    conn, cursor = db
    from datetime import datetime
    cursor.fetchall.return_value = [{"notification_id": 2, "appointment_id": 15, "patient_id": 3,
                                     "channel": "SMS", "type": "CONFIRMED", "message": "m",
                                     "sent_at": datetime(2026, 12, 16, 9, 30, 0)}]
    response = client.get("/api/notifications?patient_id=3")
    assert response.status_code == 200
    assert response.json[0]["sent_at"] == "2026-12-16 09:30:00"
    assert cursor.execute.call_args.args[1] == (3,)


@pytest.mark.parametrize("query", ["", "?patient_id=abc", "?patient_id=0", "?patient_id=-1"])
def test_list_notifications_400(client, db, query):
    response = client.get("/api/notifications" + query)
    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"


def test_health(client):
    assert client.get("/health").json == {"service": "notification", "status": "UP"}


def test_unknown_route_and_wrong_method_are_json(client):
    assert client.get("/nope").json["error"]["code"] == "NOT_FOUND"
    assert client.post("/api/notifications").status_code == 405
