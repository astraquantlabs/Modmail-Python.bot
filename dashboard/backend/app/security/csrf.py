"""CSRF token comparison helpers."""
from __future__ import annotations

import hmac


def verify_csrf_token(expected: str | None, supplied: str | None) -> bool:
    """Compare a session-bound CSRF token without leaking comparison timing."""
    if not isinstance(expected, str) or not isinstance(supplied, str):
        return False
    if not expected or not supplied:
        return False
    return hmac.compare_digest(expected, supplied)
