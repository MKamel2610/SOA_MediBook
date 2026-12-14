"""
Tests for MediBook Appointment Service - Phase 2 (Member 3):
    * service_client.call_service / ServiceError   (Part A, offline, mocked)
    * queries.py read endpoints + /health          (Part B, live service on :5001)

Run from the repository root:
    python services/appointment/test_queries_and_client.py
or:
    python -m pytest services/appointment/test_queries_and_client.py -v

Part A needs nothing running (requests.request is mocked).

Part B needs:
    1. The Appointment Service running on http://localhost:5001
       (override with env var APPOINTMENT_URL).
    2. MySQL reachable using the same settings as the service, because the test
       seeds its own temporary rows through the service's own `db.get_connection()`
       and deletes them afterwards. No other service and no booking flow is needed.

Optional env vars for seeding (adjust if your schema differs):
    APPOINTMENT_URL      default http://localhost:5001
    TEST_PATIENT_ID      default 900001   (must have no other appointments)
    TEST_DOCTOR_ID       default 1
    TEST_STATUS          default BOOKED   (any value valid for appointments.status)
    TEST_SLOT_ID_BASE    default 900001   (3 consecutive slot ids are used)

If seeding fails (e.g. a foreign key or a different status enum), the tests that
need seeded data are SKIPPED with the reason printed, instead of failing misleadingly.
"""

import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import requests

# Make sibling modules (service_client, config, db) importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import service_client  # noqa: E402
from service_client import ServiceError, call_service  # noqa: E402


# --------------------------------------------------------------------------- #
# Part A - unit tests for service_client.call_service (offline)
# --------------------------------------------------------------------------- #

SERVICE_KEY = "unit_test_service"
SERVICE_URL = "http://unit-test-service.invalid"


def make_response(status_code, json_body=None, json_error=None):
    """Build a fake `requests.Response`."""
    response = MagicMock()
    response.status_code = status_code
    if json_error is not None:
        response.json.side_effect = json_error
    else:
        response.json.return_value = json_body
    return response


