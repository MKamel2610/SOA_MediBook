<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="java.util.List, com.medibook.web.model.Doctor, com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    if (request.getAttribute("doctors") == null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    @SuppressWarnings("unchecked")
    List<Doctor> doctors = (List<Doctor>) request.getAttribute("doctors");
    @SuppressWarnings("unchecked")
    List<String> specialties = (List<String>) request.getAttribute("specialties");
    String selected = (String) request.getAttribute("selectedSpecialty");
    String patientName = Web.currentPatientName(request);
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Doctors - <%= escape(AppConfig.clinicName()) %></title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header>
    <span><%= escape(AppConfig.clinicName()) %></span>
    <% if (patientName != null) { %>
    <nav class="header-nav">
        <span class="user-greeting">Hello, <%= escape(patientName) %></span>
        <a href="<%= request.getContextPath() %>/doctors">Doctors</a>
        <a href="<%= request.getContextPath() %>/appointments">My appointments</a>
        <a href="<%= request.getContextPath() %>/doctor-dashboard">Doctor dashboard</a>
        <a href="<%= request.getContextPath() %>/logout">Logout</a>
    </nav>
    <% } %>
</header>
<main>
    <h1>Our doctors</h1>

    <form action="<%= request.getContextPath() %>/doctors" method="get">
        <label for="specialty">Specialty</label>
        <select id="specialty" name="specialty">
            <option value="">All specialties</option>
            <% for (String specialty : specialties) { %>
            <option value="<%= escape(specialty) %>"
                    <%= specialty.equalsIgnoreCase(selected) ? "selected" : "" %>><%= escape(specialty) %></option>
            <% } %>
        </select>
        <button type="submit">Filter</button>
    </form>

    <% if (doctors.isEmpty()) { %>
    <p>No doctors found.</p>
    <% } else { %>
    <table>
        <thead>
        <tr><th>Name</th><th>Specialty</th><th>Fee</th><th>Room</th><th></th></tr>
        </thead>
        <tbody>
        <% for (Doctor doctor : doctors) { %>
        <tr>
            <td><%= escape(doctor.getName()) %></td>
            <td><%= escape(doctor.getSpecialty()) %></td>
            <td><%= escape(doctor.getFormattedFee()) %></td>
            <td><%= escape(doctor.getRoom()) %></td>
            <td><a href="<%= request.getContextPath() %>/slots?doctor_id=<%= doctor.getDoctorId() %>">View slots</a></td>
        </tr>
        <% } %>
        </tbody>
    </table>
    <% } %>
</main>
</body>
</html>