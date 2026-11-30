import pytest

from dashboard.backend.app.security.oauth import OAuthStateError, OAuthStateStore


def test_oauth_state_is_single_use_and_bound_to_the_login_attempt():
    store = OAuthStateStore(ttl_seconds=60, clock=lambda: 100.0)
    state = store.issue()

    assert store.consume(state) is True
    assert store.consume(state) is False


def test_oauth_state_rejects_unknown_and_expired_values():
    now = [100.0]
    store = OAuthStateStore(ttl_seconds=10, clock=lambda: now[0])
    state = store.issue()
    now[0] = 111.0

    assert store.consume(state) is False
    assert store.consume("not-a-valid-state") is False


def test_oauth_state_rejects_empty_state():
    store = OAuthStateStore()

    with pytest.raises(OAuthStateError):
        store.consume("")
