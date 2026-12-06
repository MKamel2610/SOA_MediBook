<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    if (Web.isLoggedIn(request)) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    String errorMessage = (String) request.getAttribute("errorMessage");
    String name = (String) request.getAttribute("name");
    String email = (String) request.getAttribute("email");
    String phone = (String) request.getAttribute("phone");
    String selectedPlan = (String) request.getAttribute("insurancePlanCode");
    if (name == null) name = "";
    if (email == null) email = "";
    if (phone == null) phone = "";
    if (selectedPlan == null) selectedPlan = "";
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Register - <%= escape(AppConfig.clinicName()) %></title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header>
    <span><%= escape(AppConfig.clinicName()) %></span>
</header>
<main>
    <div class="auth-card">
        <h1>Patient registration</h1>

        <% if (errorMessage != null) { %>
        <p class="error"><%= escape(errorMessage) %></p>
        <% } %>

        <form action="<%= request.getContextPath() %>/register" method="post">
            <div class="form-group">
                <label for="name">Full name</label>
                <input id="name" name="name" type="text" maxlength="100" required value="<%= escape(name) %>">
            </div>

            <div class="form-group">
                <label for="email">Email</label>
                <input id="email" name="email" type="email" maxlength="100" required value="<%= escape(email) %>">
            </div>

            <div class="form-group">
                <label for="phone">Phone</label>
                <input id="phone" name="phone" type="tel" maxlength="20" required
                       placeholder="01012345678" value="<%= escape(phone) %>">
                <small class="hint">11 digits starting with 01</small>
            </div>

            <div class="form-group">
                <label for="password">Password</label>
                <input id="password" name="password" type="password" minlength="6" required>
                <small class="hint">At least 6 characters</small>
            </div>

            <div class="form-group">
                <label for="insurance_plan_code">Insurance plan</label>
                <select id="insurance_plan_code" name="insurance_plan_code">
                    <option value="" <%= selectedPlan.isEmpty() ? "selected" : "" %>>None (No Insurance)</option>
                    <option value="BASIC" <%= "BASIC".equalsIgnoreCase(selectedPlan) ? "selected" : "" %>>BASIC - Basic Health (50%, cap 200 EGP)</option>
                    <option value="GOLD" <%= "GOLD".equalsIgnoreCase(selectedPlan) ? "selected" : "" %>>GOLD - Gold Care (80%, cap 500 EGP)</option>
                    <option value="STAFF" <%= "STAFF".equalsIgnoreCase(selectedPlan) ? "selected" : "" %>>STAFF - University Staff (100%, cap 300 EGP)</option>
                </select>
            </div>

            <button class="btn" type="submit">Create account</button>
        </form>

        <p class="auth-switch">
            Already have an account?
            <a href="<%= request.getContextPath() %>/login">Log in</a>
        </p>
    </div>
</main>
</body>
</html>
