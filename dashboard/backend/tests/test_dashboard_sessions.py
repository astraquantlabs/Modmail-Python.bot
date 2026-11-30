from dashboard.backend.app.security.sessions import SessionStore


def test_session_store_creates_reads_and_revokes_sessions():
    store = SessionStore(ttl_seconds=300, clock=lambda: 100.0)
    session_id, session = store.create(user_id="123456789012345678")

    assert store.get(session_id).user_id == "123456789012345678"
    assert session.csrf_token
    assert store.revoke(session_id) is True
    assert store.get(session_id) is None


def test_session_store_expires_sessions():
    now = [100.0]
    store = SessionStore(ttl_seconds=10, clock=lambda: now[0])
    session_id, _ = store.create(user_id="123456789012345678")
    now[0] = 111.0

    assert store.get(session_id) is None


def test_session_store_does_not_return_session_for_unknown_id():
    store = SessionStore()

    assert store.get("unknown-session-id") is None
