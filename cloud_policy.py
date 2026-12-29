"""Cloud failure classification and cancellation at the final write boundary."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests


class CloudError(Exception):
    def __init__(self, message, *, transient=False, retry_after=0, code=None):
        super().__init__(message)
        self.code = code
        self.transient = transient
        self.retry_after = retry_after

    @classmethod
    def from_status(cls, code, response):
        transient = str(code) in {"408", "429", "500", "502", "503", "504"}
        header = response.headers.get("Retry-After")
        delay = 0
        if isinstance(header, str):
            try:
                delay = max(0, int(header))
            except ValueError:
                try:
                    deadline = parsedate_to_datetime(header)
                    delay = max(0, (deadline - datetime.now(timezone.utc)).total_seconds())
                except (TypeError, ValueError, OverflowError):
                    pass
        return cls(f"Cloud request rejected (code {code})",
                   transient=transient, retry_after=delay, code=str(code))

    @classmethod
    def from_request(cls, error):
        # Requests exception messages may include device settings in the URL.
        if error.response is not None:
            return cls.from_status(error.response.status_code, error.response)
        transient = isinstance(error, (requests.Timeout, requests.ConnectionError))
        if isinstance(error, requests.exceptions.SSLError):
            transient = False
        return cls(type(error).__name__, transient=transient)


class CommandCancelled(Exception):
    """The command was superseded or writes were suspended."""


_guard = ContextVar("cloud_write_allowed", default=None)


@contextmanager
def guard_writes(allowed):
    token = _guard.set(allowed)
    try:
        check_write()
        yield
    finally:
        _guard.reset(token)


def check_write():
    allowed = _guard.get()
    if allowed is not None and not allowed():
        raise CommandCancelled("Command cancelled before sending")
