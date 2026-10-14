import hashlib
import hmac


def hash_user(user_id: str, key: str) -> str:
    if not key:
        raise ValueError("hash_user needs a non-empty key")
    return hmac.new(key.encode(), user_id.encode(), hashlib.sha256).hexdigest()[:32]
