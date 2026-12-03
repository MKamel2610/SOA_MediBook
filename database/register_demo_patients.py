"""Create the three test accounts through the local Patient Service."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


REGISTER_URL = "http://localhost:5004/api/patients/register"
DEMO_PASSWORD = "MediBookDemo11"
DEMO_PATIENTS = (
    ("MediBook Demo Uninsured", "medibook.none@example.com", "01000000011", None),
    ("MediBook Demo Basic", "medibook.basic@example.com", "01000000012", "BASIC"),
    ("MediBook Demo Gold", "medibook.gold@example.com", "01000000013", "GOLD"),
)


def main():
    for name, email, phone, plan in DEMO_PATIENTS:
        patient = {"name": name, "email": email, "phone": phone, "password": DEMO_PASSWORD}
        if plan is not None:
            patient["insurance_plan_code"] = plan
        request = Request(
            REGISTER_URL,
            data=json.dumps(patient).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=5) as response:
                if response.status != 201:
                    raise SystemExit(f"Unexpected response for {email}: HTTP {response.status}")
        except HTTPError as error:
            with error:
                body = error.read().decode("utf-8", errors="replace")
            if error.code == 409:
                try:
                    code = json.loads(body)["error"]["code"]
                except (ValueError, KeyError, TypeError):
                    code = None
                if code == "EMAIL_EXISTS":
                    print(f"Already registered: {email}")
                    continue
            raise SystemExit(f"Registration failed for {email}: HTTP {error.code} {body}")
        except (URLError, TimeoutError) as error:
            raise SystemExit(f"Could not reach the Patient Service at {REGISTER_URL}: {error}")
        print(f"Registered {email} ({plan or 'no insurance'})")


if __name__ == "__main__":
    main()
