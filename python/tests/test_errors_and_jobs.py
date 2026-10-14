import logging

import pytest

from observability import configure, current_request_id, job, report_error, valid_request_id


@pytest.fixture(autouse=True)
def configured():
    configure("datum", "dev")


def _names(events: list[dict]) -> list[str]:
    return [event["_aws"]["CloudWatchMetrics"][0]["Metrics"][0]["Name"] for event in events]


def test_report_error_counts_and_logs(emf_lines, caplog):
    try:
        raise ValueError("bad")
    except ValueError as exc:
        report_error("backend", "unhandled_exception", exc, path="/api/ops")
    [event] = emf_lines()
    assert event["Errors"] == 1.0
    assert event["Source"] == "backend"
    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert record.kind == "error"
    assert record.source == "backend"
    assert record.path == "/api/ops"
    assert record.exc_info[0] is ValueError


def test_report_error_without_exception(emf_lines, caplog):
    report_error("web", "client_error", route="/wallet")
    assert emf_lines()[0]["Source"] == "web"
    assert caplog.records[0].exc_info is None


def test_job_logs_start_and_finish_with_its_own_request_id(emf_lines, caplog):
    caplog.set_level(logging.INFO)
    seen: list[str | None] = []

    @job("scheduled_sync")
    def run(value: int) -> int:
        seen.append(current_request_id())
        return value * 2

    assert run(21) == 42
    assert valid_request_id(seen[0])
    assert [r.getMessage() for r in caplog.records] == ["job_started", "job_finished"]
    assert all(r.job == "scheduled_sync" for r in caplog.records)
    assert caplog.records[1].duration_ms >= 0
    assert emf_lines() == []
    assert run.__name__ == "run"


def test_job_failure_counts_and_re_raises(emf_lines, caplog):
    @job("scheduled_sync")
    def run() -> None:
        raise RuntimeError("db down")

    with pytest.raises(RuntimeError):
        run()
    events = emf_lines()
    assert _names(events) == ["JobFailures", "Errors"]
    assert events[0]["Job"] == "scheduled_sync"
    assert events[1]["Source"] == "job"
    failed = [r for r in caplog.records if r.getMessage() == "job_failed"]
    assert failed[0].job == "scheduled_sync"
