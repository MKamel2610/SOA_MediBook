import time
import requests

BASE = "http://localhost:5004"
unique = str(int(time.time()))
passed = 0
failed = 0


def check(title, response, expected_status, expected_code=None):
    global passed, failed
    ok = response.status_code == expected_status
    if expected_code is not None:
        ok = ok and response.json().get("error", {}).get("code") == expected_code
    print(("PASS" if ok else "FAIL"), "|", title, "->", response.status_code, response.text.strip()[:110])
    passed += ok
    failed += (not ok)


def register(**fields):
    body = {"name": "Test User", "email": "u" + unique + "@example.com", "phone": "01098765432", "password": "123456"}
    body.update(fields)
    return requests.post(BASE + "/api/patients/register", json=body)


print("--- Health")
check("health", requests.get(BASE + "/health"), 200)

print("--- Register")
r1 = register(name="No Insurance", email="none" + unique + "@example.com")
check("valid, no insurance", r1, 201)
r2 = register(name="Basic Patient", email="basic" + unique + "@example.com", insurance_plan_code="BASIC")
check("valid, BASIC", r2, 201)
r3 = register(name="Gold Patient", email="gold" + unique + "@example.com", insurance_plan_code="GOLD")
check("valid, GOLD", r3, 201)
check("null insurance", register(email="null" + unique + "@example.com", insurance_plan_code=None), 201)
check("empty name", register(name="  "), 400, "VALIDATION_ERROR")
check("invalid email", register(email="no-at-sign"), 400, "VALIDATION_ERROR")
check("phone too short", register(phone="0109876"), 400, "VALIDATION_ERROR")
check("phone wrong prefix", register(phone="02098765432"), 400, "VALIDATION_ERROR")
check("phone with letters", register(phone="0109876543a"), 400, "VALIDATION_ERROR")
check("short password", register(password="123"), 400, "VALIDATION_ERROR")
check("missing field", requests.post(BASE + "/api/patients/register", json={"name": "x"}), 400, "VALIDATION_ERROR")
check("body not JSON", requests.post(BASE + "/api/patients/register", data="hello"), 400, "VALIDATION_ERROR")
check("duplicate email", register(email="none" + unique + "@example.com"), 409, "EMAIL_EXISTS")
check("nonexistent plan", register(email="plan" + unique + "@example.com", insurance_plan_code="PLATINUM"), 400, "VALIDATION_ERROR")
print("password_hash leaked in register response?", "password_hash" in r1.text)

id_none = r1.json()["patient_id"]
id_gold = r3.json()["patient_id"]

print("--- Login")
check("correct credentials", requests.post(BASE + "/api/patients/login", json={"email": "none" + unique + "@example.com", "password": "123456"}), 200)
check("wrong password", requests.post(BASE + "/api/patients/login", json={"email": "none" + unique + "@example.com", "password": "wrong"}), 401, "INVALID_CREDENTIALS")
check("nonexistent email", requests.post(BASE + "/api/patients/login", json={"email": "ghost@example.com", "password": "123456"}), 401, "INVALID_CREDENTIALS")
check("missing password", requests.post(BASE + "/api/patients/login", json={"email": "a@b.com"}), 400, "VALIDATION_ERROR")
check("missing everything", requests.post(BASE + "/api/patients/login", json={}), 400, "VALIDATION_ERROR")

print("--- Profile")
p = requests.get(BASE + "/api/patients/%d" % id_gold)
check("existing patient", p, 200)
print("password_hash leaked in profile?", "password_hash" in p.text)
check("nonexistent patient", requests.get(BASE + "/api/patients/999999"), 404, "NOT_FOUND")

print("--- Visits")
check("increment #1", requests.put(BASE + "/api/patients/%d/visits" % id_none), 200)
check("increment #2", requests.put(BASE + "/api/patients/%d/visits" % id_none), 200)
last = requests.put(BASE + "/api/patients/%d/visits" % id_none)
check("increment #3", last, 200)
print("completed_visits after 3 increments (expect 3):", last.json()["completed_visits"])
check("nonexistent patient", requests.put(BASE + "/api/patients/999999/visits"), 404, "NOT_FOUND")

print("--- Extra: JSON errors instead of HTML")
check("unknown URL", requests.get(BASE + "/nothing"), 404, "NOT_FOUND")
check("wrong method", requests.get(BASE + "/api/patients/register"), 405)

print("\nRESULT: %d passed, %d failed" % (passed, failed))
