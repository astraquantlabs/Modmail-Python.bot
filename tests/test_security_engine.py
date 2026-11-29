from types import SimpleNamespace

from bot.services.security_engine import (
    is_dangerous_role_update,
    newly_granted_dangerous_permissions,
)


def role(**permissions):
    return SimpleNamespace(permissions=SimpleNamespace(**permissions))


def test_detects_new_administrator_permission_grant():
    before = role(administrator=False)
    after = role(administrator=True)

    assert is_dangerous_role_update(before, after)
    assert newly_granted_dangerous_permissions(before, after) == ("administrator",)


def test_detects_multiple_newly_granted_dangerous_permissions():
    before = role(manage_channels=False, manage_webhooks=False)
    after = role(manage_channels=True, manage_webhooks=True)

    assert newly_granted_dangerous_permissions(before, after) == (
        "manage_channels",
        "manage_webhooks",
    )


def test_ignores_role_name_changes_and_unchanged_permissions():
    before = role(administrator=True, manage_channels=False)
    after = role(administrator=True, manage_channels=False)

    assert not is_dangerous_role_update(before, after)
    assert newly_granted_dangerous_permissions(before, after) == ()


def test_ignores_permission_removals():
    before = role(manage_roles=True)
    after = role(manage_roles=False)

    assert not is_dangerous_role_update(before, after)
