import pytest

from museum.storage import Museum

ME, SOMEONE_ELSE = 1, 2


@pytest.fixture
def museum():
    museum = Museum(":memory:")
    museum.add(ME, "Grandma's watch", "She wore it every Sunday.", "1998", "Objects")
    museum.add(ME, "First café", "Where we met, near grandma's house.", "2015-06", "Places")
    museum.add(ME, "Marathon medal", "42 km in the rain.", "2009-10-04", "Achievements")
    yield museum
    museum.close()


def titles(exhibits):
    return [exhibit.title for exhibit in exhibits]


def test_list_is_chronological(museum):
    assert titles(museum.list(ME)) == ["Grandma's watch", "Marathon medal", "First café"]
    assert titles(museum.list(ME, "Places")) == ["First café"]


def test_search_ranks_title_above_description(museum):
    assert titles(museum.search(ME, "grandma")) == ["Grandma's watch", "First café"]


def test_search_matches_prefixes_and_ignores_accents(museum):
    assert titles(museum.search(ME, "mara")) == ["Marathon medal"]
    assert titles(museum.search(ME, "cafe")) == ["First café"]


@pytest.mark.parametrize("text", ['"', "AND OR", "title:*", "(", "'; DROP TABLE exhibits"])
def test_search_survives_query_syntax(museum, text):
    assert museum.search(ME, text) == []


def test_museums_are_private(museum):
    assert museum.list(SOMEONE_ELSE) == []
    assert museum.search(SOMEONE_ELSE, "watch") == []
    assert museum.get(SOMEONE_ELSE, 1) is None
    assert not museum.delete(SOMEONE_ELSE, 1)
    assert museum.add(SOMEONE_ELSE, "Mine", "x", "2020", "Objects").number == 1


def test_delete_clears_search_and_never_reuses_numbers(museum):
    assert museum.delete(ME, 3)
    assert not museum.delete(ME, 3)
    assert museum.search(ME, "marathon") == []
    assert museum.add(ME, "New", "x", "2020", "Objects").number == 4


def test_data_survives_restart(tmp_path):
    path = tmp_path / "nested" / "museum.db"
    first = Museum(path)
    first.add(ME, "Kept", "x", "2020", "Objects", "photo-1")
    first.close()
    second = Museum(path)
    assert second.search(ME, "kept")[0].photo_id == "photo-1"
    second.close()
