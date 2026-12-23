from rafid.countries import ALIASES, known


def test_every_alias_points_to_a_known_country():
    assert {new for new, _ in ALIASES.values()} <= known()


def test_no_alias_hides_a_current_name():
    assert not set(ALIASES) & known()


def test_territories_become_provinces():
    assert ALIASES["Martinique"] == ("France", "Martinique")
    assert ALIASES["St. Martin"] == ALIASES["Saint Martin"] == ("France", "St Martin")
