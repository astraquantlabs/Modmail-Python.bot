from bot.services.selfroles import is_assignable_role, normalize_role_ids


def test_normalize_role_ids_keeps_unique_positive_ids_and_ignores_bad_values():
    assert normalize_role_ids([12, "12", 0, -1, "bad", 34, None]) == [12, 34]
    assert normalize_role_ids("not a collection") == []


def test_assignable_role_rejects_everyone_managed_and_higher_roles():
    assert is_assignable_role(20, everyone_id=1, managed=False,
                              role_position=2, bot_top_role_position=3)
    assert not is_assignable_role(1, everyone_id=1, managed=False,
                                  role_position=0, bot_top_role_position=3)
    assert not is_assignable_role(20, everyone_id=1, managed=True,
                                  role_position=2, bot_top_role_position=3)
    assert not is_assignable_role(20, everyone_id=1, managed=False,
                                  role_position=3, bot_top_role_position=3)
