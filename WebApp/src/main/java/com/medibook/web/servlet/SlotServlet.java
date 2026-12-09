package com.medibook.web.servlet;

import com.google.gson.reflect.TypeToken;
import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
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
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** GET /slots?doctor_id=1 : shows a doctor's available slots, grouped by date. */
@WebServlet("/slots")
public class SlotServlet extends HttpServlet {

    private static final Type SLOT_LIST = new TypeToken<List<Slot>>() { }.getType();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) {
            return;
        }

        int doctorId = parsePositiveInt(request.getParameter("doctor_id"));
        if (doctorId <= 0) {
            Web.showError(request, response, 400, "Please choose a valid doctor");
            return;
        }
        String doctorUrl = AppConfig.get("doctor.service.url") + "/api/doctors/" + doctorId;

        try {
            Doctor doctor = ApiClient.get(doctorUrl, Doctor.class);
            List<Slot> slots = ApiClient.get(doctorUrl + "/slots", SLOT_LIST);

            // TreeMap keeps the dates sorted (YYYY-MM-DD sorts correctly as text)
            Map<String, List<Slot>> slotsByDate = new TreeMap<>();
            for (Slot slot : slots) {
                slotsByDate.computeIfAbsent(slot.getSlotDate(), date -> new ArrayList<>()).add(slot);
            }

            request.setAttribute("doctor", doctor);
            request.setAttribute("slotsByDate", slotsByDate);
            request.getRequestDispatcher("/slots.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }
    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws ServletException, IOException {
        doGet(request, response);
    }
    /** Returns the number, or -1 if the text is missing or not a number. */
    private static int parsePositiveInt(String text) {
        if (text == null) {
            return -1;
        }
        try {
            return Integer.parseInt(text.trim());
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
