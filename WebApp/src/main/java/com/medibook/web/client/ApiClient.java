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
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(TIMEOUT)
            .build();
    private static final Gson GSON = new Gson();

    public static <T> T get(String url, Type type) throws ApiException {
        return get(url, type, TIMEOUT);
    }

    public static <T> T get(String url, Type type, Duration timeout) throws ApiException {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(timeout)
                .header("Accept", "application/json")
                .GET()
                .build();
        return send(request, type);
    }

    public static <T> T post(String url, Object body, Type type) throws ApiException {
        return post(url, body, type, TIMEOUT);
    }

    public static <T> T post(String url, Object body, Type type, Duration timeout) throws ApiException {
        String json = GSON.toJson(body);
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(timeout)
                .header("Accept", "application/json")
                .header("Content-Type", "application/json; charset=UTF-8")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
                .build();
        return send(request, type);
    }

    public static <T> T put(String url, Object body, Type type) throws ApiException {
        return put(url, body, type, TIMEOUT);
    }

    public static <T> T put(String url, Object body, Type type, Duration timeout) throws ApiException {
        HttpRequest.BodyPublisher publisher = body == null
                ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(GSON.toJson(body), StandardCharsets.UTF_8);
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url))
                .timeout(timeout)
                .header("Accept", "application/json")
                .PUT(publisher);
        if (body != null) {
            builder.header("Content-Type", "application/json; charset=UTF-8");
        }
        return send(builder.build(), type);
    }

    private static <T> T send(HttpRequest request, Type type) throws ApiException {
        HttpResponse<String> response;
        try {
            response = HTTP.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new ApiException(503, "SERVICE_UNAVAILABLE", UNAVAILABLE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ApiException(503, "SERVICE_UNAVAILABLE", UNAVAILABLE);
        }

        int status = response.statusCode();
        if (status < 200 || status >= 300) {
            throw parseApiException(response.body(), status);
        }

        try {
            T result = GSON.fromJson(response.body(), type);
            if (result == null) {
                throw new ApiException(502, BAD_REPLY);
            }
            return result;
        } catch (JsonParseException e) {
            throw new ApiException(502, BAD_REPLY);
        }
    }

    private static ApiException parseApiException(String body, int status) {
        try {
            JsonObject json = GSON.fromJson(body, JsonObject.class);
            JsonObject error = json.getAsJsonObject("error");
            String code = error.has("code") && !error.get("code").isJsonNull()
                    ? error.get("code").getAsString()
                    : null;
            String message = error.get("message").getAsString();
            return new ApiException(status, code, message);
        } catch (RuntimeException e) {
            return new ApiException(status, "The request failed (HTTP " + status + ")");
        }
    }
}
