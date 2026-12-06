package com.medibook.web.servlet;

import com.medibook.web.client.ApiClient;
import com.medibook.web.client.ApiException;
import com.medibook.web.config.AppConfig;
import com.medibook.web.model.Patient;
import com.medibook.web.util.Web;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/** GET/POST /login : authenticates a patient and stores patient_id in HttpSession. */
@WebServlet("/login")
public class LoginServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (Web.isLoggedIn(request)) {
            response.sendRedirect(request.getContextPath() + "/doctors");
            return;
        }
        request.getRequestDispatcher("/login.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String email = trimOrEmpty(request.getParameter("email"));
        String password = request.getParameter("password") == null ? "" : request.getParameter("password");

        Map<String, String> payload = new HashMap<>();
        payload.put("email", email);
        payload.put("password", password);

        String url = AppConfig.get("patient.service.url") + "/api/patients/login";
        try {
            Patient patient = ApiClient.post(url, payload, Patient.class);
            HttpSession oldSession = request.getSession(false);
            if (oldSession != null) {
                oldSession.invalidate();
            }
            HttpSession session = request.getSession(true);
            session.setAttribute("patient_id", patient.getPatientId());
            session.setAttribute("patient_name", patient.getName());
            response.sendRedirect(request.getContextPath() + "/doctors");
        } catch (ApiException e) {
            if (e.getStatus() == 400 || e.getStatus() == 401) {
                response.setStatus(e.getStatus());
                request.setAttribute("errorMessage", e.getMessage());
                request.setAttribute("email", email);
                request.getRequestDispatcher("/login.jsp").forward(request, response);
                return;
            }
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    private static String trimOrEmpty(String value) {
        return value == null ? "" : value.trim();
    }
}
