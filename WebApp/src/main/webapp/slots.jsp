<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="java.util.List, java.util.Map" %>
<%@ page import="com.medibook.web.model.Doctor, com.medibook.web.model.Slot, com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    // Opened directly: the user must pick a doctor first
    if (request.getAttribute("slotsByDate") == null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    Doctor doctor = (Doctor) request.getAttribute("doctor");
    @SuppressWarnings("unchecked")
    Map<String, List<Slot>> slotsByDate = (Map<String, List<Slot>>) request.getAttribute("slotsByDate");
    String patientName = Web.currentPatientName(request);
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Available slots - <%= escape(AppConfig.clinicName()) %></title>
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
    <p><a href="<%= request.getContextPath() %>/doctors">&larr; Back to doctors</a></p>
    <h1>Available slots</h1>
    <p>
        <strong><%= escape(doctor.getName()) %></strong>,
        <%= escape(doctor.getSpecialty()) %>,
        room <%= escape(doctor.getRoom()) %>,
        <%= escape(doctor.getFormattedFee()) %>
    </p>

    <% if (slotsByDate.isEmpty()) { %>
    <p>There are no available slots for this doctor.</p>
    <% } %>

    <% for (Map.Entry<String, List<Slot>> day : slotsByDate.entrySet()) { %>
    <section>
        <h2><%= escape(day.getKey()) %></h2>
        <ul class="slots">
            <% for (Slot slot : day.getValue()) { %>
            <li><a href="<%= request.getContextPath() %>/quote?doctor_id=<%= doctor.getDoctorId() %>&slot_id=<%= slot.getSlotId() %>"><%= escape(slot.getStartTime()) %></a></li>
            <% } %>
        </ul>
    </section>
    <% } %>
</main>
</body>
</html>