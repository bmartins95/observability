import io
import json
import logging
import sys

from observability import JsonFormatter, configure, set_request_id


def _record(**extra) -> logging.LogRecord:
    record = logging.LogRecord("app.module", logging.WARNING, __file__, 1, "sync %s", ("failed",), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_formats_a_record_as_one_json_line():
    configure("datum", "dev")
    set_request_id("req-12345678")
    event = json.loads(JsonFormatter().format(_record(provider="coingecko")))
    assert event["message"] == "sync failed"
    assert event["severity"] == "WARNING"
    assert event["logger"] == "app.module"
    assert event["kind"] == "log"
    assert event["app"] == "datum"
    assert event["stage"] == "dev"
    assert event["request_id"] == "req-12345678"
    assert event["provider"] == "coingecko"
    assert event["timestamp"].endswith("+00:00")


def test_extra_kind_overrides_the_default():
    event = json.loads(JsonFormatter().format(_record(kind="api_call")))
    assert event["kind"] == "api_call"


def test_leaves_out_identity_and_request_id_when_unset():
    event = json.loads(JsonFormatter().format(_record()))
    assert "app" not in event
    assert "request_id" not in event


def test_includes_the_exception():
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "failed", (), sys.exc_info())
    event = json.loads(JsonFormatter().format(record))
    assert "RuntimeError: boom" in event["exception"]


def test_serialises_values_json_cannot():
    event = json.loads(JsonFormatter().format(_record(when={1, 2})))
    assert event["when"] == "{1, 2}"


def test_configure_formats_existing_root_handlers():
    root = logging.getLogger()
    stream = io.StringIO()
    root.handlers = [logging.StreamHandler(stream)]
    configure("datum", "prod", logging.DEBUG)
    logging.getLogger("t").debug("hello")
    assert root.level == logging.DEBUG
    assert json.loads(stream.getvalue())["message"] == "hello"


def test_configure_adds_a_stdout_handler_when_there_is_none(capsys):
    logging.getLogger().handlers = []
    configure("datum", "dev")
    logging.getLogger("t").info("hi")
    assert json.loads(capsys.readouterr().out)["stage"] == "dev"
