<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="com.medibook.web.model.BookingConfirmation, com.medibook.web.model.Doctor, com.medibook.web.model.Slot" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    BookingConfirmation booking = (BookingConfirmation) request.getAttribute("booking");
    if (booking == null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    Doctor doctor = booking.getDoctor();
    Slot slot = booking.getSlot();
    BookingConfirmation.InvoiceSummary invoice = booking.getInvoice();
    String patientName = Web.currentPatientName(request);
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Booking confirmed - <%= escape(AppConfig.clinicName()) %></title>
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
    <h1>Booking confirmed</h1>

    <% if (booking.isNotificationSent()) { %>
    <p class="success">Notification status: <%= escape(booking.getNotification()) %> &mdash; confirmation email and SMS have been sent.</p>
    <% } else { %>
    <p class="warning">Notification status: <%= escape(booking.getNotification()) %> &mdash; your appointment is confirmed, but the confirmation message could not be delivered.</p>
    <% } %>

    <h2>Appointment details</h2>
    <table class="summary">
        <tr><th>Appointment number</th><td>#<%= booking.getAppointmentId() %></td></tr>
        <tr><th>Status</th><td><%= escape(booking.getStatus()) %></td></tr>
        <tr><th>Doctor</th><td><%= escape(doctor != null ? doctor.getName() : "-") %></td></tr>
        <tr><th>Room</th><td><%= escape(doctor != null ? doctor.getRoom() : "-") %></td></tr>
        <tr><th>Date</th><td><%= escape(slot != null ? slot.getSlotDate() : "-") %></td></tr>
        <tr><th>Time</th><td><%= escape(slot != null ? slot.getStartTime() : "-") %></td></tr>
    </table>

    <h2>Payment summary</h2>
    <table class="summary">
        <tr><th>Insurance covered</th><td>- <%= escape(invoice != null ? invoice.getFormattedInsuranceCovered() : "0.00 EGP") %></td></tr>
        <tr><th>Booking fee</th><td><%= escape(invoice != null ? invoice.getFormattedBookingFee() : "0.00 EGP") %></td></tr>
        <tr class="total"><th>Total to pay</th><td><%= escape(invoice != null ? invoice.getFormattedTotal() : "0.00 EGP") %></td></tr>
    </table>

    <p class="actions"><a href="<%= request.getContextPath() %>/doctors">&larr; Book another appointment</a></p>
</main>
</body>
</html>
