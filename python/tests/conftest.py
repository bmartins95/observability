import json
import logging

import pytest

from observability import context


@pytest.fixture(autouse=True)
def reset_state():
    token = context._request_id.set(None)
    context._identity = None
    root = logging.getLogger()
    handlers = list(root.handlers)
    level = root.level
    yield
    context._request_id.reset(token)
    context._identity = None
    root.handlers = handlers
    root.setLevel(level)


@pytest.fixture
def emf_lines(capsys):
    def read() -> list[dict]:
        out = capsys.readouterr().out
        return [event for event in (json.loads(line) for line in out.splitlines() if line.startswith("{")) if "_aws" in event]

    return read
