<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="java.util.List, java.util.Map" %>
<%@ page import="com.medibook.web.model.Appointment, com.medibook.web.model.Slot" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    // Opened directly (not through /reschedule): go back to the list
    if (request.getAttribute("slotsByDate") == null) {
        response.sendRedirect(request.getContextPath() + "/appointments");
        return;
    }
    Appointment appointment = (Appointment) request.getAttribute("appointment");
    @SuppressWarnings("unchecked")
    Map<String, List<Slot>> slotsByDate = (Map<String, List<Slot>>) request.getAttribute("slotsByDate");
    String patientName = Web.currentPatientName(request);
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Reschedule - <%= escape(AppConfig.clinicName()) %></title>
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
    <p><a href="<%= ctx %>/appointments">&larr; Back to my appointments</a></p>
    <h1>Reschedule appointment #<%= appointment.getAppointmentId() %></h1>
    <p>
        <strong><%= escape(appointment.getDoctorName() != null ? appointment.getDoctorName() : "-") %></strong>,
        room <%= escape(appointment.getRoom() != null ? appointment.getRoom() : "-") %><br>
        Current time: <%= escape(appointment.getSlotDate() != null ? appointment.getSlotDate() : "-") %>
        <%= escape(appointment.getStartTime() != null ? appointment.getStartTime() : "") %>
    </p>
    <p class="hint">You can only move the appointment to another slot of the same doctor. The price does not change.</p>

    <% if (slotsByDate.isEmpty()) { %>
    <p class="warning">This doctor has no other available slots right now.</p>
    <% } else { %>
    <form action="<%= ctx %>/reschedule" method="post" class="book-form">
        <input type="hidden" name="appointment_id" value="<%= appointment.getAppointmentId() %>">
        <% for (Map.Entry<String, List<Slot>> day : slotsByDate.entrySet()) { %>
        <h2><%= escape(day.getKey()) %></h2>
        <div class="slot-choices">
            <% for (Slot slot : day.getValue()) { %>
            <label class="slot-choice">
                <input type="radio" name="new_slot_id" value="<%= slot.getSlotId() %>" required>
                <%= escape(slot.getStartTime()) %>
            </label>
            <% } %>
        </div>
        <% } %>
        <button type="submit">Confirm new time</button>
    </form>
    <% } %>
</main>
</body>
</html>
