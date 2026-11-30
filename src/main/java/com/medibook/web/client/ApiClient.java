package com.medibook.web.client;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;

import java.io.IOException;
import java.lang.reflect.Type;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class ApiClient {
    private ApiClient() {
    }
    private static final String UNAVAILABLE = "This service is temporarily unavailable, please try again";
    private static final String BAD_REPLY = "The service sent an invalid reply";
    private static final Duration TIMEOUT = Duration.ofSeconds(3);
    private static final HttpClient HTTP = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(TIMEOUT).build();
    private static final Gson GSON = new Gson();

    

    public static <T> T get(String url, Type type) throws ApiException {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url)).timeout(TIMEOUT).header("Accept", "application/json").GET().build();

        HttpResponse<String> response;
        try {
            response = HTTP.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new ApiException(503, UNAVAILABLE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ApiException(503, UNAVAILABLE);
        }

        int status = response.statusCode();
        if (status < 200 || status >= 300) throw new ApiException(status, errorMessage(response.body(), status));
        
        try {
            T result = GSON.fromJson(response.body(), type);
            if (result == null) throw new ApiException(502, BAD_REPLY);
            return result;
        } catch (JsonParseException e) {
            throw new ApiException(502, BAD_REPLY);
        }
    }

    private static String errorMessage(String body, int status) {
        try {
            JsonObject json = GSON.fromJson(body, JsonObject.class);
            return json.getAsJsonObject("error").get("message").getAsString();
        } catch (RuntimeException e) {
            return "The request failed (HTTP " + status + ")";
        }
    }
}
