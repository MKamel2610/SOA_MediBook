from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import mysql.connector
import pytest
import requests

from app import app, calculate_amounts


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return self._body


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def mock_db():
    with patch("app.get_conn") as mock_connection:
        connection = MagicMock()
        cursor = MagicMock()

        mock_connection.return_value = connection
        connection.cursor.return_value = cursor

        yield cursor


def patient_body(plan="GOLD", visits=5):
    return {
        "patient_id": 3,
        "name": "Gold Patient",
        "email": "gold@example.com",
        "phone": "01098765432",
        "insurance_plan_code": plan,
        "completed_visits": visits,
    }


def doctor_body(fee=600.00):
    return {
        "doctor_id": 1,
        "name": "Dr. Mona Khaled",
        "specialty": "Cardiology",
        "consultation_fee": fee,
        "room": "A-101",
    }


def plan_row(code="GOLD", coverage="80.00", maximum="500.00"):
    return {
        "plan_code": code,
        "plan_name": "Gold Care",
        "coverage_percent": Decimal(coverage),
        "max_coverage": Decimal(maximum),
    }


def invoice_row(status="ISSUED"):
    return {
        "invoice_id": 9,
        "appointment_id": 15,
        "patient_id": 3,
        "consultation_fee": Decimal("600.00"),
        "loyalty_discount": Decimal("60.00"),
        "insurance_covered": Decimal("432.00"),
        "booking_fee": Decimal("31.00"),
        "total": Decimal("139.00"),
        "status": status,
        "created_at": datetime(2026, 12, 10, 12, 0, 0),
    }


def amounts(patient, doctor, plan):
    return {key: float(value) for key, value in calculate_amounts(patient, doctor, plan).items()}


# ---------- billing rules (team 11: booking fee 31, loyalty threshold 5) ----------

def test_gold_plan_with_loyalty_discount():
    result = amounts(
        {"completed_visits": 5},
        {"consultation_fee": 600.00},
        plan_row("GOLD", "80.00", "500.00"),
    )

    assert result == {
        "consultation_fee": 600.00,
        "loyalty_discount": 60.00,
        "insurance_covered": 432.00,
        "booking_fee": 31.00,
        "total": 139.00,
    }


def test_basic_plan_without_loyalty_discount():
    result = amounts(
        {"completed_visits": 0},
        {"consultation_fee": 350.00},
        plan_row("BASIC", "50.00", "200.00"),
    )

    assert result == {
        "consultation_fee": 350.00,
        "loyalty_discount": 0.00,
        "insurance_covered": 175.00,
        "booking_fee": 31.00,
        "total": 206.00,
    }


def test_no_insurance_still_pays_booking_fee():
    result = amounts(
        {"completed_visits": 10},
        {"consultation_fee": 250.00},
        None,
    )

    assert result == {
        "consultation_fee": 250.00,
        "loyalty_discount": 25.00,
        "insurance_covered": 0.00,
        "booking_fee": 31.00,
        "total": 256.00,
    }


def test_insurance_coverage_is_capped():
    result = amounts(
        {"completed_visits": 0},
        {"consultation_fee": 500.00},
        plan_row("STAFF", "100.00", "300.00"),
    )

    assert result["insurance_covered"] == 300.00
    assert result["total"] == 231.00


def test_loyalty_threshold_boundary():
    below = amounts(
        {"completed_visits": 4},
        {"consultation_fee": 600.00},
        None,
    )
    at_threshold = amounts(
        {"completed_visits": 5},
        {"consultation_fee": 600.00},
        None,
    )

    assert below["loyalty_discount"] == 0.00
    assert at_threshold["loyalty_discount"] == 60.00


# ---------- quote ----------

@patch("app.requests.get")
def test_quote_success(mock_get, client, mock_db):
    mock_get.side_effect = [
        FakeResponse(200, patient_body()),
        FakeResponse(200, doctor_body()),
    ]
    mock_db.fetchone.return_value = plan_row()

    response = client.post(
        "/api/billing/quote", json={"patient_id": 3, "doctor_id": 1}
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "patient_id": 3,
        "doctor_id": 1,
        "consultation_fee": 600.0,
        "loyalty_discount": 60.0,
        "insurance_plan": "GOLD",
        "insurance_covered": 432.0,
        "booking_fee": 31.0,
        "total": 139.0,
    }


@patch("app.requests.get")
def test_quote_without_insurance(mock_get, client):
    mock_get.side_effect = [
        FakeResponse(200, patient_body(plan=None, visits=0)),
        FakeResponse(200, doctor_body(250.00)),
    ]

    response = client.post(
        "/api/billing/quote", json={"patient_id": 3, "doctor_id": 5}
    )

    assert response.status_code == 200
    assert response.get_json()["insurance_plan"] is None
    assert response.get_json()["total"] == 281.0


