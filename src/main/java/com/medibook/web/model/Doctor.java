package com.medibook.web.model;

import com.google.gson.annotations.SerializedName;

import java.io.Serial;
import java.math.BigDecimal;
import java.math.RoundingMode;

public class Doctor {
    @SerializedName("doctor_id")
    private int doctorId;
    private String name;
    private String specialty;
    @SerializedName("consultation_fee")
    private BigDecimal consultationFee;
    private String room;
    // Getter
    public int getDoctorId() {
        return doctorId;
    }

    public String getName() {
        return name;
    }

    public String getSpecialty() {
        return specialty;
    }

    public String getRoom() {
        return room;
    }

    public String getFormattedFee() {
        if (consultationFee == null) return  "-";
        return consultationFee.setScale(2, RoundingMode.HALF_UP).toPlainString() + " EGP"; // 600.787 -> 600.79
    }
}