class CallServiceTests(unittest.TestCase):
    def setUp(self):
        # Register a fake service so the test does not depend on real config values.
        patcher = patch.dict(config.SERVICE_URLS, {SERVICE_KEY: SERVICE_URL})
        patcher.start()
        self.addCleanup(patcher.stop)

    # 1. success with fields -------------------------------------------------
    @patch("service_client.requests.request")
    def test_01_success_with_fields_returns_exact_dict(self, mock_request):
        """A1: 200 with fields -> returns exactly {field: value}"""
        mock_request.return_value = make_response(
            200, {"doctor_id": 7, "name": "Dr. Who", "extra": "ignored"}
        )
        result = call_service(SERVICE_KEY, "/api/doctors/7", fields=("doctor_id", "name"))
        self.assertEqual(result, {"doctor_id": 7, "name": "Dr. Who"})

    @patch("service_client.requests.request")
    def test_01b_success_with_fields_missing_key_is_503(self, mock_request):
        """A1b: 200 but a requested field is absent -> 503 SERVICE_UNAVAILABLE"""
        mock_request.return_value = make_response(200, {"doctor_id": 7})
        with self.assertRaises(ServiceError) as ctx:
            call_service(SERVICE_KEY, "/x", fields=("doctor_id", "name"))
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    # 2. success with empty fields -------------------------------------------
    @patch("service_client.requests.request")
    def test_02_success_empty_fields_200_returns_none(self, mock_request):
        """A2: 200 with empty fields -> None"""
        mock_request.return_value = make_response(200, {"anything": 1})
        self.assertIsNone(call_service(SERVICE_KEY, "/x", method="PUT", success=200))

    @patch("service_client.requests.request")
    def test_02b_success_empty_fields_201_returns_none(self, mock_request):
        """A2b: 201 (success=201) with empty fields -> None, body never parsed"""
        response = make_response(201, json_error=ValueError("no body"))
        mock_request.return_value = response
        self.assertIsNone(
            call_service(SERVICE_KEY, "/x", method="POST", payload={"a": 1}, success=201)
        )
        response.json.assert_not_called()

    # 3. expected downstream error -------------------------------------------
    @patch("service_client.requests.request")
    def test_03_expected_error_is_reraised_with_code_message_status(self, mock_request):
        """A3: 404 / 409 listed in errors -> ServiceError keeps code, message, status"""
        cases = [
            (404, "NOT_FOUND", "Patient not found"),
            (409, "CONFLICT", "Slot already booked"),
        ]
        for status, code, message in cases:
            with self.subTest(status=status):
                mock_request.return_value = make_response(
                    status, {"error": {"code": code, "message": message}}
                )
                with self.assertRaises(ServiceError) as ctx:
                    call_service(SERVICE_KEY, "/x", errors=(404, 409), fields=("id",))
                self.assertEqual(ctx.exception.code, code)
                self.assertEqual(str(ctx.exception), message)
                self.assertEqual(ctx.exception.status, status)

    @patch("service_client.requests.request")
    def test_03b_expected_error_with_malformed_body_is_503(self, mock_request):
        """A3b: status is in errors but the error body is malformed -> 503"""
        bodies = [{"oops": True}, {"error": {"code": "NOT_FOUND"}}, ["not", "a", "dict"]]
        for body in bodies:
            with self.subTest(body=body):
                mock_request.return_value = make_response(404, body)
                with self.assertRaises(ServiceError) as ctx:
                    call_service(SERVICE_KEY, "/x", errors=(404,))
                self.assertEqual(ctx.exception.status, 503)
                self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    # 4. network failure / timeout -------------------------------------------
    @patch("service_client.requests.request")
    def test_04_network_failures_become_503(self, mock_request):
        """A4: Timeout / ConnectionError -> 503 SERVICE_UNAVAILABLE"""
        for exc in (
            requests.exceptions.Timeout("timed out"),
            requests.exceptions.ConnectionError("refused"),
        ):
            with self.subTest(exc=type(exc).__name__):
                mock_request.side_effect = exc
                with self.assertRaises(ServiceError) as ctx:
                    call_service(SERVICE_KEY, "/x", fields=("id",))
                self.assertEqual(ctx.exception.status, 503)
                self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    # 5. unexpected status / malformed JSON -----------------------------------
    @patch("service_client.requests.request")
    def test_05_unexpected_status_is_503(self, mock_request):
        """A5: 500 not listed in errors -> 503 SERVICE_UNAVAILABLE"""
        mock_request.return_value = make_response(
            500, {"error": {"code": "INTERNAL_ERROR", "message": "boom"}}
        )
        with self.assertRaises(ServiceError) as ctx:
            call_service(SERVICE_KEY, "/x", errors=(404, 409), fields=("id",))
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    @patch("service_client.requests.request")
    def test_05b_malformed_json_on_success_is_503(self, mock_request):
        """A5b: 200 with non-JSON body while fields are requested -> 503"""
        mock_request.return_value = make_response(200, json_error=ValueError("bad json"))
        with self.assertRaises(ServiceError) as ctx:
            call_service(SERVICE_KEY, "/x", fields=("id",))
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    @patch("service_client.requests.request")
    def test_05c_non_object_json_on_success_is_503(self, mock_request):
        """A5c: 200 with a JSON array instead of an object -> 503"""
        mock_request.return_value = make_response(200, [1, 2, 3])
        with self.assertRaises(ServiceError) as ctx:
            call_service(SERVICE_KEY, "/x", fields=("id",))
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    @patch("service_client.requests.request")
    def test_05d_malformed_json_on_expected_error_is_503(self, mock_request):
        """A5d: 404 listed in errors but body is not JSON -> 503"""
        mock_request.return_value = make_response(404, json_error=ValueError("bad json"))
        with self.assertRaises(ServiceError) as ctx:
            call_service(SERVICE_KEY, "/x", errors=(404,))
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "SERVICE_UNAVAILABLE")

    # 6. timeout enforcement ---------------------------------------------------
    @patch("service_client.requests.request")
    def test_06_timeout_3_is_passed_to_requests(self, mock_request):
        """A6: requests.request is called with timeout=3 (plus correct method/url/json)"""
        mock_request.return_value = make_response(200, {"id": 1})
        call_service(
            SERVICE_KEY, "/api/things", method="POST", payload={"k": "v"}, fields=("id",)
        )
        mock_request.assert_called_once()
        args, kwargs = mock_request.call_args
        self.assertEqual(kwargs.get("timeout"), 3)
        self.assertEqual(service_client.REQUEST_TIMEOUT, 3)
        self.assertEqual(args, ("POST", SERVICE_URL + "/api/things"))
        self.assertEqual(kwargs.get("json"), {"k": "v"})


# --------------------------------------------------------------------------- #
# Part B - integration tests against the live Appointment Service
# --------------------------------------------------------------------------- #

