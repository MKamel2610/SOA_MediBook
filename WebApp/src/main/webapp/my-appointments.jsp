<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="java.util.List" %>
<%@ page import="com.medibook.web.model.Appointment, com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    // Opened directly (not through /appointments): go through the servlet first
    if (request.getAttribute("appointments") == null) {
        response.sendRedirect(request.getContextPath() + "/appointments");
        return;
    }
    @SuppressWarnings("unchecked")
    List<Appointment> appointments = (List<Appointment>) request.getAttribute("appointments");
    String flashSuccess = (String) request.getAttribute("flashSuccess");
    boolean detailsMissing = Boolean.TRUE.equals(request.getAttribute("detailsMissing"));
    String patientName = Web.currentPatientName(request);
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>My appointments - <%= escape(AppConfig.clinicName()) %></title>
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
    <h1>My appointments</h1>

    <% if (flashSuccess != null) { %>
    <p class="success"><%= escape(flashSuccess) %></p>
    <% } %>
    <% if (detailsMissing) { %>
    <p class="warning">Some appointment details (doctor, date or time) could not be loaded right now.</p>
    <% } %>

    <% if (appointments.isEmpty()) { %>
    <p>You have no appointments yet.</p>
    <p class="actions"><a href="<%= ctx %>/doctors">Book your first appointment</a></p>
    <% } else { %>
    <table class="appointments">
        <thead>
        <tr>
            <th>#</th>
            <th>Doctor</th>
            <th>Room</th>
            <th>Date</th>
            <th>Time</th>
            <th>Reason</th>
            <th>Status</th>
            <th>Actions</th>
        </tr>
        </thead>
        <tbody>
        <% for (Appointment a : appointments) {
               String status = a.getStatus() == null ? "" : a.getStatus(); %>
        <tr>
            <td>#<%= a.getAppointmentId() %></td>
            <td><%= escape(a.getDoctorName() != null ? a.getDoctorName() : "-") %></td>
            <td><%= escape(a.getRoom() != null ? a.getRoom() : "-") %></td>
            <td><%= escape(a.getSlotDate() != null ? a.getSlotDate() : "-") %></td>
            <td><%= escape(a.getStartTime() != null ? a.getStartTime() : "-") %></td>
            <td><%= escape(a.getReason() != null ? a.getReason() : "") %></td>
            <td><span class="badge badge-<%= escape(status.toLowerCase()) %>"><%= escape(status) %></span></td>
            <td class="row-actions">
                <% if (a.isConfirmed()) { %>
                <form action="<%= ctx %>/cancel" method="post"
                      onsubmit="return confirm('Cancel appointment #<%= a.getAppointmentId() %>?');">
                    <input type="hidden" name="appointment_id" value="<%= a.getAppointmentId() %>">
                    <button type="submit" class="btn-small btn-danger">Cancel</button>
                </form>
                <form action="<%= ctx %>/reschedule" method="get">
                    <input type="hidden" name="appointment_id" value="<%= a.getAppointmentId() %>">
                    <button type="submit" class="btn-small btn-secondary">Reschedule</button>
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
</main>
</body>
</html>
