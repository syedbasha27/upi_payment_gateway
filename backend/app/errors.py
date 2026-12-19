class EasyPayError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class Unauthorized(EasyPayError):
    status_code = 401
    code = "unauthorized"


class Forbidden(EasyPayError):
    status_code = 403
    code = "forbidden"


class NotFound(EasyPayError):
    status_code = 404
    code = "not_found"


class Conflict(EasyPayError):
    status_code = 409
    code = "conflict"


class ValidationFailed(EasyPayError):
    status_code = 422
    code = "validation_failed"
