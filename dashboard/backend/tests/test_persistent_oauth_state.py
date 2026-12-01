from dashboard.backend.app.security.oauth import OAuthStateError, SQLiteOAuthStateStore


def test_oauth_state_survives_store_recreation_and_is_single_use(tmp_path):
    database = tmp_path / "oauth-state.sqlite3"
    first = SQLiteOAuthStateStore(database, ttl_seconds=60, clock=lambda: 100.0)
    state = first.issue()

    second = SQLiteOAuthStateStore(database, ttl_seconds=60, clock=lambda: 101.0)
    assert second.consume(state) is True
    assert first.consume(state) is False


def test_oauth_state_expiry_is_persistent_and_enforced(tmp_path):
    now = [100.0]
    database = tmp_path / "oauth-state.sqlite3"
    first = SQLiteOAuthStateStore(database, ttl_seconds=10, clock=lambda: now[0])
    state = first.issue()

    now[0] = 111.0
    second = SQLiteOAuthStateStore(database, ttl_seconds=10, clock=lambda: now[0])
    assert second.consume(state) is False


def test_oauth_state_database_stores_only_a_digest(tmp_path):
    database = tmp_path / "oauth-state.sqlite3"
    store = SQLiteOAuthStateStore(database, clock=lambda: 100.0)
    state = store.issue()

    assert state.encode("utf-8") not in database.read_bytes()


def test_oauth_state_rejects_empty_value(tmp_path):
    store = SQLiteOAuthStateStore(tmp_path / "oauth-state.sqlite3")
    try:
        store.consume("")
    except OAuthStateError:
        pass
    else:
        raise AssertionError("empty OAuth state must be rejected")


def test_oauth_state_requires_a_persistent_database(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        SQLiteOAuthStateStore(":memory:")


def test_oauth_state_can_be_consumed_only_once_across_concurrent_workers(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    database = tmp_path / "oauth-state.sqlite3"
    issuer = SQLiteOAuthStateStore(database, ttl_seconds=60)
    state = issuer.issue()

    def consume():
        worker = SQLiteOAuthStateStore(database, ttl_seconds=60)
        return worker.consume(state)

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda _: consume(), range(12)))

    assert results.count(True) == 1
    assert results.count(False) == 11
