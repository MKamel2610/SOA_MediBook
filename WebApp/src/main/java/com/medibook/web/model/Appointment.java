package com.medibook.web.model;

import com.google.gson.annotations.SerializedName;

/** One appointment from the Appointment Service, plus display details added by the servlets. */
public class Appointment {

    @SerializedName("appointment_id")
    private int appointmentId;
    @SerializedName("patient_id")
    private int patientId;
    @SerializedName("doctor_id")
    private int doctorId;
    @SerializedName("slot_id")
    private int slotId;
    private String reason;
    private String status;

    // Optional slot fields: present in GET /api/appointments?doctor_id&date, or filled via setSlot()
    @SerializedName("slot_date")
    private String slotDate;
    @SerializedName("start_time")
    private String startTime;

    // Not part of the appointment JSON: filled in from Doctor / Patient services (transient = Gson skips them)
    private transient String doctorName;
    private transient String room;
    private transient String patientName;

    public int getAppointmentId() {
        return appointmentId;
    }

    public int getPatientId() {
        return patientId;
    }

    public int getDoctorId() {
        return doctorId;
    }

    public int getSlotId() {
        return slotId;
    }

    public String getReason() {
        return reason;
    }

    public String getStatus() {
        return status;
    }

    /** Cancel and Reschedule are only offered for CONFIRMED appointments. */
    public boolean isConfirmed() {
        return "CONFIRMED".equals(status);
    }

    public String getDoctorName() {
        return doctorName;
    }

    public String getRoom() {
        return room;
    }

    public String getSlotDate() {
        return slotDate;
    }

    public String getStartTime() {
        return startTime;
    }

    public String getPatientName() {
        return patientName;
    }

    public void setPatientName(String patientName) {
        this.patientName = patientName;
    }

    public void setDoctor(Doctor doctor) {
        if (doctor != null) {
            this.doctorName = doctor.getName();
            this.room = doctor.getRoom();
        }
    }

    public void setSlot(Slot slot) {
        if (slot != null) {
            this.slotDate = slot.getSlotDate();
            this.startTime = slot.getStartTime();
        }
    }
}
