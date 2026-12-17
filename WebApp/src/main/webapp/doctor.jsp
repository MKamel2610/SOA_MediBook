<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="java.util.List" %>
<%@ page import="com.medibook.web.model.Appointment, com.medibook.web.model.Doctor" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    // Opened directly (not through /doctor-dashboard): route through the servlet first
    if (request.getAttribute("doctors") == null) {
        String qs = request.getQueryString();
        String target = request.getContextPath() + "/doctor-dashboard" + (qs != null ? "?" + qs : "");
        response.sendRedirect(target);
        return;
    }
    @SuppressWarnings("unchecked")
    List<Doctor> doctors = (List<Doctor>) request.getAttribute("doctors");
    Integer selectedDoctorIdObj = (Integer) request.getAttribute("selectedDoctorId");
    int selectedDoctorId = selectedDoctorIdObj != null ? selectedDoctorIdObj : -1;
    Doctor selectedDoctor = (Doctor) request.getAttribute("selectedDoctor");
    String selectedDate = (String) request.getAttribute("selectedDate");
    if (selectedDate == null) selectedDate = "";
    @SuppressWarnings("unchecked")
    List<Appointment> appointments = (List<Appointment>) request.getAttribute("appointments");
    String flashSuccess = (String) request.getAttribute("flashSuccess");
    boolean patientDetailsMissing = Boolean.TRUE.equals(request.getAttribute("patientDetailsMissing"));
    String patientName = Web.currentPatientName(request);
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Doctor dashboard - <%= escape(AppConfig.clinicName()) %></title>
    <link rel="stylesheet" href="<%= ctx %>/css/style.css">
</head>
<body>
<header>
    <span><%= escape(AppConfig.clinicName()) %></span>
    <% if (patientName != null) { %>
    <nav class="header-nav">
        <span class="user-greeting">Hello, <%= escape(patientName) %></span>
        <a href="<%= ctx %>/doctors">Doctors</a>
        <a href="<%= ctx %>/appointments">My appointments</a>
        <a href="<%= ctx %>/doctor-dashboard">Doctor dashboard</a>
        <a href="<%= ctx %>/logout">Logout</a>
    </nav>
    <% } %>
</header>
<main>
    <h1>Doctor dashboard</h1>

    <% if (flashSuccess != null) { %>
    <p class="success"><%= escape(flashSuccess) %></p>
    <% } %>
    <% if (patientDetailsMissing) { %>
    <p class="warning">Some patient names could not be loaded right now.</p>
    <% } %>

    <form action="<%= ctx %>/doctor-dashboard" method="get" class="filter-form">
        <label for="doctor_id">Doctor</label>
        <select id="doctor_id" name="doctor_id" required>
            <option value="">Choose a doctor</option>
            <% for (Doctor d : doctors) { %>
            <option value="<%= d.getDoctorId() %>" <%= d.getDoctorId() == selectedDoctorId ? "selected" : "" %>>
                <%= escape(d.getName()) %> (<%= escape(d.getSpecialty()) %>)
            </option>
            <% } %>
        </select>

        <label for="date">Date</label>
        <input id="date" name="date" type="date" value="<%= escape(selectedDate) %>" required>

        <button type="submit">Show schedule</button>
    </form>

    <% if (appointments != null && selectedDoctor != null) { %>
    <h2><%= escape(selectedDoctor.getName()) %> &mdash; room <%= escape(selectedDoctor.getRoom()) %> (<%= escape(selectedDate) %>)</h2>

    <% if (appointments.isEmpty()) { %>
    <p>No appointments scheduled for this date.</p>
    <% } else { %>
    <table class="appointments">
        <thead>
        <tr>
            <th>#</th>
            <th>Time</th>
            <th>Patient</th>
            <th>Reason</th>
            <th>Status</th>
            <th>Action</th>
        </tr>
        </thead>
        <tbody>
        <% for (Appointment a : appointments) {
               String status = a.getStatus() == null ? "" : a.getStatus();
               String pName = a.getPatientName() != null ? a.getPatientName() : ("Patient #" + a.getPatientId()); %>
        <tr>
            <td>#<%= a.getAppointmentId() %></td>
            <td><%= escape(a.getStartTime() != null ? a.getStartTime() : "-") %></td>
            <td><%= escape(pName) %></td>
            <td><%= escape(a.getReason() != null ? a.getReason() : "") %></td>
            <td><span class="badge badge-<%= escape(status.toLowerCase()) %>"><%= escape(status) %></span></td>
            <td class="row-actions">
                <% if (a.isConfirmed()) { %>
                <form action="<%= ctx %>/doctor-dashboard" method="post">
                    <input type="hidden" name="appointment_id" value="<%= a.getAppointmentId() %>">
                    <input type="hidden" name="doctor_id" value="<%= selectedDoctor.getDoctorId() %>">
                    <input type="hidden" name="date" value="<%= escape(selectedDate) %>">
                    <button type="submit" class="btn-small btn-secondary">Mark completed</button>
                </form>
                <% } else { %>
                -
                <% } %>
            </td>
        </tr>
        <% } %>
        </tbody>
    </table>
    <% } %>
    <% } %>
</main>
</body>
</html>
