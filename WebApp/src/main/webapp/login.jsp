<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="com.medibook.web.config.AppConfig, com.medibook.web.util.Web" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    if (Web.isLoggedIn(request)) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    String errorMessage = (String) request.getAttribute("errorMessage");
    String email = (String) request.getAttribute("email");
    if (email == null) email = "";
    boolean registered = "1".equals(request.getParameter("registered"));
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Login - <%= escape(AppConfig.clinicName()) %></title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header>
    <span><%= escape(AppConfig.clinicName()) %></span>
</header>
<main>
    <div class="auth-card">
        <h1>Patient login</h1>

        <% if (registered) { %>
        <p class="success">Registration successful! Please log in.</p>
        <% } %>

        <% if (errorMessage != null) { %>
        <p class="error"><%= escape(errorMessage) %></p>
        <% } %>

        <form action="<%= request.getContextPath() %>/login" method="post">
            <div class="form-group">
                <label for="email">Email</label>
                <input id="email" name="email" type="email" maxlength="100" required value="<%= escape(email) %>">
            </div>

            <div class="form-group">
                <label for="password">Password</label>
                <input id="password" name="password" type="password" required>
            </div>

            <button class="btn" type="submit">Log in</button>
        </form>

        <p class="auth-switch">
            Need an account?
            <a href="<%= request.getContextPath() %>/register">Register</a>
        </p>
    </div>
</main>
</body>
</html>
