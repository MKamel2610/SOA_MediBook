-- The Docker image creates this account before running the initialization scripts.
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'clinic_user'@'%';
GRANT SELECT, INSERT, UPDATE ON `clinic\_system`.* TO 'clinic_user'@'%';
