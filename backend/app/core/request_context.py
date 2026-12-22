"""Per-request correlation ID, available to every log line of that request."""

import re
import uuid
from contextvars import ContextVar

request_id: ContextVar[str | None] = ContextVar("dcms_request_id", default=None)
_ACCEPTED = re.compile(r"[A-Za-z0-9-]{8,64}")


def choose_request_id(incoming: str | None) -> str:
    """Keep a well-formed caller ID; anything else could inject data into logs."""
    return incoming if incoming and _ACCEPTED.fullmatch(incoming) else uuid.uuid4().hex
