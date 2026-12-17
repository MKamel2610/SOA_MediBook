# SOA_MediBook

## Team 11

Clinic: **MediBook-11** · Booking fee: **31.00 EGP** · Loyalty threshold: **5 completed visits** · Loyalty discount: **10%**

| Member | Name                  | Student ID | Ownership / Responsibilities                                                                                                 |
| ------ | --------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------- |
| 1      | Abdallah Mohamed Ali  | 20220185   | Database setup; Appointment Service: booking, cancel, and complete lifecycle flows + compensation                            |
| 2      | Ziad Elsayed          | 20230153   | Billing plans and health endpoints; Notification Service; Appointment Reschedule (F2) backend & Postman tests                |
| 3      | yousef hussein        | 20231211   | Patient Service (incl. `/appointments`); Appointment GET endpoints, F1 doctor filter, and shared service client              |
| 4      | Mohamed Kamel         | 20230348   | Doctor & Schedule Service; Billing Service; shared config and `check_setup.py`                                               |
| 5      | Abdelrahman Yasser    | 20230221   | JSP: initial pages, booking quote (`book.jsp`, `QuoteServlet`), `my-appointments.jsp`, `CancelServlet`, `RescheduleServlet`  |
| 6      | Adham Mahmoud Ghallab | 20230045   | JSP: auth (`register`/`login`), `BookServlet`/`confirmation.jsp`, F1 Doctor dashboard (`DoctorDashboardServlet`/`doctor.jsp`), unified Postman collection |

**Implementation approach:** Official approach (`mysql-connector-python` with parameterized SQL and one database `clinic_system` where each service queries only its own tables).

## Database setup

MediBook uses MySQL 8.0 and plain SQL with `mysql-connector-python`. The database is `clinic_system`.

| Service           | Local port | Tables                        |
| ----------------- | ---------- | ----------------------------- |
| Doctor & Schedule | 5002       | `doctors`, `slots`            |
| Patient           | 5004       | `patients`                    |
| Appointment       | 5001       | `appointments`                |
| Billing           | 5003       | `insurance_plans`, `invoices` |
| Notification      | 5005       | `notification_log`            |

Each service queries its own tables and gets data owned by other services through their APIs. The only foreign key is from `slots.doctor_id` to `doctors.doctor_id`.

### Start MySQL with Docker Compose

Start Docker Desktop or your Docker engine with the Compose plugin. From the repository root, run:

```sh
python3 database/setup_local.py
```

Use `python` on Windows if that's how you run Python 3. The setup command creates a local `.env` with generated passwords if the file is missing and waits for MySQL to be ready. An existing `.env` must contain values for `DB_PASSWORD` and `MYSQL_ROOT_PASSWORD`.

The first start creates the schema, loads the sample data, and limits `clinic_user` to `SELECT`, `INSERT`, and `UPDATE` on `clinic_system`. MySQL listens on `127.0.0.1:3306` by default. Set `DB_PORT` in `.env` if port 3306 is already in use. The named volume keeps the database between starts. Changes to the initialization scripts or passwords in `.env` apply automatically only when MySQL initializes a fresh volume. Use `docker compose stop mysql` to stop the database between sessions.

### Use an existing MySQL 8.0 server

Copy `.env.example` to `.env` and set `DB_PASSWORD` to the password you will assign to `clinic_user`. Run the SQL scripts as an administrative MySQL user, in this order:

```sh
mysql -u root -p < database/schema.sql
mysql -u root -p < database/sample_data.sql
mysql -u root -p
```

At the MySQL prompt, create the service account. Replace the placeholder with the same value as `DB_PASSWORD` in your `.env`.

```sql
CREATE USER 'clinic_user'@'localhost' IDENTIFIED BY 'REPLACE_WITH_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE ON `clinic\_system`.* TO 'clinic_user'@'localhost';
```

### Connect the Flask services

