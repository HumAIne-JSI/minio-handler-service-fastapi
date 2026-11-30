"""
Custom exceptions for consistent API error handling.
Used to map to appropriate HTTP status codes and user-friendly messages.
"""


class TokenExpiredError(Exception):
    """Raised when the JWT is expired, invalid, or rejected by STS/Keycloak."""

    def __init__(self, message: str = "Token expired or invalid. Please obtain a new token via POST /auth/auth."):
        self.message = message
        super().__init__(self.message)


class RateLimitExceededError(Exception):
    """Raised when the client has exceeded the allowed request rate."""

    def __init__(self, message: str = "Rate limit exceeded. Please try again later."):
        self.message = message
        super().__init__(self.message)


class AuthError(Exception):
    """Raised when authentication fails (e.g. wrong username/password)."""

    def __init__(self, message: str = "Invalid username or password."):
        self.message = message
        super().__init__(self.message)


class ServiceUnavailableError(Exception):
    """Raised when an external service (Keycloak, MinIO STS) is unavailable."""

    def __init__(self, message: str = "Authentication service is temporarily unavailable. Please try again later."):
        self.message = message
        super().__init__(self.message)


class BadRequestError(Exception):
    """Raised for client errors that map to 400."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)
