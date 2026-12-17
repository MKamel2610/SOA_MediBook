package com.medibook.web.servlet;

import com.google.gson.JsonObject;
import com.google.gson.reflect.TypeToken;
import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Appointment;
import com.medibook.web.model.Doctor;
import com.medibook.web.model.Slot;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.lang.reflect.Type;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * F2 (bonus) reschedule.
 * GET  /reschedule?appointment_id=15 : shows the same doctor's available slots (reschedule.jsp).
 * POST /reschedule (appointment_id, new_slot_id) : calls Appointment PUT .../reschedule, then
 *      redirects back to the list.
 */
@WebServlet("/reschedule")
public class RescheduleServlet extends HttpServlet {

    private static final Type SLOT_LIST = new TypeToken<List<Slot>>() { }.getType();
    // Reschedule reserves, releases, updates and notifies: several service calls, so wait longer
    private static final Duration RESCHEDULE_TIMEOUT = Duration.ofSeconds(10);

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        int appointmentId = parsePositiveInt(request.getParameter("appointment_id"));
        if (appointmentId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid appointment to reschedule");
            return;
        }

        String doctorService = AppConfig.get("doctor.service.url");
        try {
            Appointment appointment = loadOwnConfirmed(request, response, appointmentId);
            if (appointment == null) {
                return; // error page already shown
            }

            Doctor doctor = ApiClient.get(doctorService + "/api/doctors/" + appointment.getDoctorId(), Doctor.class);
            Slot currentSlot = ApiClient.get(doctorService + "/api/slots/" + appointment.getSlotId(), Slot.class);
            List<Slot> slots = ApiClient.get(
                    doctorService + "/api/doctors/" + appointment.getDoctorId() + "/slots", SLOT_LIST);

            // Same doctor only; the service already returns available slots only
            Map<String, List<Slot>> slotsByDate = new TreeMap<>();
            for (Slot slot : slots) {
                if (slot.getSlotId() != appointment.getSlotId()) {
                    slotsByDate.computeIfAbsent(slot.getSlotDate(), d -> new ArrayList<>()).add(slot);
                }
            }

            appointment.setDoctor(doctor);
            appointment.setSlot(currentSlot);
            request.setAttribute("appointment", appointment);
            request.setAttribute("slotsByDate", slotsByDate);
            request.getRequestDispatcher("/reschedule.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        request.setCharacterEncoding("UTF-8");

        int appointmentId = parsePositiveInt(request.getParameter("appointment_id"));
        int newSlotId = parsePositiveInt(request.getParameter("new_slot_id"));
        if (appointmentId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid appointment to reschedule");
            return;
        }
        if (newSlotId <= 0) {
            Web.showError(request, response, 400, "Please choose a new time slot");
            return;
        }

        try {
            if (loadOwnConfirmed(request, response, appointmentId) == null) {
                return; // error page already shown
            }

            JsonObject payload = new JsonObject();
            payload.addProperty("new_slot_id", newSlotId);
            String url = AppConfig.get("appointment.service.url")
                    + "/api/appointments/" + appointmentId + "/reschedule";
            ApiClient.put(url, payload, JsonObject.class, RESCHEDULE_TIMEOUT);

            request.getSession().setAttribute("flashSuccess",
                    "Appointment #" + appointmentId + " was moved to the new time.");
            response.sendRedirect(request.getContextPath() + "/appointments");
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    /**
     * Loads the appointment and checks it belongs to the logged-in patient and is CONFIRMED.
     * Returns null after showing the error page when a check fails.
     */
    private static Appointment loadOwnConfirmed(HttpServletRequest request, HttpServletResponse response,
                                                int appointmentId) throws ApiException, ServletException, IOException {
        Appointment appointment = ApiClient.get(
                AppConfig.get("appointment.service.url") + "/api/appointments/" + appointmentId, Appointment.class);
        if (appointment.getPatientId() != Web.currentPatientId(request)) {
            Web.showError(request, response, 403, "You can only reschedule your own appointments");
            return null;
        }
        if (!appointment.isConfirmed()) {
            Web.showError(request, response, 409, "Only CONFIRMED appointments can be rescheduled");
            return null;
        }
        return appointment;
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
