package com.medibook.web.servlet;

import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Doctor;
import com.medibook.web.model.Quote;
import com.medibook.web.model.Slot;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Map;

/**
 * GET /quote?doctor_id=1&slot_id=2
 * Shows the booking summary and the price breakdown on book.jsp, before the patient confirms.
 */
@WebServlet("/quote")
public class QuoteServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) return;
        

        int doctorId = parsePositiveInt(request.getParameter("doctor_id"));
        int slotId = parsePositiveInt(request.getParameter("slot_id"));
        int patientId = parsePositiveInt(String.valueOf(request.getSession().getAttribute("patient_id")));
        if (doctorId <= 0 || slotId <= 0) {
            Web.showError(request, response, 400, "Please choose a doctor and a time slot");
            return;
        }
        if (patientId <= 0) {
            Web.showError(request, response, 400, "Your login is not valid, please log in again");
            return;
        }

        String doctorService = AppConfig.get("doctor.service.url");
        String billingService = AppConfig.get("billing.service.url");

        try {
            Doctor doctor = ApiClient.get(doctorService + "/api/doctors/" + doctorId, Doctor.class);
            Slot slot = ApiClient.get(doctorService + "/api/slots/" + slotId, Slot.class);

            if (slot.getDoctorId() != doctorId) {
                Web.showError(request, response, 400, "This slot does not belong to the chosen doctor");
                return;
            }
            if (!"AVAILABLE".equals(slot.getStatus())) {
                Web.showError(request, response, 409, "Slot " + slotId + " is already booked");
                return;
            }

            Quote quote = ApiClient.post(billingService + "/api/billing/quote",Map.of("patient_id", patientId, "doctor_id", doctorId), Quote.class);

            request.setAttribute("doctor", doctor);
            request.setAttribute("slot", slot);
            request.setAttribute("quote", quote);
            request.getRequestDispatcher("/book.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }
    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)throws ServletException, IOException {
        doGet(request, response);
    }
    private static int parsePositiveInt(String text) {
        if (text == null) return -1;
        
        try {
            int value = Integer.parseInt(text.trim());
            return value > 0 ? value : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
