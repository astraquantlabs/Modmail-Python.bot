from dashboard.backend.app.security.csrf import verify_csrf_token


def test_csrf_token_matches_only_exact_session_token():
    assert verify_csrf_token("expected-token", "expected-token") is True
    assert verify_csrf_token("expected-token", "different-token") is False


def test_csrf_token_rejects_missing_values():
    assert verify_csrf_token("expected-token", None) is False
    assert verify_csrf_token(None, "supplied-token") is False
    assert verify_csrf_token("", "") is False
