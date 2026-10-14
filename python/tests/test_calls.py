import logging
from dataclasses import dataclass

import pytest

from observability import configure, track_call


@dataclass
class Response:
    status_code: int


def _names(events: list[dict]) -> list[str]:
    return [event["_aws"]["CloudWatchMetrics"][0]["Metrics"][0]["Name"] for event in events]


def _call_record(caplog) -> logging.LogRecord:
    [record] = [r for r in caplog.records if getattr(r, "kind", None) == "api_call"]
    return record


@pytest.fixture(autouse=True)
def configured():
    configure("datum", "dev")


def test_success_counts_one_call(emf_lines, caplog):
    caplog.set_level(logging.INFO)
    with track_call("coingecko", "prices") as call:
        call.response(Response(200))
    assert _names(emf_lines()) == ["ApiCalls"]
    record = _call_record(caplog)
    assert record.levelno == logging.INFO
    assert record.provider == "coingecko"
    assert record.operation == "prices"
    assert record.status == 200
    assert record.outcome == "ok"
    assert record.duration_ms >= 0


def test_server_error_counts_a_failure(emf_lines, caplog):
    with track_call("coingecko", "prices") as call:
        call.response(Response(503))
    assert _names(emf_lines()) == ["ApiCalls", "ApiFailures"]
    record = _call_record(caplog)
    assert record.levelno == logging.WARNING
    assert record.outcome == "failed"


def test_rate_limit_counts_failure_and_rate_limited(emf_lines, caplog):
    with track_call("zerion", "transactions") as call:
        call.response(Response(429))
    assert _names(emf_lines()) == ["ApiCalls", "ApiFailures", "ApiRateLimited"]
    assert _call_record(caplog).outcome == "rate_limited"


def test_expected_status_is_not_a_failure(emf_lines, caplog):
    caplog.set_level(logging.INFO)
    with track_call("coingecko", "contract", ok_statuses=frozenset({404})) as call:
        call.response(Response(404))
    assert _names(emf_lines()) == ["ApiCalls"]
    assert _call_record(caplog).outcome == "ok"


def test_exception_counts_a_failure_and_is_re_raised(emf_lines, caplog):
    with pytest.raises(ConnectionError):
        with track_call("coingecko", "prices"):
            raise ConnectionError("dropped")
    assert _names(emf_lines()) == ["ApiCalls", "ApiFailures"]
    record = _call_record(caplog)
    assert record.outcome == "error"
    assert record.error == "ConnectionError"
    assert record.status is None


def test_quota_emits_remaining_percent(emf_lines):
    with track_call("zerion", "positions") as call:
        call.response(Response(200))
        call.quota(remaining=150, limit=2000)
    events = emf_lines()
    assert _names(events) == ["ApiCalls", "ApiQuotaRemainingPct"]
    assert events[1]["ApiQuotaRemainingPct"] == 7.5
    assert events[1]["_aws"]["CloudWatchMetrics"][0]["Metrics"][0]["Unit"] == "Percent"


def test_quota_is_clamped_and_ignores_a_zero_limit(emf_lines):
    with track_call("zerion", "positions") as call:
        call.quota(remaining=10, limit=0)
    assert _names(emf_lines()) == ["ApiCalls"]
    with track_call("zerion", "positions") as call:
        call.quota(remaining=3000, limit=2000)
    assert emf_lines()[1]["ApiQuotaRemainingPct"] == 100.0
