import asyncio
import logging

import pytest

from observability import RequestIdMiddleware, current_request_id, valid_request_id


def _run(app, scope):
    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(message):
        sent.append(message)

    asyncio.run(RequestIdMiddleware(app)(scope, receive, send))
    return sent


def _http_scope(headers=None):
    return {"type": "http", "method": "GET", "path": "/api/ops", "query_string": b"ids=btc", "headers": headers or []}


async def _ok_app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": current_request_id().encode()})


def _response_id(sent):
    return dict(sent[0]["headers"])[b"x-request-id"].decode()


def test_echoes_a_valid_inbound_id_and_exposes_it_to_the_app():
    sent = _run(_ok_app, _http_scope([(b"x-request-id", b"abcdef12-3456")]))
    assert _response_id(sent) == "abcdef12-3456"
    assert sent[1]["body"] == b"abcdef12-3456"


def test_replaces_an_invalid_inbound_id():
    sent = _run(_ok_app, _http_scope([(b"X-Request-Id", b"bad id")]))
    request_id = _response_id(sent)
    assert request_id != "bad id"
    assert valid_request_id(request_id)


def test_makes_an_id_when_none_is_sent():
    assert valid_request_id(_response_id(_run(_ok_app, _http_scope())))


def test_logs_one_access_line_without_the_query(caplog):
    caplog.set_level(logging.INFO)
    _run(_ok_app, _http_scope())
    [record] = [r for r in caplog.records if getattr(r, "kind", None) == "request"]
    assert record.method == "GET"
    assert record.path == "/api/ops"
    assert record.status == 200
    assert record.duration_ms >= 0
    assert "btc" not in str(vars(record))


def test_logs_even_when_the_app_raises(caplog):
    caplog.set_level(logging.INFO)

    async def failing(scope, receive, send):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        _run(failing, _http_scope())
    [record] = [r for r in caplog.records if getattr(r, "kind", None) == "request"]
    assert record.status is None


def test_passes_other_scopes_through():
    seen = []

    async def lifespan_app(scope, receive, send):
        seen.append(scope["type"])

    _run(lifespan_app, {"type": "lifespan"})
    assert seen == ["lifespan"]
