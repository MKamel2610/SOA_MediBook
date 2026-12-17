package com.medibook.web.servlet;

import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Appointment;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.time.Duration;

/**
 * POST /cancel (appointment_id) : cancels one of the patient's CONFIRMED appointments through the
 * Appointment Service, then redirects back to the list so it is reloaded with the new status.
 */
@WebServlet("/cancel")
public class CancelServlet extends HttpServlet {

    // Cancel makes the Appointment Service call 3 other services, so wait longer than the default 3 s
    private static final Duration CANCEL_TIMEOUT = Duration.ofSeconds(10);

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        response.sendRedirect(request.getContextPath() + "/appointments");
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        request.setCharacterEncoding("UTF-8");

        int appointmentId = parsePositiveInt(request.getParameter("appointment_id"));
        if (appointmentId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid appointment to cancel");
            return;
        }

        String base = AppConfig.get("appointment.service.url") + "/api/appointments/" + appointmentId;
        try {
            // A patient may only cancel their own appointments
            Appointment existing = ApiClient.get(base, Appointment.class);
            if (existing.getPatientId() != Web.currentPatientId(request)) {
                Web.showError(request, response, 403, "You can only cancel your own appointments");
                return;
            }

            ApiClient.put(base + "/cancel", null, Appointment.class, CANCEL_TIMEOUT);

            request.getSession().setAttribute("flashSuccess",
                    "Appointment #" + appointmentId + " was cancelled.");
            response.sendRedirect(request.getContextPath() + "/appointments");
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
