package com.medibook.web.model;

import com.google.gson.annotations.SerializedName;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class BookingConfirmation {

    @SerializedName("appointment_id")
    private int appointmentId;
    private String status;
    private Doctor doctor;
    private Slot slot;
    private InvoiceSummary invoice;
    private String notification;

    public int getAppointmentId() {
        return appointmentId;
    }

    public String getStatus() {
        return status;
    }

    public Doctor getDoctor() {
        return doctor;
    }

    public Slot getSlot() {
        return slot;
    }

    public InvoiceSummary getInvoice() {
        return invoice;
    }

    public String getNotification() {
        return notification;
    }

    public boolean isNotificationSent() {
        return "SENT".equalsIgnoreCase(notification);
    }

    public static class InvoiceSummary {

        private BigDecimal total;
        @SerializedName("insurance_covered")
        private BigDecimal insuranceCovered;
        @SerializedName("booking_fee")
        private BigDecimal bookingFee;

        public String getFormattedTotal() {
            return money(total);
        }

        public String getFormattedInsuranceCovered() {
            return money(insuranceCovered);
        }

        public String getFormattedBookingFee() {
            return money(bookingFee);
        }

        private static String money(BigDecimal amount) {
            if (amount == null) {
                return "0.00 EGP";
            }
            return amount.setScale(2, RoundingMode.HALF_UP).toPlainString() + " EGP";
        }
    }
}
