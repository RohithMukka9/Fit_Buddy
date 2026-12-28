import logging
import os

import requests


class RedactRevocationURL(logging.Filter):
    def filter(self, record):
        # Oura's revocation endpoint requires a query parameter. urllib3 can
        # include the outgoing path in debug logs.
        if isinstance(record.args, tuple) and any(
            isinstance(arg, str) and "/oauth/revoke?" in arg for arg in record.args
        ):
            record.args = tuple(
                arg.partition("?")[0] if isinstance(arg, str) and "/oauth/revoke?" in arg else arg
                for arg in record.args
            )
        return True


logging.getLogger("urllib3.connectionpool").addFilter(RedactRevocationURL())


class WearableConfigError(RuntimeError):
    pass


class WearableProviderError(RuntimeError):
    pass


class WearablePermissionError(WearableProviderError):
    pass


class WearableRateLimitError(WearableProviderError):
    pass


def required_env(name):
    value = os.getenv(name)
    if not value:
        raise WearableConfigError(f"{name} is not configured")
    return value


def request(method, url, **kwargs):
    # Never include a request URL, response body or upstream exception in errors.
    try:
        response = requests.request(
            method, url, timeout=25, allow_redirects=False, **kwargs
        )
    except requests.RequestException:
        raise WearableProviderError("Wearable service unavailable. Try again later.") from None

    if response.status_code == 429:
        raise WearableRateLimitError("Wearable rate limit reached. Try again later.")
    return response


def json_response(response, message):
    if response.status_code == 403:
        raise WearablePermissionError(message)
    if 200 <= response.status_code < 300:
        try:
            payload = response.json()
        except ValueError:
            raise WearableProviderError(message) from None
        if isinstance(payload, (dict, list)):
            return payload
    raise WearableProviderError(message)


def request_token(url, data, label, headers=None):
    response = request("POST", url, data=data, headers=headers)
    message = f"{label} authorization failed. Please reconnect."
    payload = json_response(response, message)
    if not isinstance(payload, dict) or not isinstance(payload.get("access_token"), str):
        raise WearableProviderError(message)
    if not payload["access_token"]:
        raise WearableProviderError(message)
    if payload.get("refresh_token") is not None and not isinstance(payload["refresh_token"], str):
        raise WearableProviderError(message)
    scope = payload.get("scope")
    if isinstance(scope, list) and all(isinstance(value, str) for value in scope):
        payload["scope"] = " ".join(scope)
    elif scope is not None and not isinstance(scope, str):
        raise WearableProviderError(message)
    return payload
