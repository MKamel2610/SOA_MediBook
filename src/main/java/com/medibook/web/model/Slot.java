package com.medibook.web.model;

import com.google.gson.annotations.SerializedName;

public class Slot {

    @SerializedName("slot_id")
    private int slotId;
    @SerializedName("doctor_id")
    private int doctorId;
    @SerializedName("slot_date")
    private String slotDate;
    @SerializedName("start_time")
    private String startTime;
    private String status;

    public int getSlotId() {
        return slotId;
    }

    public int getDoctorId() {
        return doctorId;
    }

    public String getSlotDate() {
        return slotDate;
    }

    public String getStartTime() {
        return startTime;
    }

    public String getStatus() {
        return status;
    }
}
