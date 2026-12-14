package com.medibook.web.servlet;

import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.BookingConfirmation;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

/**
 * POST /book : submits the booking to Appointment Service and forwards to confirmation.jsp.
 */
@WebServlet("/book")
public class BookServlet extends HttpServlet {

    private static final Duration BOOKING_TIMEOUT = Duration.ofSeconds(10);

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        response.sendRedirect(request.getContextPath() + "/doctors");
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        request.setCharacterEncoding("UTF-8");

        Integer patientId = Web.currentPatientId(request);
        if (patientId == null || patientId <= 0) {
            Web.showError(request, response, 400, "Your login is not valid, please log in again");
            return;
        }

        int doctorId = parsePositiveInt(request.getParameter("doctor_id"));
        int slotId = parsePositiveInt(request.getParameter("slot_id"));
        if (doctorId <= 0 || slotId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid doctor and time slot");
            return;
        }

        String rawReason = request.getParameter("reason");
        String reason = rawReason == null ? "" : rawReason.trim();
        if (reason.isEmpty() || reason.length() > 255) {
            Web.showError(request, response, 400, "Please enter a reason for the visit (up to 255 characters)");
            return;
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("patient_id", patientId);
        payload.put("doctor_id", doctorId);
        payload.put("slot_id", slotId);
        payload.put("reason", reason);

        String url = AppConfig.get("appointment.service.url") + "/api/appointments/book";
        try {
            BookingConfirmation booking = ApiClient.post(
                    url, payload, BookingConfirmation.class, BOOKING_TIMEOUT);
            request.setAttribute("booking", booking);
            request.getRequestDispatcher("/confirmation.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    private static int parsePositiveInt(String text) {
        if (text == null) {
            return -1;
        }
        try {
            int value = Integer.parseInt(text.trim());
            return value > 0 ? value : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
