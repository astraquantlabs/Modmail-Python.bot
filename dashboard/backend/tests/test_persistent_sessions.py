from dashboard.backend.app.security.sessions import SQLiteSessionStore


def test_sessions_survive_store_recreation_without_storing_access_token_in_plaintext(tmp_path):
    database = tmp_path / "sessions.sqlite3"
    first = SQLiteSessionStore(
        database,
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    )
    session_id, created = first.create(
        "123456789012345678",
        access_token="discord-oauth-access-token",
        username="Test User",
        avatar="avatar-hash",
    )

    raw_database = database.read_bytes()
    assert b"discord-oauth-access-token" not in raw_database

    second = SQLiteSessionStore(
        database,
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    )
    restored = second.get(session_id)
    assert restored is not None
    assert restored.user_id == created.user_id
    assert restored.access_token == "discord-oauth-access-token"
    assert restored.csrf_token == created.csrf_token
    assert restored.username == "Test User"


def test_persistent_session_expiry_and_revocation(tmp_path):
    now = [1000.0]
    store = SQLiteSessionStore(
        tmp_path / "sessions.sqlite3",
        ttl_seconds=10,
        clock=lambda: now[0],
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    )
    session_id, _ = store.create("123456789012345678", access_token="oauth-token")
    assert store.get(session_id) is not None

    now[0] = 1011.0
    assert store.get(session_id) is None

    another_id, _ = store.create("123456789012345678", access_token="oauth-token")
    assert store.revoke(another_id) is True
    assert store.get(another_id) is None


def test_persistent_session_rejects_tampered_ids_and_wrong_encryption_key(tmp_path):
    database = tmp_path / "sessions.sqlite3"
    store = SQLiteSessionStore(
        database,
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    )
    session_id, _ = store.create("123456789012345678", access_token="oauth-token")

    assert store.get(session_id + "tampered") is None
    wrong_key = SQLiteSessionStore(
        database,
        session_secret="x" * 48,
        csrf_secret="c" * 48,
    )
    assert wrong_key.get(session_id) is None
