import json
import sys
import time

from observability.context import current_request_id, identity

NAMESPACE = "Observability"


def metric(name: str, value: float = 1.0, unit: str = "Count", **dimensions: str) -> None:
    app = identity()
    if app is None:
        return
    all_dimensions = {"App": app.app, "Stage": app.stage, **dimensions}
    event: dict[str, object] = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": NAMESPACE,
                    "Dimensions": [list(all_dimensions)],
                    "Metrics": [{"Name": name, "Unit": unit}],
                }
            ],
        },
        **all_dimensions,
        name: value,
    }
    request_id = current_request_id()
    if request_id is not None:
        event["request_id"] = request_id
    # EMF lines must reach stdout untouched; a logging formatter would wrap them.
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()
