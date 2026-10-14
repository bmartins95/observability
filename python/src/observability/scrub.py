import re

_URL_QUERY = re.compile(r"(https?://[^\s?#\"']+)[?#][^\s\"']*")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_HEX = re.compile(r"\b0x[0-9a-fA-F]{40,}\b")
_BASE58 = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")


def scrub(text: str, limit: int) -> str:
    text = _URL_QUERY.sub(r"\1", text)
    text = _EMAIL.sub("[email]", text)
    text = _HEX.sub("[hex]", text)
    text = _BASE58.sub("[address]", text)
    return text[:limit]
