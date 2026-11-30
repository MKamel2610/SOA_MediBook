<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" session="false" %>
<%@ page import="com.medibook.web.config.AppConfig" %>
<%@ page import="static com.medibook.web.util.Web.escape" %>
<%
    String message = (String) request.getAttribute("errorMessage");
    if (message == null) {
        message = "Something went wrong, please try again";
    }
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Error - <%= escape(AppConfig.clinicName()) %></title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header><%= escape(AppConfig.clinicName()) %></header>
<main>
    <h1>Sorry</h1>
    <p class="error"><%= escape(message) %></p>
    <p><a href="<%= request.getContextPath() %>/doctors">Back to doctors</a></p>
</main>
</body>
</html>
