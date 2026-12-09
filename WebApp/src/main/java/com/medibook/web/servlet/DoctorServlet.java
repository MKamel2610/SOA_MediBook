package com.medibook.web.servlet;

import com.google.gson.reflect.TypeToken;
import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Doctor;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.lang.reflect.Type;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Set;
import java.util.HashSet;
import java.util.ArrayList;
import java.util.Collections;

/** GET /doctors?specialty=ENT : lists doctors on index.jsp. */
@WebServlet("/doctors")
public class DoctorServlet extends HttpServlet {

    private static final Type DOCTOR_LIST = new TypeToken<List<Doctor>>() { }.getType();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws ServletException, IOException {
        if (!Web.requireLogin(request, response)) return;
        
        String specialty = request.getParameter("specialty");
        if (specialty == null) specialty = "";
        else specialty =specialty.trim();
        String url = AppConfig.get("doctor.service.url") + "/api/doctors";

        try {
            List<Doctor> allDoctors = ApiClient.get(url, DOCTOR_LIST);
            Set<String> specialtySet = new HashSet<>();

            for (Doctor doctor : allDoctors) {
                specialtySet.add(doctor.getSpecialty());
            }

            List<String> specialties = new ArrayList<>(specialtySet);
            Collections.sort(specialties);

            List<Doctor> doctors = allDoctors;
            if (!specialty.isEmpty()) {
                String query = "?specialty=" + URLEncoder.encode(specialty, StandardCharsets.UTF_8);
                doctors = ApiClient.get(url + query, DOCTOR_LIST);
            }

            request.setAttribute("doctors", doctors);
            request.setAttribute("specialties", specialties);
            request.setAttribute("selectedSpecialty", specialty);
            request.getRequestDispatcher("/index.jsp").forward(request, response);
        } catch (ApiException e) {
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }
    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws ServletException, IOException {
        doGet(request, response);
    }
}