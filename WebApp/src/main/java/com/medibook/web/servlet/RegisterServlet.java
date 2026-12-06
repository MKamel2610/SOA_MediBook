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

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/** GET/POST /register : displays and processes patient registration. */
@WebServlet("/register")
public class RegisterServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (Web.isLoggedIn(request)) {
            response.sendRedirect(request.getContextPath() + "/doctors");
            return;
        }
        request.getRequestDispatcher("/register.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String name = trimOrEmpty(request.getParameter("name"));
        String email = trimOrEmpty(request.getParameter("email"));
        String phone = trimOrEmpty(request.getParameter("phone"));
        String password = request.getParameter("password") == null ? "" : request.getParameter("password");
        String insurancePlanCode = trimOrEmpty(request.getParameter("insurance_plan_code"));

        Map<String, Object> payload = new HashMap<>();
        payload.put("name", name);
        payload.put("email", email);
        payload.put("phone", phone);
        payload.put("password", password);
        if (!insurancePlanCode.isEmpty() && !"NONE".equalsIgnoreCase(insurancePlanCode)) {
            payload.put("insurance_plan_code", insurancePlanCode);
        }

        String url = AppConfig.get("patient.service.url") + "/api/patients/register";
        try {
            ApiClient.post(url, payload, Patient.class);
            response.sendRedirect(request.getContextPath() + "/login?registered=1");
        } catch (ApiException e) {
            if (e.getStatus() == 400 || e.getStatus() == 409) {
                response.setStatus(e.getStatus());
                request.setAttribute("errorMessage", e.getMessage());
                request.setAttribute("name", name);
                request.setAttribute("email", email);
                request.setAttribute("phone", phone);
                request.setAttribute("insurancePlanCode", insurancePlanCode);
                request.getRequestDispatcher("/register.jsp").forward(request, response);
                return;
            }
            Web.showError(request, response, e.getStatus(), e.getMessage());
        }
    }

    private static String trimOrEmpty(String value) {
        return value == null ? "" : value.trim();
    }
}
