class DomainError(Exception):
    """Something the caller did wrong, described well enough to show a user.

    Every failure the API returns comes through one of these, so the HTTP layer
    never has to guess a status code from an exception type it does not own.
    """

    status = 400
    code = "invalid_request"

    def __init__(self, message: str, *, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.field = field

    def as_payload(self) -> dict[str, str]:
        payload = {"code": self.code, "message": self.message}
        if self.field:
            payload["field"] = self.field
        return payload


class NotFound(DomainError):
    status = 404
    code = "not_found"


class NotAllowed(DomainError):
    """The caller is signed in but this is not theirs to do."""

    status = 403
    code = "not_allowed"


class Conflict(DomainError):
    """The request is valid but the current state will not accept it.

    An illegal workflow move, or finishing a parent with work still open inside
    it, both land here.
    """

    status = 409
    code = "conflict"


class Invalid(DomainError):
    status = 422
    code = "invalid"


class TooManyAttempts(DomainError):
    """The caller is going too fast and has been asked to wait."""

    status = 429
    code = "too_many_attempts"
