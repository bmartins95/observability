import re
import uuid
from contextvars import ContextVar
from dataclasses import dataclass

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{8,64}$")

_request_id: ContextVar[str | None] = ContextVar("observability_request_id", default=None)


@dataclass(frozen=True)
class AppIdentity:
    app: str
    stage: str


_identity: AppIdentity | None = None


def set_identity(app: str, stage: str) -> None:
    global _identity
    _identity = AppIdentity(app=app, stage=stage)


def identity() -> AppIdentity | None:
    return _identity


def new_request_id() -> str:
    return uuid.uuid4().hex


def valid_request_id(value: str | None) -> bool:
    return value is not None and _REQUEST_ID_PATTERN.fullmatch(value) is not None


def set_request_id(value: str | None) -> str:
    request_id = value if valid_request_id(value) else new_request_id()
    _request_id.set(request_id)
    return request_id


def current_request_id() -> str | None:
    return _request_id.get()
