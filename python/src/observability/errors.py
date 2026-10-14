import logging

from observability.metrics import metric

logger = logging.getLogger("observability.errors")


def report_error(source: str, message: str, exc: BaseException | None = None, **attributes: object) -> None:
    metric("Errors", Source=source)
    logger.error(
        message,
        exc_info=(type(exc), exc, exc.__traceback__) if exc is not None else None,
        extra={"kind": "error", "source": source, **attributes},
    )