def test_quote_rejects_invalid_ids(client):
    response = client.post(
        "/api/billing/quote", json={"patient_id": 0, "doctor_id": "1"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"


@patch("app.requests.get")
def test_quote_patient_not_found(mock_get, client):
    mock_get.return_value = FakeResponse(404, {})

    response = client.post(
        "/api/billing/quote", json={"patient_id": 999, "doctor_id": 1}
    )

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


@patch("app.requests.get")
def test_quote_service_unavailable(mock_get, client):
    mock_get.side_effect = requests.exceptions.ConnectionError()

    response = client.post(
        "/api/billing/quote", json={"patient_id": 3, "doctor_id": 1}
    )

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "SERVICE_UNAVAILABLE"


@patch("app.requests.get")
def test_quote_unknown_insurance_plan(mock_get, client, mock_db):
    mock_get.side_effect = [
        FakeResponse(200, patient_body()),
        FakeResponse(200, doctor_body()),
    ]
    mock_db.fetchone.return_value = None

    response = client.post(
        "/api/billing/quote", json={"patient_id": 3, "doctor_id": 1}
    )

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


# ---------- invoices ----------

@patch("app.requests.get")
def test_create_invoice_success(mock_get, client, mock_db):
    mock_get.side_effect = [
        FakeResponse(200, patient_body()),
        FakeResponse(200, doctor_body()),
    ]
    mock_db.fetchone.side_effect = [None, plan_row(), invoice_row()]
    mock_db.lastrowid = 9

    response = client.post(
        "/api/billing/invoices",
        json={"appointment_id": 15, "patient_id": 3, "doctor_id": 1},
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "invoice_id": 9,
        "appointment_id": 15,
        "patient_id": 3,
        "consultation_fee": 600.0,
        "loyalty_discount": 60.0,
        "insurance_covered": 432.0,
        "booking_fee": 31.0,
        "total": 139.0,
        "status": "ISSUED",
        "created_at": "2026-12-10 12:00:00",
    }

    insert_sql = mock_db.execute.call_args_list[-2][0][0]
    assert "INSERT INTO invoices" in insert_sql


@patch("app.requests.get")
def test_create_invoice_duplicate(mock_get, client, mock_db):
    mock_get.side_effect = [
        FakeResponse(200, patient_body()),
        FakeResponse(200, doctor_body()),
    ]
    mock_db.fetchone.return_value = {"invoice_id": 9}

    response = client.post(
        "/api/billing/invoices",
        json={"appointment_id": 15, "patient_id": 3, "doctor_id": 1},
    )

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "INVOICE_EXISTS"


def test_create_invoice_rejects_missing_body(client):
    response = client.post("/api/billing/invoices", json={})

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_invoice_success(client, mock_db):
    mock_db.fetchone.return_value = invoice_row()

    response = client.get("/api/billing/invoices/15")

    assert response.status_code == 200
    assert response.get_json()["appointment_id"] == 15
    assert response.get_json()["total"] == 139.0


def test_get_invoice_not_found(client, mock_db):
    mock_db.fetchone.return_value = None

    response = client.get("/api/billing/invoices/999")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_cancel_invoice_success(client, mock_db):
    mock_db.rowcount = 1
    mock_db.fetchone.return_value = invoice_row("CANCELLED")

    response = client.put("/api/billing/invoices/15/cancel")

    assert response.status_code == 200
    assert response.get_json()["status"] == "CANCELLED"


def test_cancel_invoice_not_found(client, mock_db):
    mock_db.rowcount = 0
    mock_db.fetchone.return_value = None

    response = client.put("/api/billing/invoices/999/cancel")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_cancel_invoice_already_cancelled(client, mock_db):
    mock_db.rowcount = 0
    mock_db.fetchone.return_value = {"invoice_id": 9, "status": "CANCELLED"}

    response = client.put("/api/billing/invoices/15/cancel")

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "INVALID_STATUS"


def test_database_down_returns_503(client):
    with patch("app.get_conn", side_effect=mysql.connector.Error("down")):
        response = client.get("/api/billing/invoices/15")

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "SERVICE_UNAVAILABLE"


# ---------- plans and health ----------

def test_get_plan(client, mock_db):
    mock_db.fetchone.return_value = plan_row()

    response = client.get("/api/billing/plans/GOLD")

    assert response.status_code == 200
    assert response.get_json()["max_coverage"] == 500.0


def test_get_missing_plan(client, mock_db):
    mock_db.fetchone.return_value = None

    response = client.get("/api/billing/plans/PLATINUM")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"service": "billing", "status": "UP"}