BASE_URL = os.environ.get("APPOINTMENT_URL", "http://localhost:5001").rstrip("/")
TEST_PATIENT_ID = int(os.environ.get("TEST_PATIENT_ID", "900001"))
TEST_DOCTOR_ID = int(os.environ.get("TEST_DOCTOR_ID", "1"))
TEST_STATUS = os.environ.get("TEST_STATUS", "CONFIRMED")
TEST_SLOT_ID_BASE = int(os.environ.get("TEST_SLOT_ID_BASE", "900001"))
EXPECTED_FIELDS = {
    "appointment_id", "patient_id", "doctor_id", "slot_id",
    "reason", "status", "created_at", "updated_at",
}
NO_SUCH_ID = 999999


def get(path, **kwargs):
    return requests.get(BASE_URL + path, timeout=5, **kwargs)


def assert_error(test, response, status, code):
    test.assertEqual(response.status_code, status, response.text)
    body = response.json()
    test.assertIn("error", body)
    test.assertEqual(body["error"]["code"], code)
    test.assertIsInstance(body["error"]["message"], str)
    test.assertTrue(body["error"]["message"])


class LiveQueryTests(unittest.TestCase):
    """Seeds 3 temporary appointments for TEST_PATIENT_ID and removes them at the end.

    Seeded rows (oldest -> newest):
        row_a : created_at = T
        row_b : created_at = T + 1h
        row_c : created_at = T + 1h   (same timestamp as row_b, inserted later => higher id)
    Expected newest-first order: row_c, row_b, row_a  (tie broken by appointment_id DESC).
    """

    service_up = False
    seeded_ids = []
    seed_error = None

    @classmethod
    def setUpClass(cls):
        try:
            requests.get(BASE_URL + "/health", timeout=3)
            cls.service_up = True
        except requests.RequestException as error:
            cls.service_up = False
            cls.seed_error = f"Appointment Service not reachable at {BASE_URL}: {error}"
            return
        cls._seed()

    @classmethod
    def _seed(cls):
        connection = None
        try:
            from db import get_connection  # the service's own DB helper

            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute("DELETE FROM appointments WHERE patient_id = %s", (TEST_PATIENT_ID,))
            base = datetime(2026, 1, 1, 10, 0, 0)
            times = [base, base + timedelta(hours=1), base + timedelta(hours=1)]
            for offset, created_at in enumerate(times):
                cursor.execute(
                    "INSERT INTO appointments "
                    "(patient_id, doctor_id, slot_id, reason, status, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        TEST_PATIENT_ID,
                        TEST_DOCTOR_ID,
                        TEST_SLOT_ID_BASE + offset,
                        f"member3 test row {offset}",
                        TEST_STATUS,
                        created_at,
                    ),
                )
                cls.seeded_ids.append(cursor.lastrowid)
            connection.commit()
        except Exception as error:  # noqa: BLE001 - report any seeding problem
            cls.seeded_ids = []
            cls.seed_error = (
                f"Could not seed test rows ({type(error).__name__}: {error}). "
                "Check TEST_STATUS / TEST_DOCTOR_ID / TEST_SLOT_ID_BASE or DB settings."
            )
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:  # noqa: BLE001
                    pass

    @classmethod
    def tearDownClass(cls):
        if not cls.seeded_ids:
            return
        connection = None
        try:
            from db import get_connection

            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute("DELETE FROM appointments WHERE patient_id = %s", (TEST_PATIENT_ID,))
            connection.commit()
        except Exception as error:  # noqa: BLE001
            print(f"[cleanup warning] could not delete test rows: {error}")
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:  # noqa: BLE001
                    pass

    def require_service(self):
        if not self.service_up:
            self.skipTest(self.seed_error)

    def require_seed(self):
        self.require_service()
        if not self.seeded_ids:
            self.skipTest(self.seed_error)

    # B1 ------------------------------------------------------------------------
    def test_b1_health(self):
        """B1: GET /health -> 200 {"service": "appointment", "status": "UP"}"""
        self.require_service()
        response = get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"service": "appointment", "status": "UP"})

    # B2 ------------------------------------------------------------------------
    def test_b2_get_appointment_by_id(self):
        """B2: GET /api/appointments/<id> -> 200 with all 8 fields and valid JSON types"""
        self.require_seed()
        target_id = self.seeded_ids[0]
        response = get(f"/api/appointments/{target_id}")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(set(body.keys()), EXPECTED_FIELDS)
        self.assertEqual(body["appointment_id"], target_id)
        self.assertEqual(body["patient_id"], TEST_PATIENT_ID)
        self.assertEqual(body["doctor_id"], TEST_DOCTOR_ID)
        self.assertEqual(body["slot_id"], TEST_SLOT_ID_BASE)
        for key in ("appointment_id", "patient_id", "doctor_id", "slot_id"):
            self.assertIsInstance(body[key], int, key)
            self.assertNotIsInstance(body[key], bool, key)
        self.assertEqual(body["reason"], "member3 test row 0")
        self.assertEqual(body["status"], TEST_STATUS)
        self.assertIsInstance(body["created_at"], str)
        datetime.fromisoformat(body["created_at"])  # must be ISO-8601
        self.assertEqual(body["created_at"], datetime(2026, 1, 1, 10, 0, 0).isoformat())
        self.assertTrue(body["updated_at"] is None or isinstance(body["updated_at"], str))
        if body["updated_at"] is not None:
            datetime.fromisoformat(body["updated_at"])

    # B3 ------------------------------------------------------------------------
    def test_b3_get_appointment_not_found(self):
        """B3: GET /api/appointments/999999 -> 404 NOT_FOUND"""
        self.require_service()
        assert_error(self, get(f"/api/appointments/{NO_SUCH_ID}"), 404, "NOT_FOUND")

    # B4 ------------------------------------------------------------------------
    def test_b4_list_newest_first(self):
        """B4: GET /api/appointments?patient_id=<id> -> 200 array, created_at DESC, id DESC"""
        self.require_seed()
        response = get("/api/appointments", params={"patient_id": TEST_PATIENT_ID})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertIsInstance(body, list)
        self.assertEqual(len(body), 3)
        for item in body:
            self.assertEqual(set(item.keys()), EXPECTED_FIELDS)
            self.assertEqual(item["patient_id"], TEST_PATIENT_ID)
        row_a, row_b, row_c = self.seeded_ids
        self.assertEqual(
            [item["appointment_id"] for item in body],
            [row_c, row_b, row_a],
            "expected newest first, ties broken by appointment_id DESC",
        )
        stamps = [datetime.fromisoformat(item["created_at"]) for item in body]
        self.assertEqual(stamps, sorted(stamps, reverse=True))

    # B5 ------------------------------------------------------------------------
    def test_b5_list_empty_for_unknown_patient(self):
        """B5: GET /api/appointments?patient_id=999999 -> 200 []"""
        self.require_service()
        response = get("/api/appointments", params={"patient_id": NO_SUCH_ID})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), [])

    # B6 ------------------------------------------------------------------------
    def test_b6_missing_patient_id(self):
        """B6: GET /api/appointments (no patient_id) -> 400 VALIDATION_ERROR"""
        self.require_service()
        assert_error(self, get("/api/appointments"), 400, "VALIDATION_ERROR")

    # B7 ------------------------------------------------------------------------
    def test_b7_invalid_patient_id(self):
        """B7: patient_id = abc / 0 / -5 (and a few extras) -> 400 VALIDATION_ERROR"""
        self.require_service()
        for bad in ("abc", "0", "-5", "", "1.5", "1e3", " "):
            with self.subTest(patient_id=bad):
                assert_error(
                    self,
                    get("/api/appointments", params={"patient_id": bad}),
                    400,
                    "VALIDATION_ERROR",
                )


# --------------------------------------------------------------------------- #
# Runner with explicit PASS / FAIL output
# --------------------------------------------------------------------------- #

class PassFailResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        self.stream.writeln(f"[PASS]  {self.getDescription(test)}")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.stream.writeln(f"[FAIL]  {self.getDescription(test)}")

    def addError(self, test, err):
        super().addError(test, err)
        self.stream.writeln(f"[ERROR] {self.getDescription(test)}")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.stream.writeln(f"[SKIP]  {self.getDescription(test)} -> {reason}")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.stream.writeln(f"[FAIL]  {self.getDescription(subtest)}")


def main():
    suite = unittest.TestSuite()
    loader = unittest.defaultTestLoader
    suite.addTests(loader.loadTestsFromTestCase(CallServiceTests))
    suite.addTests(loader.loadTestsFromTestCase(LiveQueryTests))
    runner = unittest.TextTestRunner(
        verbosity=0, resultclass=PassFailResult, descriptions=True, stream=sys.stdout
    )
    result = runner.run(suite)
    print()
    print("OVERALL:", "PASS" if result.wasSuccessful() else "FAIL")
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
