package com.medibook.web.servlet;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonParseException;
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
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * GET /appointments : lists the logged-in patient's appointments on my-appointments.jsp.
 * Appointments come from Patient GET /api/patients/{id}/appointments; the doctor name, room, date and
 * time are added from the Doctor & Schedule Service (the appointment itself only stores IDs).
 */
@WebServlet("/appointments")
public class MyAppointmentsServlet extends HttpServlet {

    private static final Gson GSON = new Gson();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }
        Integer patientId = Web.currentPatientId(request);
        if (patientId == null || patientId <= 0) {
            Web.showError(request, response, 400, "Your login is not valid, please log in again");
            return;
        }

        String url = AppConfig.get("patient.service.url") + "/api/patients/" + patientId + "/appointments";
        try {
            JsonElement reply = ApiClient.get(url, JsonElement.class);
            List<Appointment> appointments = parseAppointments(reply);
            boolean detailsMissing = addDoctorAndSlotDetails(appointments);

            // One-time message left by CancelServlet / RescheduleServlet (post-redirect-get)
            HttpSession session = request.getSession(false);
            if (session != null) {
                request.setAttribute("flashSuccess", session.getAttribute("flashSuccess"));
                session.removeAttribute("flashSuccess");
            }

            request.setAttribute("appointments", appointments);
            request.setAttribute("detailsMissing", detailsMissing);
            request.getRequestDispatcher("/my-appointments.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    /** The reply is the patient profile with an "appointments" list (a bare list is accepted too). */
    private static List<Appointment> parseAppointments(JsonElement reply) throws ApiException {
        try {
            JsonElement list = reply;
            if (reply.isJsonObject()) {
                list = reply.getAsJsonObject().get("appointments");
            }
            List<Appointment> result = new ArrayList<>();
            if (list == null || list.isJsonNull()) {
                return result;
            }
            JsonArray array = list.getAsJsonArray();
            for (JsonElement item : array) {
                result.add(GSON.fromJson(item, Appointment.class));
            }
            return result;
        } catch (JsonParseException | IllegalStateException e) {
            throw new ApiException(502, "The service sent an invalid reply");
        }
    }

    /**
     * Fills in doctor name, room, date and time. Returns true if some details could not be loaded;
     * the page then still shows the appointments (and Cancel) instead of failing completely.
     */
    private static boolean addDoctorAndSlotDetails(List<Appointment> appointments) {
        String doctorService = AppConfig.get("doctor.service.url");
        Map<Integer, Doctor> doctors = new HashMap<>();
        boolean missing = false;

        for (Appointment appointment : appointments) {
            try {
                Doctor doctor = doctors.get(appointment.getDoctorId());
                if (doctor == null) {
                    doctor = ApiClient.get(doctorService + "/api/doctors/" + appointment.getDoctorId(), Doctor.class);
                    doctors.put(appointment.getDoctorId(), doctor);
                }
                appointment.setDoctor(doctor);
                appointment.setSlot(ApiClient.get(doctorService + "/api/slots/" + appointment.getSlotId(), Slot.class));
            } catch (ApiException e) {
                missing = true;
                if (e.getStatus() == 503) {
                    break; // Doctor service is down: do not wait 3 seconds for every remaining row
                }
            }
        }
        return missing;
    }
}
