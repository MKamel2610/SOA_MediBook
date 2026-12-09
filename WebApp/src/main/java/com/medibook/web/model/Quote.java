package com.medibook.web.model;
import com.google.gson.annotations.SerializedName;
import java.math.BigDecimal;
import java.math.RoundingMode;

public class Quote {

    @SerializedName("consultation_fee")
    private BigDecimal consultationFee;
    @SerializedName("loyalty_discount")
    private BigDecimal loyaltyDiscount;
    @SerializedName("insurance_plan")
    private String insurancePlan;       
    @SerializedName("insurance_covered")
    private BigDecimal insuranceCovered;
    @SerializedName("booking_fee")
    private BigDecimal bookingFee;
    private BigDecimal total;

    public String getInsurancePlan() {
        return insurancePlan;
    }

    public String getConsultationFee() {
        return money(consultationFee);
    }

    public String getLoyaltyDiscount() {
        return money(loyaltyDiscount);
    }

    public String getInsuranceCovered() {
        return money(insuranceCovered);
    }

    public String getBookingFee() {
        return money(bookingFee);
    }

    public String getTotal() {
        return money(total);
    }
    private static String money(BigDecimal amount) {
        if(amount == null) return "0.00 EGP";
        return amount.setScale(2, RoundingMode.HALF_UP).toPlainString() + " EGP";
    }
}
