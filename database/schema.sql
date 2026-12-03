CREATE DATABASE IF NOT EXISTS clinic_system
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE clinic_system;

-- Doctor & Schedule Service
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    specialty VARCHAR(50) NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL,
    room VARCHAR(20)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS slots (
    slot_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT NOT NULL,
    slot_date DATE NOT NULL,
    start_time TIME NOT NULL,
    status ENUM('AVAILABLE', 'BOOKED') NOT NULL DEFAULT 'AVAILABLE',
    CONSTRAINT fk_slots_doctor FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
    UNIQUE KEY uq_slots_doctor_date_time (doctor_id, slot_date, start_time)
) ENGINE=InnoDB;

-- Patient Service
CREATE TABLE IF NOT EXISTS patients (
    patient_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    insurance_plan_code VARCHAR(20),
    completed_visits INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Appointment Service. References to other services are validated via their APIs.
CREATE TABLE IF NOT EXISTS appointments (
    appointment_id INT PRIMARY KEY AUTO_INCREMENT,
    patient_id INT NOT NULL,
    doctor_id INT NOT NULL,
    slot_id INT NOT NULL,
    reason VARCHAR(255),
    status ENUM('CONFIRMED', 'CANCELLED', 'COMPLETED') NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY idx_appointments_patient_history (patient_id, created_at),
    KEY idx_appointments_doctor (doctor_id)
) ENGINE=InnoDB;

-- Billing Service
CREATE TABLE IF NOT EXISTS insurance_plans (
    plan_code VARCHAR(20) PRIMARY KEY,
    plan_name VARCHAR(100) NOT NULL,
    coverage_percent DECIMAL(5,2) NOT NULL,
    max_coverage DECIMAL(10,2) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INT PRIMARY KEY AUTO_INCREMENT,
    appointment_id INT NOT NULL UNIQUE,
    patient_id INT NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL,
    loyalty_discount DECIMAL(10,2) NOT NULL,
    insurance_covered DECIMAL(10,2) NOT NULL,
    booking_fee DECIMAL(10,2) NOT NULL,
    total DECIMAL(10,2) NOT NULL,
    status ENUM('ISSUED', 'CANCELLED') NOT NULL DEFAULT 'ISSUED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Notification Service
CREATE TABLE IF NOT EXISTS notification_log (
    notification_id INT PRIMARY KEY AUTO_INCREMENT,
    appointment_id INT NOT NULL,
    patient_id INT NOT NULL,
    channel ENUM('EMAIL', 'SMS') NOT NULL,
    type VARCHAR(30) NOT NULL,
    message TEXT NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    KEY idx_notification_patient_history (patient_id, sent_at)
) ENGINE=InnoDB;
