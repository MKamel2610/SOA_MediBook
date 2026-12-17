<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="com.medibook.web.model.Doctor, com.medibook.web.model.Slot, com.medibook.web.model.Quote" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    if (request.getAttribute("quote") == null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    Doctor doctor = (Doctor) request.getAttribute("doctor");
    Slot slot = (Slot) request.getAttribute("slot");
    Quote quote = (Quote) request.getAttribute("quote");
    String plan = quote.getInsurancePlan() == null ? "No insurance" : quote.getInsurancePlan();
    String patientName = Web.currentPatientName(request);
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Book appointment - <%= escape(AppConfig.clinicName()) %></title>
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
    <p><a href="<%= request.getContextPath() %>/slots?doctor_id=<%= doctor.getDoctorId() %>">&larr; Back to slots</a></p>
    <h1>Confirm your booking</h1>

    <h2>Appointment</h2>
    <table class="summary">
        <tr><th>Doctor</th><td><%= escape(doctor.getName()) %></td></tr>
        <tr><th>Specialty</th><td><%= escape(doctor.getSpecialty()) %></td></tr>
        <tr><th>Room</th><td><%= escape(doctor.getRoom()) %></td></tr>
        <tr><th>Date</th><td><%= escape(slot.getSlotDate()) %></td></tr>
        <tr><th>Time</th><td><%= escape(slot.getStartTime()) %></td></tr>
    </table>

    <h2>Price</h2>
    <table class="summary">
        <tr><th>Consultation fee</th><td><%= escape(quote.getConsultationFee()) %></td></tr>
        <tr><th>Loyalty discount</th><td>- <%= escape(quote.getLoyaltyDiscount()) %></td></tr>
        <tr><th>Insurance (<%= escape(plan) %>)</th><td>- <%= escape(quote.getInsuranceCovered()) %></td></tr>
        <tr><th>Booking fee</th><td><%= escape(quote.getBookingFee()) %></td></tr>
        <tr class="total"><th>Total to pay</th><td><%= escape(quote.getTotal()) %></td></tr>
    </table>

    <form action="<%= request.getContextPath() %>/book" method="post" class="book-form">
        <input type="hidden" name="doctor_id" value="<%= doctor.getDoctorId() %>">
        <input type="hidden" name="slot_id" value="<%= slot.getSlotId() %>">
        <label for="reason">Reason for the visit</label>
        <textarea id="reason" name="reason" rows="3" maxlength="255" required></textarea>
        <button type="submit">Confirm booking</button>
    </form>
</main>
</body>
</html>
