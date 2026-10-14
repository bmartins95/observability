import functools
import logging
import time
from collections.abc import Callable
from typing import ParamSpec, TypeVar

from observability.context import set_request_id
from observability.errors import report_error
from observability.metrics import metric

logger = logging.getLogger("observability.jobs")

P = ParamSpec("P")
R = TypeVar("R")


def job(name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorate(fn: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(fn)
        def run(*args: P.args, **kwargs: P.kwargs) -> R:
            set_request_id(None)
            started = time.perf_counter()
            logger.info("job_started", extra={"kind": "job", "job": name})
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                metric("JobFailures", Job=name)
                report_error("job", "job_failed", exc, job=name)
                raise
            logger.info(
                "job_finished",
                extra={"kind": "job", "job": name, "duration_ms": round((time.perf_counter() - started) * 1000, 1)},
            )
            return result

        return run

    return decorate
