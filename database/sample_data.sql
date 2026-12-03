USE clinic_system;

START TRANSACTION;

INSERT INTO doctors (name, specialty, consultation_fee, room)
SELECT demo.name, demo.specialty, demo.consultation_fee, demo.room
FROM (
    SELECT 'Dr. Mona Khaled' AS name, 'Cardiology' AS specialty, 600.00 AS consultation_fee, 'A-101' AS room
    UNION ALL SELECT 'Dr. Hany Fawzy', 'ENT', 350.00, 'A-102'
    UNION ALL SELECT 'Dr. Salma Adel', 'Dermatology', 400.00, 'B-201'
    UNION ALL SELECT 'Dr. Omar Nabil', 'Pediatrics', 300.00, 'B-202'
    UNION ALL SELECT 'Dr. Laila Samir', 'Dentistry', 250.00, 'C-301'
) AS demo
LEFT JOIN doctors AS existing ON existing.name = demo.name AND existing.room = demo.room
WHERE existing.doctor_id IS NULL
ORDER BY demo.room;

-- Only the five sample doctors receive slots. Keep any existing slot status.
INSERT INTO slots (doctor_id, slot_date, start_time)
SELECT d.doctor_id, times.slot_date, times.start_time
FROM doctors AS d
CROSS JOIN (
    SELECT DATE '2026-12-27' AS slot_date, TIME '10:00:00' AS start_time
    UNION ALL SELECT DATE '2026-12-27', TIME '10:30:00'
    UNION ALL SELECT DATE '2026-12-28', TIME '11:00:00'
    UNION ALL SELECT DATE '2026-12-28', TIME '11:30:00'
) AS times
WHERE (d.name, d.room) IN (
    ('Dr. Mona Khaled', 'A-101'),
    ('Dr. Hany Fawzy', 'A-102'),
    ('Dr. Salma Adel', 'B-201'),
    ('Dr. Omar Nabil', 'B-202'),
    ('Dr. Laila Samir', 'C-301')
)
ORDER BY d.doctor_id, times.slot_date, times.start_time
ON DUPLICATE KEY UPDATE slot_id = slots.slot_id;

INSERT INTO insurance_plans (plan_code, plan_name, coverage_percent, max_coverage) VALUES
    ('BASIC', 'Basic Health', 50.00, 200.00),
    ('GOLD', 'Gold Care', 80.00, 500.00),
    ('STAFF', 'University Staff', 100.00, 300.00)
ON DUPLICATE KEY UPDATE plan_code = insurance_plans.plan_code;

COMMIT;

-- Register demo patients through the Patient Service after Billing and Patient are running.
