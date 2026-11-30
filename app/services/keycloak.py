import requests
from config import Config
from exceptions import AuthError, RateLimitExceededError, ServiceUnavailableError

def get_keycloak_token(username, password):
    """
    Get a keycloak token for the given username and password.
    Raises AuthError, RateLimitExceededError, or ServiceUnavailableError on failure.
    """
    data = {
        "client_id": Config.CLIENT_ID,
        "client_secret": Config.CLIENT_SECRET,
        "grant_type": "password",
        "username": username,
        "password": password,
    }
    try:
        response = requests.post(Config.KEYCLOAK_URL, data=data, timeout=10)
    except requests.RequestException as e:
        raise ServiceUnavailableError(
            "Authentication service is temporarily unavailable. Please try again later."
        ) from e

    if response.status_code == 401:
        raise AuthError("Invalid username or password.")
    if response.status_code == 429:
        raise RateLimitExceededError(
            "Too many login attempts. Please wait a moment and try again."
        )
    if response.status_code >= 500:
        raise ServiceUnavailableError(
            "Authentication service is temporarily unavailable. Please try again later."
        )
    if response.status_code >= 400:
        # Other 4xx (e.g. 400 bad request from Keycloak)
        try:
            body = response.json()
            detail = body.get("error_description") or body.get("error") or response.text
        except Exception:
            detail = response.text or "Bad request."
        raise AuthError(str(detail))

    response.raise_for_status()
    return response.json()["access_token"]
