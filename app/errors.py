class APIError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message, code=None, status_code=None, details=None):
        super().__init__(message)
        self.message = message
        self.details = details
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code

    def to_dict(self):
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


class ValidationError(APIError):
    status_code = 422
    code = "VALIDATION_ERROR"


class NotFoundError(APIError):
    status_code = 404
    code = "NOT_FOUND"


class AuthError(APIError):
    status_code = 401
    code = "AUTH_REQUIRED"


class ConflictError(APIError):
    status_code = 409
    code = "CONFLICT"


class IllegalTransitionError(APIError):
    status_code = 409
    code = "ILLEGAL_TRANSITION"
