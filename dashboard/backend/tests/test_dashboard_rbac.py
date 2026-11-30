import pytest

from dashboard.backend.app.security.rbac import (
    DEFAULT_ROLE_PERMISSIONS,
    is_global_owner,
    role_allows,
)


def test_global_owner_is_identified_only_by_server_side_owner_id():
    assert is_global_owner("1001", 1001) is True
    assert is_global_owner("1002", 1001) is False
    assert is_global_owner("1001", None) is False


def test_server_administrator_gets_server_scope_but_not_global_permissions():
    assert role_allows("server_administrator", "settings.write") is True
    assert role_allows("server_administrator", "global.owner.manage") is False


def test_moderator_can_moderate_but_cannot_change_server_configuration():
    assert role_allows("moderator", "moderation.write") is True
    assert role_allows("moderator", "settings.write") is False
    assert role_allows("moderator", "security.antinuke.write") is False


def test_viewer_is_read_only():
    assert role_allows("viewer", "overview.read") is True
    assert role_allows("viewer", "settings.write") is False
    assert role_allows("viewer", "moderation.write") is False


def test_unknown_roles_and_permissions_are_denied_by_default():
    assert role_allows("unknown", "overview.read") is False
    assert role_allows("viewer", "unknown.permission") is False


def test_default_permission_templates_are_immutable():
    with pytest.raises(TypeError):
        DEFAULT_ROLE_PERMISSIONS["viewer"] = frozenset({"global.owner.manage"})
