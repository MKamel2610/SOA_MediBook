"""Live integration tests for Phase 3, Member 3. These call the real running services.

Normal run (MySQL + services on 5001, 5002 and 5004 all up):
    pip install requests
    python test_phase3_member3.py

503 runs (stop the dependency first, then set the flag):
    RUN_503_PATIENT=1  -> Appointment Service (5001) stopped
    RUN_503_DOCTOR=1   -> Doctor & Schedule Service (5002) stopped

PowerShell:  $env:RUN_503_DOCTOR="1"; python test_phase3_member3.py; Remove-Item Env:RUN_503_DOCTOR
bash:        RUN_503_DOCTOR=1 python test_phase3_member3.py
"""

import os
import sys

import requests

PATIENT_URL = os.getenv("PATIENT_URL", "http://127.0.0.1:5004").rstrip("/")
APPOINTMENT_URL = os.getenv("APPOINTMENT_URL", "http://127.0.0.1:5001").rstrip("/")
PATIENT_ID = int(os.getenv("TEST_PATIENT_ID", "1"))
DOCTOR_ID = int(os.getenv("TEST_DOCTOR_ID", "1"))
DATE = os.getenv("TEST_DATE", "2026-12-20")
RUN_503_PATIENT = os.getenv("RUN_503_PATIENT") == "1"
RUN_503_DOCTOR = os.getenv("RUN_503_DOCTOR") == "1"
TIMEOUT = 5

PATIENT_FIELDS = {"patient_id", "name", "email", "phone", "insurance_plan_code", "completed_visits"}
APPOINTMENT_FIELDS = {
    "appointment_id", "patient_id", "doctor_id", "slot_id",
    "reason", "status", "created_at", "updated_at",
}


class Skip(Exception):
    pass


def check(condition, message):
    # not "assert", which is switched off by python -O
    if not condition:
        raise AssertionError(message)


def get_json(url, expected_status, params=None):
    response = requests.get(url, params=params, timeout=TIMEOUT)
    check(response.status_code == expected_status,
          f"expected {expected_status}, got {response.status_code}: {response.text[:200]}")
    try:
        return response.json()
    except ValueError:
        raise AssertionError(f"response is not JSON: {response.text[:200]}")


def check_error(url, status, code, params=None):
    body = get_json(url, status, params)
    error = body.get("error") if isinstance(body, dict) else None
    check(isinstance(error, dict), f"missing 'error' object: {body}")
    check(error.get("code") == code, f"expected code {code}, got {error.get('code')}")
    check(error.get("message"), "error.message is empty")


def patient_url(patient_id):
    return f"{PATIENT_URL}/api/patients/{patient_id}/appointments"


DASHBOARD_URL = f"{APPOINTMENT_URL}/api/appointments"


# ---------- tests ----------

def test_patient_200():
    body = get_json(patient_url(PATIENT_ID), 200)
    check(set(body) == {"patient", "appointments"}, f"unexpected top-level keys: {sorted(body)}")
    patient = body["patient"]
    check("password_hash" not in patient, "password_hash is exposed")
    check(set(patient) == PATIENT_FIELDS, f"unexpected patient fields: {sorted(patient)}")
    check(patient["patient_id"] == PATIENT_ID, "wrong patient returned")
    check(isinstance(body["appointments"], list), "appointments is not a list")
    for item in body["appointments"]:
        check(APPOINTMENT_FIELDS <= set(item), f"appointment is missing fields: {item}")
        check(item["patient_id"] == PATIENT_ID, f"another patient's appointment: {item}")


def test_patient_404():
    check_error(patient_url(999999), 404, "NOT_FOUND")


def fetch_dashboard():
    body = get_json(DASHBOARD_URL, 200, {"doctor_id": DOCTOR_ID, "date": DATE})
    check(isinstance(body, list), f"expected a JSON array, got: {body}")
    return body


