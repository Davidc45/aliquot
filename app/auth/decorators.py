from functools import wraps

from flask import current_app, request

from app.errors import AuthError


def require_api_key(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        provided_key = request.headers.get("X-API-Key")
        expected_key = current_app.config["API_KEY"]

        if not provided_key or provided_key != expected_key:
            raise AuthError("Missing or invalid API key.")

        return view_func(*args, **kwargs)
    return wrapper
