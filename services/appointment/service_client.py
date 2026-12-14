"""Shared helper for calling other MediBook services over HTTP."""

import requests

import config

REQUEST_TIMEOUT = 3


class ServiceError(Exception):
    """An error that maps directly to the project's JSON error format."""

    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.status = status


def unavailable(service):
    return ServiceError("SERVICE_UNAVAILABLE", f"{service} service is unavailable", 503)


def call_service(service, path, *, method="GET", payload=None, success=200, errors=(), fields=()):
    """Call another service.

    - Network error, timeout, or unexpected status  -> 503 SERVICE_UNAVAILABLE
    - Status listed in `errors` (e.g. 404, 409)     -> the other service's error is re-raised as-is
    - Status == `success`                           -> returns {field: value} for `fields`,
                                                       or None when `fields` is empty
    """
    try:
        response = requests.request(
            method,
            config.SERVICE_URLS[service] + path,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as error:
        raise unavailable(service) from error

    if response.status_code not in (success, *errors):
        raise unavailable(service)
    if response.status_code == success and not fields:
        return None

    try:
        body = response.json()
        if response.status_code != success:
            detail = body["error"]
            raise ServiceError(detail["code"], detail["message"], response.status_code)
        return {field: body[field] for field in fields}
    except (ValueError, TypeError, KeyError) as error:
        raise unavailable(service) from error