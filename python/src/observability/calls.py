import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol

from observability.metrics import metric

logger = logging.getLogger("observability.calls")


class HasStatus(Protocol):
    status_code: int


class Call:
    def __init__(self, ok_statuses: frozenset[int]) -> None:
        self._ok_statuses = ok_statuses
        self.status: int | None = None
        self.quota_remaining_pct: float | None = None

    def response(self, response: HasStatus) -> None:
        self.status = response.status_code

    def quota(self, remaining: float, limit: float) -> None:
        if limit > 0:
            self.quota_remaining_pct = max(0.0, min(100.0, remaining / limit * 100))

    def outcome(self, error: str | None) -> str:
        if error is not None:
            return "error"
        if self.status == 429:
            return "rate_limited"
        if self.status is not None and self.status >= 400 and self.status not in self._ok_statuses:
            return "failed"
        return "ok"


def _record(provider: str, operation: str, call: Call, error: str | None, duration_ms: float) -> None:
    outcome = call.outcome(error)
    metric("ApiCalls", Provider=provider)
    if outcome != "ok":
        metric("ApiFailures", Provider=provider)
    if outcome == "rate_limited":
        metric("ApiRateLimited", Provider=provider)
    if call.quota_remaining_pct is not None:
        metric("ApiQuotaRemainingPct", call.quota_remaining_pct, "Percent", Provider=provider)
    logger.log(
        logging.INFO if outcome == "ok" else logging.WARNING,
        "api_call",
        extra={
            "kind": "api_call",
            "provider": provider,
            "operation": operation,
            "status": call.status,
            "outcome": outcome,
            "error": error,
            "duration_ms": round(duration_ms, 1),
        },
    )


@contextmanager
def track_call(provider: str, operation: str, ok_statuses: frozenset[int] = frozenset()) -> Iterator[Call]:
    call = Call(ok_statuses)
    started = time.perf_counter()
    error: str | None = None
    try:
        yield call
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        _record(provider, operation, call, error, (time.perf_counter() - started) * 1000)
