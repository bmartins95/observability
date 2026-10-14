import pytest

from observability import hash_user, scrub


def test_hash_user_is_stable_and_keyed():
    first = hash_user("user-1", "key-a")
    assert first == hash_user("user-1", "key-a")
    assert len(first) == 32
    assert first != hash_user("user-1", "key-b")
    assert first != hash_user("user-2", "key-a")
    assert "user-1" not in first


def test_hash_user_refuses_an_empty_key():
    with pytest.raises(ValueError):
        hash_user("user-1", "")


def test_scrub_drops_query_strings_and_fragments():
    text = "GET https://api.example.com/v1/prices?ids=btc,eth#top failed"
    assert scrub(text, 500) == "GET https://api.example.com/v1/prices failed"


def test_scrub_masks_emails_and_addresses():
    text = (
        "user ana@example.com wallet 0x52908400098527886E0F7030069857D2E4169EE7 "
        "sol 7EcDhSYGxXyscszYEp35KHN8vvw3svAuLKTzXwCFLtV"
    )
    assert scrub(text, 500) == "user [email] wallet [hex] sol [address]"


def test_scrub_masks_transaction_hashes():
    tx = "0x" + "ab" * 32
    assert scrub(f"tx {tx} reverted", 500) == "tx [hex] reverted"


def test_scrub_keeps_ordinary_text_and_truncates():
    assert scrub("TypeError: cannot read properties of undefined", 9) == "TypeError"