def test_dashboard_200():
    fetch_dashboard()


def test_dashboard_items():
    items = fetch_dashboard()
    if not items:
        raise Skip(f"doctor {DOCTOR_ID} has no appointments on {DATE}, so item fields and "
                   "the date filter were NOT verified")
    for item in items:
        missing = (APPOINTMENT_FIELDS | {"slot_date", "start_time"}) - set(item)
        check(not missing, f"missing fields {sorted(missing)}: {item}")
        check(item["doctor_id"] == DOCTOR_ID, f"wrong doctor: {item}")
        check(item["slot_date"] == DATE, f"wrong slot_date: {item['slot_date']}")
        check(item["start_time"], f"empty start_time: {item}")


def bad_request(params):
    return lambda: check_error(DASHBOARD_URL, 400, "VALIDATION_ERROR", params)


def test_patient_503():
    check_error(patient_url(PATIENT_ID), 503, "SERVICE_UNAVAILABLE")


def test_dashboard_503():
    # Needs at least one appointment for this doctor, otherwise nothing calls port 5002
    check_error(DASHBOARD_URL, 503, "SERVICE_UNAVAILABLE", {"doctor_id": DOCTOR_ID, "date": DATE})


# ---------- runner ----------

def build_tests():
    """Each entry is (name, function, reason to skip or None)."""
    no_5001 = "Appointment Service is stopped (RUN_503_PATIENT=1)" if RUN_503_PATIENT else None
    no_5002 = "Doctor Service is stopped (RUN_503_DOCTOR=1)" if RUN_503_DOCTOR else None

    tests = [
        ("patient appointments 200", test_patient_200, no_5001),
        ("patient appointments 404", test_patient_404, None),
        ("dashboard 200 array", test_dashboard_200, no_5001 or no_5002),
        ("dashboard item fields and date", test_dashboard_items, no_5001 or no_5002),
    ]

    doctor = {"doctor_id": DOCTOR_ID}
    bad = [
        ("no params", {}),
        ("missing date", doctor),
        ("date 20-12-2026", {**doctor, "date": "20-12-2026"}),
        ("date 2026-1-5", {**doctor, "date": "2026-1-5"}),
        ("doctor_id abc", {"doctor_id": "abc", "date": DATE}),
        ("doctor_id 0", {"doctor_id": "0", "date": DATE}),
        ("doctor_id -1", {"doctor_id": "-1", "date": DATE}),
    ]
    tests += [(f"dashboard 400: {label}", bad_request(params), no_5001) for label, params in bad]

    tests += [
        ("patient appointments 503", test_patient_503,
         None if RUN_503_PATIENT else "set RUN_503_PATIENT=1 with port 5001 stopped"),
        ("dashboard 503", test_dashboard_503,
         no_5001 or (None if RUN_503_DOCTOR else "set RUN_503_DOCTOR=1 with port 5002 stopped")),
    ]
    return tests


def main():
    print(f"patient={PATIENT_URL} appointment={APPOINTMENT_URL}")
    print(f"patient_id={PATIENT_ID} doctor_id={DOCTOR_ID} date={DATE}\n")
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0}

    for name, test, skip_reason in build_tests():
        result, detail = "PASS", ""
        try:
            if skip_reason:
                raise Skip(skip_reason)
            test()
        except Skip as reason:
            result, detail = "SKIP", str(reason)
        except requests.RequestException as error:
            result, detail = "FAIL", f"request failed ({type(error).__name__}), is the service running?"
        except Exception as error:  # one broken response must not stop the other tests
            result, detail = "FAIL", str(error)

        counts[result] += 1
        print(f"[{result}] {name}" + (f" - {detail}" if detail else ""))

    print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped")
    print("OVERALL: " + ("FAIL" if counts["FAIL"] else "PASS"))
    sys.exit(1 if counts["FAIL"] else 0)


if __name__ == "__main__":
    main()
