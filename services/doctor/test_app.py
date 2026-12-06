import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def mock_db():
    with patch("app.get_db_connection") as mock_connection:
        connection = MagicMock()
        cursor = MagicMock()

        mock_connection.return_value = connection
        connection.cursor.return_value = cursor

        yield cursor


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200


def test_get_all_doctors(client, mock_db):
    mock_db.fetchall.return_value = [
    {
        "doctor_id": 1,
        "name": "Ahmed",
        "specialty": "ENT",
        "consultation_fee": 200
    },
    {
        "doctor_id": 2,
        "name": "Mona",
        "specialty": "Cardiology",
        "consultation_fee": 300
    }
]

    response = client.get("/api/doctors")

    assert response.status_code == 200
    assert len(response.json) == 2


def test_filter_doctors_by_specialty(client, mock_db):
    mock_db.fetchall.return_value = [
    {
        "doctor_id": 1,
        "name": "Ahmed",
        "specialty": "ENT",
        "consultation_fee": 200
    }
]

    response = client.get("/api/doctors?specialty=ENT")

    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["specialty"] == "ENT"


def test_get_existing_doctor(client, mock_db):
    mock_db.fetchone.return_value = {
    "doctor_id": 1,
    "name": "Ahmed",
    "specialty": "ENT",
    "consultation_fee": 200
}

    response = client.get("/api/doctors/1")

    assert response.status_code == 200


def test_get_missing_doctor(client, mock_db):
    mock_db.fetchone.return_value = None

    response = client.get("/api/doctors/99999")

    assert response.status_code == 404


def test_get_doctor_slots(client, mock_db):
    mock_db.fetchone.return_value = (1, "Ahmed", "ENT")
    mock_db.fetchall.return_value = []

    response = client.get("/api/doctors/1/slots")

    assert response.status_code == 200


def test_get_slots_for_date(client, mock_db):
    mock_db.fetchone.return_value = (1, "Ahmed", "ENT")
    mock_db.fetchall.return_value = []

    response = client.get(
        "/api/doctors/1/slots?date=2026-12-27"
    )

    assert response.status_code == 200


def test_get_missing_doctor_slots(client, mock_db):
    mock_db.fetchone.return_value = None

    response = client.get("/api/doctors/99999/slots")

    assert response.status_code == 404


def test_get_existing_slot(client, mock_db):
    mock_db.fetchone.return_value = {
    "slot_id": 1,
    "doctor_id": 1,
    "slot_date": date(2026, 12, 27),
    "start_time": timedelta(hours=10),
    "status": "AVAILABLE"
}

    response = client.get("/api/slots/1")

    assert response.status_code == 200


def test_get_missing_slot(client, mock_db):
    mock_db.fetchone.return_value = None

    response = client.get("/api/slots/99999")

    assert response.status_code == 404


def test_reserve_available_slot(client, mock_db):
    mock_db.rowcount = 1

    response = client.put("/api/slots/1/reserve")

    assert response.status_code == 200


def test_reserve_unavailable_slot(client, mock_db):
    mock_db.rowcount = 0
    mock_db.fetchone.return_value = (1, 1, "BOOKED")

    response = client.put("/api/slots/1/reserve")

    assert response.status_code == 409


def test_release_booked_slot(client, mock_db):
    mock_db.rowcount = 1

    response = client.put("/api/slots/1/release")

    assert response.status_code == 200


def test_release_available_slot(client, mock_db):
    mock_db.rowcount = 0
    mock_db.fetchone.return_value = (1, 1, "AVAILABLE")

    response = client.put("/api/slots/1/release")

    assert response.status_code == 409
