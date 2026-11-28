from bot.services.staff_permissions import role_has_permission


def test_role_permission_matches_any_configured_role():
    assert role_has_permission([10, 20], [20, 30]) is True


def test_role_permission_rejects_members_without_configured_roles():
    assert role_has_permission([10, 20], [30, 40]) is False


def test_role_permission_rejects_empty_allowlist():
    assert role_has_permission([10, 20], []) is False


def test_role_permission_rejects_empty_member_roles():
    assert role_has_permission([], [10, 20]) is False


def test_role_permission_does_not_coerce_string_ids():
    assert role_has_permission(["20"], [20]) is False
