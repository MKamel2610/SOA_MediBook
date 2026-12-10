"""Helper for calling other services (timeout 3, 503 on failure)."""
import requests

import config

TIMEOUT = 3


class ServiceError(Exception):
    """Another service is down, too slow, or answered badly -> 503."""

    def __init__(self, service, message=None):
        self.code = "SERVICE_UNAVAILABLE"
        self.status = 503
        self.message = message or f"{service} service is unavailable"
        super().__init__(self.message)


def call_service(service, path, method="GET", json=None, params=None):
    """Return (status_code, json_body). Down/timeout/5xx/non-JSON raise ServiceError."""
    try:
        response = requests.request(
            method,
            config.SERVICE_URLS[service] + path,
            json=json,
            params=params,
            timeout=TIMEOUT,
        )
    except (requests.ConnectionError, requests.Timeout):
        raise ServiceError(service)

    if response.status_code >= 500:
        raise ServiceError(service)
    try:
        return response.status_code, response.json()
    except ValueError:
        raise ServiceError(service, f"{service} service returned an invalid reply")
