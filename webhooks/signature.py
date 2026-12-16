import hashlib
import hmac


def sign(secret: str, body: bytes) -> str:
    """Return the hex HMAC-SHA256 of the raw request body."""
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def is_valid_signature(secret: str, body: bytes, header_value: str | None) -> bool:
    """Check the 'X-Signature' header (format: sha256=<hex>) against the body.

    compare_digest is used so the check takes the same time whether the
    first or the last character is wrong (prevents timing attacks).
    """
    if not header_value or not header_value.lower().startswith("sha256="):
        return False
    received = header_value[len("sha256="):]
    expected = sign(secret, body)
    return hmac.compare_digest(received, expected)
