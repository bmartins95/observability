import json
import logging
import sys
from datetime import datetime, timezone

from observability.context import current_request_id, identity, set_identity

_STANDARD_ATTRS = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "kind": "log",
        }
        app = identity()
        if app is not None:
            event["app"] = app.app
            event["stage"] = app.stage
        request_id = current_request_id()
        if request_id is not None:
            event["request_id"] = request_id
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS:
                event[key] = value
        if record.exc_info:
            event["exception"] = self.formatException(record.exc_info)
        return json.dumps(event, default=str, ensure_ascii=False)


def configure(app: str, stage: str, level: int = logging.INFO) -> None:
    set_identity(app, stage)
    root = logging.getLogger()
    root.setLevel(level)
    # Lambda's runtime installs its own root handler; reusing it keeps the
    # runtime's stdout framing while every line becomes one JSON object.
    if not root.handlers:
        root.addHandler(logging.StreamHandler(sys.stdout))
    for handler in root.handlers:
        handler.setFormatter(JsonFormatter())
