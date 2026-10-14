from observability import NAMESPACE, configure, metric, set_request_id


def test_writes_an_emf_line_with_app_and_stage(emf_lines):
    configure("datum", "dev")
    set_request_id("req-12345678")
    metric("ApiCalls", Provider="coingecko")
    [event] = emf_lines()
    directive = event["_aws"]["CloudWatchMetrics"][0]
    assert directive["Namespace"] == NAMESPACE
    assert directive["Dimensions"] == [["App", "Stage", "Provider"]]
    assert directive["Metrics"] == [{"Name": "ApiCalls", "Unit": "Count"}]
    assert event["App"] == "datum"
    assert event["Stage"] == "dev"
    assert event["Provider"] == "coingecko"
    assert event["ApiCalls"] == 1.0
    assert event["request_id"] == "req-12345678"
    assert isinstance(event["_aws"]["Timestamp"], int)


def test_value_and_unit(emf_lines):
    configure("datum", "dev")
    metric("ApiQuotaRemainingPct", 42.5, "Percent", Provider="zerion")
    [event] = emf_lines()
    assert event["ApiQuotaRemainingPct"] == 42.5
    assert event["_aws"]["CloudWatchMetrics"][0]["Metrics"][0]["Unit"] == "Percent"
    assert "request_id" not in event


def test_does_nothing_before_configure(emf_lines):
    metric("ApiCalls", Provider="coingecko")
    assert emf_lines() == []
