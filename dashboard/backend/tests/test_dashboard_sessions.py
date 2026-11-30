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


def test_session_id_is_signed_and_tampering_is_rejected():
    store = SessionStore(
        session_secret="session-secret-material-that-is-long-enough",
        csrf_secret="csrf-secret-material-that-is-long-enough",
    )
    session_id, _ = store.create(user_id="123456789012345678")

    assert store.get(session_id) is not None
    assert store.get(session_id + "tampered") is None


def test_csrf_token_is_bound_to_the_signed_session():
    store = SessionStore(
        session_secret="session-secret-material-that-is-long-enough",
        csrf_secret="csrf-secret-material-that-is-long-enough",
    )
    first_id, first = store.create(user_id="123456789012345678")
    second_id, second = store.create(user_id="123456789012345678")

    assert first_id != second_id
    assert first.csrf_token != second.csrf_token
    assert len(first.csrf_token) == 64
