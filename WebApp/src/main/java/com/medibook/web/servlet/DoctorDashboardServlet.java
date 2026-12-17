package com.medibook.web.servlet;

import com.google.gson.reflect.TypeToken;
import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Appointment;
import com.medibook.web.model.Doctor;
import com.medibook.web.model.Patient;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.lang.reflect.Type;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * F1 Doctor dashboard:
 * GET  /doctor-dashboard?doctor_id=1&date=2026-12-27 -> loads doctor's appointments for that date on doctor.jsp.
 * POST /doctor-dashboard (appointment_id, doctor_id, date) -> calls Appointment complete and reloads the schedule.
 */
@WebServlet("/doctor-dashboard")
public class DoctorDashboardServlet extends HttpServlet {

    private static final String DEFAULT_DATE = "2026-12-27";
    private static final Duration DASHBOARD_TIMEOUT = Duration.ofSeconds(10);
    private static final Type DOCTOR_LIST = new TypeToken<List<Doctor>>() { }.getType();
    private static final Type APPOINTMENT_LIST = new TypeToken<List<Appointment>>() { }.getType();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }

        String rawDoctorId = request.getParameter("doctor_id");
        String rawDate = request.getParameter("date");
        String selectedDate = (rawDate == null || rawDate.trim().isEmpty())
                ? DEFAULT_DATE
                : rawDate.trim();

        if (!isIsoDate(selectedDate)) {
            Web.showError(request, response, 400, "Please choose a valid date in YYYY-MM-DD format");
            return;
        }

        boolean hasDoctorParam = rawDoctorId != null && !rawDoctorId.trim().isEmpty();
        int selectedDoctorId = -1;
        if (hasDoctorParam) {
            selectedDoctorId = parsePositiveInt(rawDoctorId);
            if (selectedDoctorId <= 0) {
                Web.showError(request, response, 400, "Please choose a valid doctor");
                return;
            }
        }

        String doctorService = AppConfig.get("doctor.service.url");
        String appointmentService = AppConfig.get("appointment.service.url");

        try {
            List<Doctor> doctors = ApiClient.get(doctorService + "/api/doctors", DOCTOR_LIST);
            Doctor selectedDoctor = null;
            List<Appointment> appointments = null;
            boolean patientDetailsMissing = false;

            if (hasDoctorParam) {
                for (Doctor d : doctors) {
                    if (d.getDoctorId() == selectedDoctorId) {
                        selectedDoctor = d;
                        break;
                    }
                }
                if (selectedDoctor == null) {
                    Web.showError(request, response, 404, "Doctor not found");
                    return;
                }

                String query = "?doctor_id=" + selectedDoctorId
                        + "&date=" + URLEncoder.encode(selectedDate, StandardCharsets.UTF_8);
                appointments = ApiClient.get(
                        appointmentService + "/api/appointments" + query,
                        APPOINTMENT_LIST,
                        DASHBOARD_TIMEOUT);

                patientDetailsMissing = addPatientNames(appointments);
                appointments.sort(Comparator.comparing(
                        a -> a.getStartTime() == null ? "" : a.getStartTime()));
            }

            HttpSession session = request.getSession(false);
            if (session != null) {
                request.setAttribute("flashSuccess", session.getAttribute("flashSuccess"));
                session.removeAttribute("flashSuccess");
            }

            request.setAttribute("doctors", doctors);
            request.setAttribute("selectedDoctorId", selectedDoctorId);
            request.setAttribute("selectedDoctor", selectedDoctor);
            request.setAttribute("selectedDate", selectedDate);
            request.setAttribute("appointments", appointments);
            request.setAttribute("patientDetailsMissing", patientDetailsMissing);
            request.getRequestDispatcher("/doctor.jsp").forward(request, response);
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
        if (appointmentId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid appointment to complete");
            return;
        }

        int doctorId = parsePositiveInt(request.getParameter("doctor_id"));
        String rawDate = request.getParameter("date");
        String date = (rawDate != null && isIsoDate(rawDate.trim())) ? rawDate.trim() : DEFAULT_DATE;

        String url = AppConfig.get("appointment.service.url")
                + "/api/appointments/" + appointmentId + "/complete";
        try {
            ApiClient.put(url, null, Appointment.class, DASHBOARD_TIMEOUT);

            request.getSession().setAttribute("flashSuccess",
                    "Appointment #" + appointmentId + " marked as completed.");

            String redirect = request.getContextPath() + "/doctor-dashboard";
            if (doctorId > 0) {
                redirect += "?doctor_id=" + doctorId
                        + "&date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
            }
            response.sendRedirect(redirect);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    private static boolean addPatientNames(List<Appointment> appointments) {
        String patientService = AppConfig.get("patient.service.url");
        Map<Integer, String> names = new HashMap<>();
        boolean missing = false;

        for (Appointment appointment : appointments) {
            int patientId = appointment.getPatientId();
            String cached = names.get(patientId);
            if (cached != null) {
                appointment.setPatientName(cached);
                continue;
            }
            try {
                Patient patient = ApiClient.get(
                        patientService + "/api/patients/" + patientId, Patient.class);
                String name = patient.getName() != null ? patient.getName() : ("Patient #" + patientId);
                names.put(patientId, name);
                appointment.setPatientName(name);
            } catch (ApiException e) {
                missing = true;
                appointment.setPatientName("Patient #" + patientId);
                if (e.getStatus() == 503) {
                    break;
                }
            }
        }
        return missing;
    }

    private static boolean isIsoDate(String value) {
        if (value == null || !value.matches("\\d{4}-\\d{2}-\\d{2}")) {
            return false;
        }
        try {
            LocalDate.parse(value);
            return true;
        } catch (DateTimeParseException e) {
            return false;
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
