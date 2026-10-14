from observability import current_request_id, new_request_id, set_request_id, valid_request_id


def test_valid_request_id_accepts_uuid_and_hex():
    assert valid_request_id("3f2a9c1e-77b0-4d0e-9a51-5b2f8f0c1d2e")
    assert valid_request_id(new_request_id())


def test_valid_request_id_rejects_bad_values():
    assert not valid_request_id(None)
    assert not valid_request_id("short")
    assert not valid_request_id("a" * 65)
    assert not valid_request_id("abc def ghi")
    assert not valid_request_id("id\nforged-log-line")


def test_set_request_id_keeps_a_valid_inbound_id():
    assert set_request_id("abcdef12-3456") == "abcdef12-3456"
    assert current_request_id() == "abcdef12-3456"


def test_set_request_id_replaces_an_invalid_inbound_id():
    request_id = set_request_id("<script>")
    assert request_id != "<script>"
    assert valid_request_id(request_id)
    assert current_request_id() == request_id


def test_set_request_id_makes_one_when_missing():
    assert valid_request_id(set_request_id(None))


def test_no_request_id_by_default():
    assert current_request_id() is None