Use `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in each service's connection config. From the repository root, export the settings in every shell where you start a service:

```sh
set -a
. ./.env
set +a
```

In PowerShell, load the generated `.env` with:

```powershell
Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object {
    $key, $value = $_ -split '=', 2
    Set-Item -Path "Env:$key" -Value $value
}
```

With a Python virtual environment active, Billing is a quick check that the service can read the seeded database:

```sh
python3 -m pip install -r services/billing/requirements.txt
python3 services/billing/app.py
# In another terminal:
curl -fsS http://localhost:5003/api/billing/plans/GOLD
```

### Verify the sample data

On a fresh database, expect 7 tables, 5 doctors, 20 available slots on December 27–28, 2026, and 3 insurance plans. With Docker, open the MySQL prompt using the client inside the container:

```sh
docker compose exec mysql mysql --protocol=TCP -h 127.0.0.1 -u clinic_user -p clinic_system
```

For a native MySQL install, connect with the local client:

```sh
mysql --protocol=TCP -h 127.0.0.1 -P "${DB_PORT:-3306}" -u clinic_user -p clinic_system
```

Enter `DB_PASSWORD` from `.env` at the password prompt.

```sql
SHOW TABLES;
SHOW GRANTS;
SELECT COUNT(*) AS doctors FROM doctors;
SELECT slot_date, COUNT(*) AS available_slots
FROM slots WHERE status = 'AVAILABLE' GROUP BY slot_date ORDER BY slot_date;
SELECT plan_code, coverage_percent, max_coverage FROM insurance_plans ORDER BY plan_code;
```

Once Billing on port 5003 and Patient on port 5004 are running, create the demo patients through the registration API so the Patient Service hashes their passwords:

```sh
python3 database/register_demo_patients.py
```

The local demo accounts are `medibook.none@example.com` (uninsured), `medibook.basic@example.com` (BASIC), and `medibook.gold@example.com` (GOLD). Each uses the demo password `MediBookDemo11`.

## WebApp (JSP / Apache Tomcat 10.1.x)

The JSP + Jakarta Servlet frontend lives in `WebApp/` and talks to the Flask services using settings in `WebApp/src/main/resources/config.properties` (team number `11`, clinic name `MediBook-11`).

### Build and deploy

Requires JDK 17+, Apache Maven, and Apache Tomcat 10.1.x (Jakarta Servlet 6.0):

```sh
mvn -f WebApp/pom.xml clean package
```

Copy `WebApp/target/medibook.war` into Tomcat's `webapps/` directory and start Tomcat on port `8080`. Then open:

- `http://localhost:8080/medibook/register` — Patient registration
- `http://localhost:8080/medibook/login` — Patient login
- `http://localhost:8080/medibook/doctors` — Doctor directory & specialty filter (requires login)
- `http://localhost:8080/medibook/slots?doctor_id=1` — Available slots for a doctor (requires login)
- `http://localhost:8080/medibook/quote?doctor_id=1&slot_id=1` — Booking summary and price breakdown
- **Confirm booking** (`POST /book`) creates the appointment and opens `confirmation.jsp`
- `http://localhost:8080/medibook/appointments` — Patient's appointments (`my-appointments.jsp`) with Cancel and Reschedule (F2)
- `http://localhost:8080/medibook/doctor-dashboard` — F1 Doctor dashboard (`doctor.jsp`) to view a doctor's daily schedule and mark appointments completed

## Running the full system (live demo checklist)

1. Start MySQL (`python3 database/setup_local.py`).
2. Start all 5 Flask services in separate terminals (with `.venv` active):
   - `python3 services/appointment/app.py` (port `5001`)
   - `python3 services/doctor/app.py` (port `5002`)
   - `python3 services/billing/app.py` (port `5003`)
   - `python3 services/patient/app.py` (port `5004`)
   - `python3 services/notification/app.py` (port `5005`)
3. Verify DB and all 5 `/health` endpoints: `python3 check_setup.py`.
4. Seed demo patients (once on a fresh DB): `python3 database/register_demo_patients.py`.
5. Build `WebApp/target/medibook.war` (`mvn -f WebApp/pom.xml clean package`), deploy to Apache Tomcat 10.1 (`:8080`), and open `http://localhost:8080/medibook/login`.

## Postman collection

Import `postman/medibook-11.postman_collection.json` into Postman to test all 5 services (health checks, Phase 1–3 endpoints, F1 doctor dashboard, F2 reschedule, and `400`/`401`/`404`/`409`/`503` error cases).

> **Note:** `medibook-billing.postman_collection.json` at the repo root and `postman/phase3_member3.postman_collection.json` are **obsolete** and superseded by `postman/medibook-11.postman_collection.json`.

## Notification Service and Reschedule (Member 2: Ziad Elsayed)

### Notification (port 5005)

`POST /api/notifications/send` supports `CONFIRMED`, `CANCELLED`, `COMPLETED` and `RESCHEDULED`. For each send it calls Appointment, Patient and Doctor & Schedule (doctor + slot), plus Billing for `CONFIRMED` only. It then inserts 2 rows in `notification_log` (EMAIL + SMS, one commit) and prints the EMAIL and SMS to the console. Nothing is logged or printed if any step fails.

| Case                                                                      | Result                    |
| ------------------------------------------------------------------------- | ------------------------- |
| Bad body / unknown `type`                                                 | 400 `VALIDATION_ERROR`    |
| Appointment, patient, doctor, slot (or invoice for `CONFIRMED`) not found | 404 `NOT_FOUND`           |
| Another service down, timed out, answered 5xx or an incomplete reply      | 503 `SERVICE_UNAVAILABLE` |
| MySQL unavailable                                                         | 503 `SERVICE_UNAVAILABLE` |

Tests: `cd services/notification && python -m pytest test_app.py`

### Reschedule (F2, Appointment Service, port 5001)

`PUT /api/appointments/{id}/reschedule` with `{"new_slot_id": 4}` lives in `services/appointment/reschedule.py` (registered in `app.py`).

1. Validate the body (400), load the appointment (404), require status `CONFIRMED` (409 `INVALID_STATUS`).
2. Read the new slot (404). It must belong to the same doctor and differ from the current slot (400).
3. Reserve the new slot first (404, 409 `SLOT_NOT_AVAILABLE`), then release the old slot, then update `appointments.slot_id`.
4. Send `RESCHEDULED` through the Notification Service. If that fails the reschedule still succeeds and the response says `"notification": "FAILED"`.
5. The invoice is not touched: same doctor, same fee.

Compensation: if releasing the old slot fails, the new slot is released and the call returns 503. If the database update fails, the old slot is reserved again, the new slot is released and the call returns 503. If Doctor & Schedule is down at any step the answer is a clean 503.

Tests: `cd services/appointment && python -m pytest test_reschedule.py`. Postman: folder `7. Appointment Reschedule (F2)`.
